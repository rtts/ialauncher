"""A single game."""

import configparser
import glob
import json
import os
import shlex
import shutil
import ssl
import subprocess
import traceback
from collections import deque
from collections.abc import Callable, Iterable
from configparser import RawConfigParser
from contextlib import suppress
from pathlib import Path
from threading import Event, Thread
from time import monotonic
from typing import Literal, override
from urllib import request
from urllib.error import ContentTooShortError, HTTPError, URLError
from urllib.parse import unquote
from zipfile import ZipFile

import pygame as pg

import games
from ialauncher import __version__, config, options
from ialauncher.emulator import (
    NO_WINDOW,
    get_dosbox_command,
    get_dosbox_config_dir,
    get_dosbox_options,
    get_qemu_command,
    get_scummvm_command,
)
from ialauncher.iso import ISOFile
from ialauncher.utils import tls_context

type Engine = Literal["dosbox", "scummvm", "qemu"]

QUICK_EXIT = 3  # seconds
OUTPUT_LINES = 5
EMULATOR_FAILED = pg.event.custom_type()
METADATA_CACHE = "metadata.json"
METADATA_DIR = Path(games.__file__).parent

# Browsers make Windows fetch missing root certificates, Python doesn't.
CERTIFICATE_HINT = (
    "Visit https://archive.org/ in your web browser and then try again, it might help."
)
ROMS = {
    "mt32": (
        "mt32-roms",
        # With two dots, as he says, for a double dose of his pimping.
        (
            "https://archive.org/download/"
            "mame-versioned-roland-mt-32-and-cm-32l-rom-files/"
            "MT-32_and_CM-32L_MAME-Versioned_ROM_files..zip"
        ),
    ),
    "soundcanvas": (
        "soundcanvas-roms/SC-55-v1.21",
        "https://archive.org/download/roland-sc-55-series-roms/sc55_1.21.zip",
    ),
}
HOMEPAGE = "https://ialauncher.created.today/"

NOT_APPLICABLE = "n/a"
DOSBOX_DEFAULTS = {
    "core": "normal",
    "cpu_cycles": "3000",
    "cpu_cycles_protected": NOT_APPLICABLE,
}
QEMU_ARGS = shlex.split(
    "-icount shift=7 -hda hda.img -nic user,ipv6=off,model=ne2k_pci "
    "-device sb16 -vga cirrus -snapshot -display sdl,full-screen=on"
)


class MetadataError(Exception):
    """The metadata.ini or title.png of a game is missing or invalid."""


