"""Play CD audio."""

import random
import re
from array import array
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from threading import Event, Lock, Thread
from urllib import request
from urllib.parse import quote

import pygame as pg

from ialauncher import audio, options
from ialauncher.game import user_agent
from ialauncher.gamelist import gamelist
from ialauncher.utils import tls_context

SECTOR = 2352
FRAMES_PER_SECOND = 75
POLL_INTERVAL = 0.1
VOLUME = 0.5
MIN_SECONDS = 60
MAX_SECONDS = 25 * 60
CHECKED_SAMPLES = 8 * SECTOR // 2
FILE_LINE = re.compile(r'\s*FILE\s+(?:"([^"]*)"|(\S+))', re.IGNORECASE)
TRACK_LINE = re.compile(r"\s*TRACK\s+(\d+)\s+(\S+)", re.IGNORECASE)
INDEX_LINE = re.compile(r"\s*INDEX\s+0*1\s+(\d+):(\d+):(\d+)", re.IGNORECASE)
ESPRITS = (
    "02. Mise en Abyme",
    "03. Eudaimonia",
    "04. Aletheia",
    "05. Apophenia",
    "06. L’appel du Vide",  # noqa: RUF001
    "07. Quam Pulchra Es",
    "08. Knight of Infinite Resignation",
    "09. Trivium",
    "10. Quadrivium",
    "11. Subjective Omnipotence",
    "12. Parallel Play",
    "13. Chaoskampf II",
    "14. No One Left",
    "15. Coup de Foudre",
    "16. Raison d’Être",  # noqa: RUF001
    "17. Ataraxia",
    "18. Koyaanisqatsi",
)
URL = "https://splendor.wtf/escalier/{}.opus"


@dataclass
class Track:
    """A track on a CD image, spanning a range of sectors in a file."""

    number: int
    mode: str
    file: Path
    start: int = 0
    end: int = 0

    def __str__(self) -> str:
        """Return the track number and its length in minutes and seconds."""
        minutes, seconds = divmod(round(self.seconds), 60)
        return f"track {self.number} ({minutes}:{seconds:02})"

    @property
    def seconds(self) -> float:
        """Return the length of the track in seconds."""
        return (self.end - self.start) / FRAMES_PER_SECOND

    @property
    def playable(self) -> bool:
        """Return whether this is an audio track of reasonable length."""
        return (
            self.mode == "AUDIO"
            and MIN_SECONDS <= self.seconds <= MAX_SECONDS
            and self.file.is_file()
        )

    def samples(self) -> array[int]:
        """Return the track's samples, in native byte order."""
        with self.file.open("rb") as f:
            f.seek(self.start * SECTOR)
            samples = array("h", f.read((self.end - self.start) * SECTOR))

        # Detect endianness by comparing the sum of differences between
        # consecutive samples before and after byte-swapping them. If the
        # latter is smaller, the audio is big endian. Thanks, Carmageddon.
        middle = len(samples) // 4 * 2
        original = samples[middle : middle + CHECKED_SAMPLES]
        swapped = array("h", original)
        swapped.byteswap()
        pair = original, swapped
        jumps = [sum(abs(a - b) for a, b in pairwise(s[::2])) for s in pair]
        if jumps[1] < jumps[0]:
            samples.byteswap()

        return samples


class CD:
    """An audio CD, read from a cue sheet."""

    def __init__(self, cue: Path, title: str | None = None) -> None:
        """Read the cue sheet and put the playable tracks in the playlist."""
        self.cue = cue
        self.title = title or cue.stem
        self.playlist = [track for track in self.read_cue() if track.playable]

    def read_cue(self) -> list[Track]:
        """Return the tracks in the cue sheet with their sector ranges."""
        try:
            lines = self.cue.read_text(encoding="latin-1").splitlines()
        except OSError:
            return []
        tracks: list[Track] = []
        file = self.cue
        for line in lines:
            if match := FILE_LINE.match(line):
                quoted, bare = match.groups()
                file = self.locate(quoted or bare)
            elif match := TRACK_LINE.match(line):
                number, mode = match.groups()
                tracks.append(Track(int(number), mode.upper(), file))
            elif (match := INDEX_LINE.match(line)) and tracks:
                minutes, seconds, frames = map(int, match.groups())
                tracks[-1].start = (minutes * 60 + seconds) * FRAMES_PER_SECOND + frames
        for track, following in zip(tracks, [*tracks[1:], None], strict=True):
            if following is not None and following.file == track.file:
                track.end = following.start
            elif track.file.is_file():
                track.end = track.file.stat().st_size // SECTOR
        return tracks

    def locate(self, name: str) -> Path:
        """Return the file named in the cue sheet, ignoring differences in case."""
        path = self.cue.parent / name.replace("\\", "/")
        if path.is_file() or not path.parent.is_dir():
            return path
        lower = path.name.lower()
        return next((p for p in path.parent.iterdir() if p.name.lower() == lower), path)