class Game:
    """A game with metadata and a title screen."""

    def __init__(self, path: Path, metadata: dict[str, str] | None = None) -> None:
        """Create the game from its metadata, or raise MetadataError."""
        self.path = path
        self.identifier = path.name
        self.download_thread: Download | None = None
        self.download_failed = False
        self.unzip_thread: Unzip | None = None
        self.emulator: Emulator | None = None
        self.thumbnails: dict[tuple[int, int], pg.Surface] = {}
        self.color: tuple[int, int, int] | None = None
        self.titlescreen = path / "title.png"
        try:
            self.configure(given=metadata)
        except (KeyError, ValueError, configparser.Error) as e:
            reason = f"Missing {e}" if isinstance(e, KeyError) else str(e)
            msg = f"Invalid metadata for {self.identifier}\n\n{reason}"
            raise MetadataError(msg) from e

    def configure(self, *, given: dict[str, str] | None) -> None:
        """Use the given metadata, or read metadata.ini and check for title.png."""
        self.config = RawConfigParser()
        if given is None:
            if not self.titlescreen.is_file():
                msg = "Missing title.png"
                raise ValueError(msg)
            self.config.read(self.path / "metadata.ini", encoding="utf-8")
        else:
            self.config.read_dict({"metadata": given})
        metadata = self.config["metadata"]
        self.title = metadata["title"]
        self.year = metadata["year"]
        self.urls = metadata["url"].split()
        self.size = metadata.getint("size")
        engine = metadata.get("engine", "dosbox")
        if engine not in ("dosbox", "scummvm", "qemu"):
            msg = f"Unknown engine {engine!r}"
            raise ValueError(msg)
        self.engine: Engine = engine
        self.scummvm_game = metadata.get("scummvm_game")
        self.scummvm_args = (metadata.get("scummvm_args") or "").split()
        self.emulator_start = metadata.get("emulator_start")
        self.autoplay = metadata.getint("autoplay", fallback=0)
        self.jukebox = metadata.getboolean("jukebox", fallback=True)
        self.dosbox_settings = {
            key: metadata.get(key, NOT_APPLICABLE) for key in DOSBOX_DEFAULTS
        }
        self.memsize = metadata.get("memsize")
        self.machine = metadata.get("machine")
        self.datadir = {"scummvm": "scummvm_data", "qemu": "qemu_data"}.get(
            self.engine, "dosbox_drive_c"
        )
        self.root = metadata.get("root", "")
        self.join = metadata.get("join", "")

    @property
    def gamedir(self) -> Path:
        """Return the directory the game is unzipped into."""
        if options.games_dir is None:
            msg = "The games directory is not set."
            raise RuntimeError(msg)
        return options.games_dir / self.identifier / self.datadir

    @property
    def drive_c(self) -> Path:
        """Return the directory that DOSBox mounts as drive C."""
        return self.gamedir / self.root

    def get_emulator(self) -> list[str]:
        """Return the emulator's command, or raise EmulatorError."""
        if self.engine == "scummvm":
            return get_scummvm_command()
        if self.engine == "qemu":
            return get_qemu_command()
        return get_dosbox_command()

    def start(self, *, autorun: bool = True, autoplay: bool = False) -> "Emulator":
        r"""Start the game and return the thread that runs the emulator.

        There are two modes:

        1. autorun=True

            Paste the contents of `emulator_start` into dosbox.bat, and
            run it. DOSBox will exit when the game ends.

        2. autorun=False

            Do as above, but don't run dosbox.bat and don't exit
            DOSBox.

        The frontend allows starting the game in the second mode by pressing
        Alt-Enter.

        Raise EmulatorError if DOSBox (or ScummVM) isn't installed.
        """
        if self.engine == "scummvm":
            return self.start_scummvm(autorun=autorun)
        if self.engine == "qemu":
            thread = Emulator(self, [*get_qemu_command(), *QEMU_ARGS])
            thread.env = {**os.environ, "SDL_RENDER_SCALE_QUALITY": "linear"}
            thread.start()
            return thread

        dosbox = get_dosbox_command()
        dosbox_args = [".", *get_dosbox_options()]
        settings = {
            **self.dosbox_settings,
            "memsize": self.memsize,
            "machine": self.machine,
        }
        for key, value in settings.items():
            if value and value != NOT_APPLICABLE:
                dosbox_args.extend(["--set", f"{key}={value}"])

        # Copy patch files to C:\, including subdirectories
        patches = self.path / "patches"
        if patches.is_dir():
            shutil.copytree(patches, self.drive_c, dirs_exist_ok=True)

        if self.emulator_start:
            if autorun:
                dosbox_args[0] = "dosbox.bat"
                env = "set AUTOPLAY=1\n" if autoplay else ""
                self.write_c(
                    "dosbox.bat", f"@echo off\n{env}cls\n{self.emulator_start}\n"
                )

            else:
                self.write_c("dosbox.bat", self.emulator_start + "\n")

        else:
            autorun = False

        # Hand the game over to the DOSBox thread
        command = [*dosbox, *dosbox_args]
        thread = DOSBox(self, command, autorun=autorun)
        thread.start()
        return thread

    def write_c(self, filename: str, text: str) -> None:
        r"""Write a text file to C:\.

        Work around that one game that comes with its *own* dosbox.bat
        that sometimes takes precedence (Circus Quest).
        """
        for file in self.drive_c.iterdir():
            if file.name.lower() == filename.lower() and file.name != filename:
                file.unlink()
        (self.drive_c / filename).write_text(text, encoding="cp437", newline="\r\n")

    def start_scummvm(self, *, autorun: bool = True) -> "Emulator":
        """Start the game with ScummVM.

        Use `scummvm_game` as the target. Savegames are stored in the
        game directory. With autorun=False, the ScummVM launcher is
        opened instead.
        """
        scummvm = get_scummvm_command()
        args = ["--path=.", "--savepath=."]
        if autorun and self.scummvm_game:
            args.extend([*self.scummvm_args, self.scummvm_game])

        thread = Emulator(self, [*scummvm, *args])
        thread.start()
        return thread

    def set_dosbox_setting(self, key: str, value: str) -> None:
        """Change one of the DOSBox settings, and save it to metadata.ini."""
        self.save_metadata(key, value)
        self.dosbox_settings[key] = value

    def save_metadata(self, key: str, value: str) -> None:
        """Save the value and missing DOSBox defaults to metadata.ini and the cache."""
        metadata = dict(self.config["metadata"])
        if self.engine == "dosbox":
            missing = {k: v for k, v in DOSBOX_DEFAULTS.items() if k not in metadata}
            self.dosbox_settings.update(missing)
            items = list(metadata.items())
            index = list(metadata).index("size") + 1
            metadata = dict(items[:index] + list(missing.items()) + items[index:])
        metadata[key] = value
        self.config = RawConfigParser()
        self.config.read_dict({"metadata": metadata})
        with (self.path / "metadata.ini").open(
            "w", encoding="utf-8", newline="\n"
        ) as f:
            self.config.write(f)
        self.update_cache()

        # Remember where I was.
        file = config.where_was_i_file()
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(self.path.name + "\n", encoding="utf-8")

    def reload_metadata(self) -> bool:
        """Read metadata.ini again, and return whether the metadata changed.

        Raise MetadataError if it's invalid, and keep the old metadata.
        """
        metadata = dict(Game(self.path).config["metadata"])
        if metadata == dict(self.config["metadata"]):
            return False
        self.configure(given=metadata)
        self.update_cache()
        return True

    def update_cache(self) -> None:
        """Update the metadata of this game in the cache, if it's there."""
        cache = read_metadata_cache(self.path.parent)
        if self.identifier in cache:
            cache[self.identifier] = dict(self.config["metadata"])
            write_metadata_cache(self.path.parent, cache)

    def load_titlescreen(self) -> None:
        """Create thumbnails.

        Title screens keep their original size, so that they scale up
        sharply, and each next thumbnail is half the size of the last.
        The thumbnails appear all at once, so that another thread can
        load them while this one draws them.
        """
        image = pg.image.load(self.titlescreen)
        width, height = image.get_size()
        thumbnails = {(width, height): image}
        image = image.convert(24)

        # The thumbnails form a mipmap pyramid, after Lance Williams,
        # "Pyramidal Parametrics" (SIGGRAPH 1983).
        while (width, height) != (1, 1):
            width, height = (width + 1) // 2, (height + 1) // 2
            image = pg.transform.smoothscale(image, (width, height))
            thumbnails[width, height] = image
        red, green, blue, _ = image.get_at((0, 0))
        self.color = red, green, blue
        self.thumbnails = thumbnails

    def get_titlescreen(self, size: tuple[int, int]) -> pg.Surface | None:
        """Given the tile size, return the correct thumbnail, if loaded yet."""
        thumbnails = self.thumbnails
        for (width, height), thumbnail in reversed(thumbnails.items()):
            if size[0] <= width and size[1] <= height:
                return thumbnail
        return next(iter(thumbnails.values()), None)

    def is_ready(self) -> bool:
        """Return whether the game has been downloaded and unzipped."""
        unzipping = self.unzip_thread is not None and self.unzip_thread.is_alive()
        return self.gamedir.is_dir() and not unzipping

    def is_stale(self) -> bool:
        """Return whether the game was unzipped without its current root or join."""
        return self.gamedir.is_dir() and not (
            self.drive_c.is_dir() and (self.gamedir / self.join).is_dir()
        )

    def is_downloaded(self) -> bool:
        """Return whether the game has been downloaded or unzipped."""
        return self.is_ready() or all(
            file.is_file()
            for file in downloaded_filenames(self.urls, self.gamedir.parent)
        )

    def missing_roms(self) -> list[tuple[Path, str]]:
        """Return where the missing SC-55 and MT-32 ROMs go, and their URLs."""
        config_dir = get_dosbox_config_dir() if self.engine == "dosbox" else None
        if config_dir is None:
            return []
        return [
            (config_dir / directory, url)
            for device, (directory, url) in ROMS.items()
            if device == "soundcanvas" or device in (self.emulator_start or "")
            if not any((config_dir / directory).glob("*.*"))
        ]

    def is_running(self) -> bool:
        """Return whether the game's emulator is running."""
        return self.emulator is not None and self.emulator.is_alive()

    def reset(self) -> None:
        """Delete the downloaded game, including its saved state."""
        if not self.is_ready():
            return
        shutil.rmtree(self.gamedir, ignore_errors=True)

    def download(self, *, autoplay: bool = False) -> None:
        """Start downloading the game in a new thread."""
        self.download_thread = Download(
            self.urls,
            self.gamedir,
            size=self.size,
            roms=self.missing_roms(),
            autoplay=autoplay,
        )
        self.download_thread.start()

    def unzip(self) -> "Unzip":
        """Start unzipping the downloaded game in a new thread, unless it is.

        Return the thread that unzips it.
        """
        if self.unzip_thread is None or not self.unzip_thread.is_alive():
            # ScummVM can't read disc images, so extract them. DOSBox games
            # mount their disc images themselves.
            extract = self.engine == "scummvm"
            self.unzip_thread = Unzip(
                self.urls, self.gamedir, extract=extract, join=self.join
            )
            self.unzip_thread.start()
        return self.unzip_thread


class Emulator(Thread):
    """A thread that runs a game in an emulator."""

    env: dict[str, str] | None = None

    def __init__(self, game: Game, command: list[str]) -> None:
        """Prepare to run the game with the given emulator command."""
        self.game = game
        self.command = command
        self.cwd = game.gamedir
        self.output: deque[str] = deque(maxlen=OUTPUT_LINES)
        self.returncode = 0
        self.process: subprocess.Popen[str] | None = None
        self.stopped = False
        super().__init__(daemon=True)

    def stop(self) -> None:
        """Stop the emulator."""
        self.stopped = True
        if self.process is not None:
            self.process.terminate()

    @override
    def run(self) -> None:
        """Run the emulator, pass on its output, and wait for it to exit."""
        print("Executing:", shlex.join(self.command))
        with subprocess.Popen(  # noqa: S603
            self.command,
            cwd=self.cwd,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            creationflags=NO_WINDOW,
        ) as process:
            self.process = process
            if self.stopped:
                process.terminate()
            for line in process.stdout or ():
                print(line, end="")
                self.output.append(line.rstrip())
        self.returncode = process.returncode


class DOSBox(Emulator):
    """A thread that runs a game in DOSBox."""

    def __init__(self, game: Game, command: list[str], *, autorun: bool) -> None:
        """Prepare to run the game in DOSBox, with or without autorun."""
        self.autorun = autorun
        super().__init__(game, command)
        self.cwd = game.drive_c

    @override
    def run(self) -> None:
        """Run DOSBox and report it if the game exits suspiciously quickly.

        Only report it to end users, who have the metadata cache.
        """
        game = self.game
        started = monotonic()
        super().run()
        seconds = monotonic() - started

        if not (game.path.parent / METADATA_CACHE).exists():
            return
        if self.autorun and seconds < QUICK_EXIT and not self.stopped:
            message = (
                f"{game.title} exited in {seconds:.3f} seconds.\n\n"
                "This probably means its start command is wrong.\n"
                "Press Alt-Enter to open DOSBox and try to start\n"
                "the game manually. Good luck!"
            )
            if self.returncode:
                output = "\n".join(self.output)
                message += f"\n\nDOSBox exited with code {self.returncode}:\n{output}"
            pg.event.post(pg.event.Event(EMULATOR_FAILED, message=message))