@dataclass
class Esprit:
    """A single track of L’esprit de L’escalier."""  # noqa: RUF002

    title: str
    file: Path

    def __str__(self) -> str:
        """Return the title of the song."""
        return self.title

    def download(self, stopped: Event) -> None:
        """Download the song, unless stopped, and raise any error."""
        url = URL.format(quote(self.title, safe=""))
        headers = {"User-Agent": user_agent(autoplay=False)}
        part = self.file.with_name(f"{self.file.name}.part")
        print(f"Downloading {url}")
        try:
            with (
                request.urlopen(  # noqa: S310
                    request.Request(url, headers=headers),  # noqa: S310
                    timeout=60,
                    context=tls_context(),
                ) as response,
                part.open("wb") as f,
            ):
                while block := response.read(1024 * 64):
                    if stopped.is_set():
                        return
                    f.write(block)
            part.replace(self.file)
        finally:
            part.unlink(missing_ok=True)


class Escalier:
    """The album L’esprit de L’escalier."""  # noqa: RUF002

    def __init__(self, games_dir: Path) -> None:
        """Put the songs in the playlist, stored in the root of the games directory."""
        self.title = "L’esprit de L’escalier"  # noqa: RUF001
        self.playlist: list[Track | Esprit] = [
            Esprit(title, games_dir / f"{title}.opus") for title in ESPRITS
        ]


class Jukebox(Thread):
    """Play random tracks from random CDs beneath the games directory."""

    def __init__(self) -> None:
        """Prepare to play CDs."""
        super().__init__(daemon=True)
        self.channel: pg.mixer.Channel | None = None
        self.music = False
        self.stopped = Event()
        self.lock = Lock()

    def cds(self) -> list[CD]:
        """Return playable CDs."""
        games_dir = options.games_dir
        if games_dir is None:
            return []
        excluded = {game.identifier for game in gamelist.all_games if not game.jukebox}
        cds = []
        for path in games_dir.glob("*/**/*"):
            if self.stopped.is_set():
                # Starfield has quit, so should we.
                return []
            if path.suffix.lower() != ".cue":
                continue
            identifier = path.relative_to(games_dir).parts[0]
            if identifier not in excluded:
                cds.append(CD(path, identifier))
        return [cd for cd in cds if cd.playlist]

    def run(self) -> None:
        """Keep playing random tracks from random CDs."""
        sources: list[CD | Escalier] = [*self.cds()]
        if options.games_dir is not None:
            sources.append(Escalier(options.games_dir))
        while sources and not self.stopped.is_set():
            source = random.choice(sources)  # noqa: S311
            index = random.randrange(len(source.playlist))  # noqa: S311
            item = source.playlist[index]
            try:
                if isinstance(item, Esprit):
                    keep_playing = self.play_song(source.title, item)
                else:
                    keep_playing = self.play_track(source.title, item)
            except Exception:  # noqa: BLE001 - a download can raise anything
                source.playlist.pop(index)
                if not source.playlist:
                    sources.remove(source)
                continue
            if not keep_playing:
                return

    def play_track(self, title: str, track: Track) -> bool:
        """Play the track to the end, and return whether to keep playing."""
        samples = track.samples()
        with self.lock, audio.opened() as mixer:
            if self.stopped.is_set() or mixer is None:
                return False
            channel = self.channel = pg.mixer.Sound(buffer=samples).play()
            channel.set_volume(self.volume)
            print(f"Now playing: {title}, {track}")
        while channel.get_busy():
            if self.stopped.wait(POLL_INTERVAL):
                return False
        return True

    def play_song(self, title: str, song: Esprit) -> bool:
        """Download the song if needed, stream it, and return whether to go on."""
        if not song.file.is_file():
            song.download(self.stopped)
        with self.lock, audio.opened() as mixer:
            if self.stopped.is_set() or mixer is None:
                return False
            pg.mixer.music.load(song.file)
            pg.mixer.music.set_volume(self.volume)
            pg.mixer.music.play()
            self.music = True
            print(f"Now playing: {title}, {song}")
        while pg.mixer.music.get_busy():
            audio.keep_open()
            if self.stopped.wait(POLL_INTERVAL):
                return False
        return True

    @property
    def volume(self) -> float:
        """Return the volume of the music, which is silent when muted."""
        return 0.0 if options.muted else VOLUME

    def update_volume(self) -> None:
        """Mute or unmute the music that's playing."""
        with self.lock:
            if not pg.mixer.get_init():
                return
            if self.channel is not None:
                self.channel.set_volume(self.volume)
            if self.music:
                pg.mixer.music.set_volume(self.volume)

    def stop(self) -> None:
        """Stop the music."""
        with self.lock:
            self.stopped.set()
            if not pg.mixer.get_init():
                return
            if self.channel is not None:
                self.channel.stop()
            if self.music:
                pg.mixer.music.stop()