class Job(Thread):
    """A thread that works on the files of a game."""

    def __init__(self, urls: list[str], gamedir: Path) -> None:
        """Prepare to work on the downloaded files of the URLs."""
        self.urls = urls
        self.gamedir = gamedir
        self.files = downloaded_filenames(urls, gamedir.parent)
        self.filename = ""
        self.action = ""
        self.failed = False
        self.error: str | None = None
        super().__init__(daemon=True)

    @override
    def run(self) -> None:
        """Do the work, and clean up if that fails or is cancelled."""
        try:
            self.work()
        except InterruptedError:
            print(" cancelled.")
        except Exception as e:  # noqa: BLE001 - a corrupt archive can raise anything
            self.fail(e)
        else:
            return
        self.clean_up()

    def work(self) -> None:
        """Do the work."""
        raise NotImplementedError

    def clean_up(self) -> None:
        """Remove what's left of the unfinished work."""

    def fail(self, error: Exception) -> None:
        """Record an action that failed, with the full error."""
        self.failed = True
        if type(error) is URLError and isinstance(error.reason, Exception):
            error = error.reason  # The actual error is inside
        if isinstance(error, HTTPError):
            reason = f"{error.code} {error.reason}"
        else:
            reason = "".join(traceback.format_exception_only(error)).strip()
        if isinstance(error, ssl.SSLCertVerificationError):
            reason += f"\n\n{CERTIFICATE_HINT}"
        self.error = f"Failed to {self.action} {self.filename}\n\n{reason}"
        print(" failed :(")


class Download(Job):
    """A thread that downloads a game, and can be cancelled."""

    def __init__(
        self,
        urls: list[str],
        gamedir: Path,
        *,
        size: int | None = None,
        roms: Iterable[tuple[Path, str]] = (),
        autoplay: bool = False,
    ) -> None:
        """Prepare to download the URLs next to gamedir, and any missing ROMs."""
        super().__init__(urls, gamedir)
        self.size = size
        self.roms = roms
        self.autoplay = autoplay
        self.user_agent = user_agent(autoplay=autoplay)
        self.downloaded = 0
        self.step = 0
        self.steps = 1
        self.progress = 0.0
        self.fetching = False
        self.action = "download"
        self.cancelled = Event()

    def cancel(self) -> None:
        """Cancel the download and wait for the thread to finish."""
        self.cancelled.set()
        self.join()

    @override
    def fail(self, error: Exception) -> None:
        """Fail unless autoplaying."""
        if self.autoplay:
            self.failed = True
            print(" failed, never mind.")
        else:
            super().fail(error)

    @override
    def work(self) -> None:
        """Download each URL, unless it already was."""
        self.steps = 1 if self.size else len(self.files)
        for i, (u, dest) in enumerate(zip(self.urls, self.files, strict=True)):
            self.step = 0 if self.size else i
            self.filename = dest.name
            if dest.is_file():
                self.downloaded += dest.stat().st_size
            elif source := find_download(u, dest):
                print(f"Linking {dest.name} from {source.parent.name}")
                link_or_copy(source, dest)
                self.downloaded += dest.stat().st_size
            else:
                print(f"Downloading {u}", end="", flush=True)
                self.report(0, 0)
                self.request(u, dest)
                print(" done!")
        for romdir, url in self.roms:
            self.download_roms(romdir, url)
        self.progress = 1.0

    def download_roms(self, romdir: Path, url: str) -> None:
        """Download the ROMs of a MIDI device and extract them into romdir."""
        self.filename = "the MIDI ROMs"
        romdir.mkdir(parents=True, exist_ok=True)
        archive = romdir / "roms.zip"
        print(f"Downloading {url}", end="", flush=True)
        self.request(url, archive)
        try:
            with ZipFile(archive) as f:
                f.extractall(romdir)
        finally:
            archive.unlink()
        print(" done!")

    def request(self, url: str, dest: Path) -> None:
        """Download the URL to dest, and remove dest if that fails."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.fetch(url, dest)
        except BaseException:
            dest.unlink(missing_ok=True)
            raise

    def fetch(self, url: str, dest: Path) -> None:
        """Download the URL to dest, and print and report the progress."""
        self.fetching = True
        with (
            request.urlopen(  # noqa: S310
                request.Request(url, headers={"User-Agent": self.user_agent}),  # noqa: S310
                timeout=60,
                context=tls_context(),
            ) as response,
            dest.open("wb") as f,
        ):
            total = int(response.headers.get("Content-Length") or 0)
            if total:
                print(f" ({total / 1e6:.1f}MB) ", end="", flush=True)
            done = dots = 0
            while block := response.read(1024 * 8):
                f.write(block)
                done += len(block)
                self.report(done, total)

                # Print one period per 0.1MB
                if new_dots := done // 100_000 - dots:
                    print("." * new_dots, end="", flush=True)
                    dots += new_dots
        if done < total:
            msg = f"retrieval incomplete: got only {done} out of {total} bytes"
            raise ContentTooShortError(msg, (str(dest), response.headers))
        self.downloaded += done

    def report(self, done: int, total: int) -> None:
        """Set progress to fraction of total progress, or stop if cancelled."""
        if self.cancelled.is_set():
            msg = "Download cancelled"
            raise InterruptedError(msg)
        if self.size:
            done, total = self.downloaded + done, self.size
        fraction = min(done / total, 1.0) if total > 0 else 0.0
        self.progress = (self.step + fraction) / self.steps


class Unzip(Job):
    """A thread that unzips a downloaded game into its game directory.

    It can't be cancelled, and quitting waits for it, so that a game is
    never left half unzipped.
    """

    def __init__(
        self, urls: list[str], gamedir: Path, *, extract: bool, join: str = ""
    ) -> None:
        """Prepare to unzip the downloaded files into gamedir, or join inside it."""
        super().__init__(urls, gamedir)
        self.dest = gamedir / join
        self.daemon = False
        self.should_extract = extract

    @override
    def work(self) -> None:
        """Unzip (or copy) each downloaded file."""
        for dest in self.files:
            self.filename = filename = dest.name
            if self.should_extract and filename.lower().endswith((".iso", ".bin")):
                self.unpack("extract", dest, self.extract_iso)
            elif filename.lower().endswith((".zip", ".play")):
                self.unpack("unzip", dest, self.unzip)
            else:
                self.unpack("copy", dest, self.copy)

    @override
    def clean_up(self) -> None:
        """Remove the partially unzipped game."""
        shutil.rmtree(self.gamedir, ignore_errors=True)

    def unpack(
        self, action: str, archive: Path, method: Callable[[Path], None]
    ) -> None:
        """Unpack (or copy) the file with the given method, and print the result."""
        self.action = action
        print(f"Trying to {action} {archive.name}...", end="", flush=True)
        method(archive)
        print(" done!")

    def unzip(self, zipfile: Path) -> None:
        """Unzip the archive into the game directory."""
        with ZipFile(zipfile, "r") as f:
            f.extractall(self.dest)

    def copy(self, file: Path) -> None:
        """Link (or copy) the file into the game directory."""
        self.dest.mkdir(parents=True, exist_ok=True)
        link_or_copy(file, self.dest / file.name)

    def extract_iso(self, isofile: Path) -> None:
        """Extract the disc image into the game directory."""
        with ISOFile(isofile) as iso:
            for path, sector, size in iso.walk():
                iso.extract(sector, size, self.dest / path)


def downloaded_filenames(urls: list[str], directory: Path) -> list[Path]:
    """Return all downloaded filenames."""
    return [directory / unquote(u.split("/")[-1]).split("/")[-1] for u in urls]


def find_download(url: str, dest: Path) -> Path | None:
    """Return the file another game downloaded from the URL, if there is one."""
    games_dir = dest.parent.parent
    for file in games_dir.glob(f"*/{glob.escape(dest.name)}"):
        config = RawConfigParser()
        config.read(METADATA_DIR / file.parent.name / "metadata.ini", encoding="utf-8")
        urls = config.get("metadata", "url", fallback="").split()
        if file.is_file() and url in urls:
            return file
    return None


def link_or_copy(source: Path, dest: Path) -> None:
    """Hard link dest to source, or copy it where hard links aren't possible."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        dest.hardlink_to(source)
    except OSError:
        shutil.copy(source, dest)


def read_metadata_cache(games_dir: Path) -> dict[str, dict[str, str]]:
    """Return the cached metadata of all games, or nothing if it can't be read."""
    try:
        return json.loads((games_dir / METADATA_CACHE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_metadata_cache(games_dir: Path, cache: dict[str, dict[str, str]]) -> None:
    """Cache the metadata of all games, unless the games are read-only."""
    with suppress(OSError):
        file = games_dir / METADATA_CACHE
        file.write_text(json.dumps(cache, indent=4), encoding="utf-8")


def user_agent(*, autoplay: bool) -> str:
    """Return the User-Agent that identifies IA Launcher to the Internet Archive.

    Add the "autoplay" marker if the download was unattended.
    """
    comment = f"autoplay; +{HOMEPAGE}" if autoplay else f"+{HOMEPAGE}"
    return f"IALauncher/{__version__} ({comment})"
