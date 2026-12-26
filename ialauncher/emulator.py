"""Find the locations of the supported emulators: DOSBox, ScummVM, and QEMU."""

import ctypes
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable, Iterator
from functools import cache
from pathlib import Path

import pygame as pg

from ialauncher import options

TIMEOUT = 30
DOSBOX_ERROR = """\
DOSBox could not be found on your system.

Please visit https://www.dosbox-staging.org/ to learn more
about DOSBox and to download the correct installer for your
operating system.

Alternatively, if you installed DOSBox in a non-standard
location, add it to PATH or start IA Launcher like this:

    ialauncher --dosbox path/to/dosbox"""
MINIMUM_OPENGL = 3, 3
GL_VERSION = 0x1F02
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class EmulatorError(Exception):
    """The emulator is not installed."""


def get_dosbox_command() -> list[str]:
    """Return the command that runs DOSBox."""
    return get_dosbox()[0]


def get_dosbox_config_dir() -> Path | None:
    """Return DOSBox Staging's configuration directory, if known."""
    return get_dosbox()[1]


@cache
def get_dosbox() -> tuple[list[str], Path | None]:
    """Return DOSBox's command and configuration directory, or raise EmulatorError."""
    command = find_dosbox()
    return command, find_dosbox_config_dir(command)


def find_dosbox() -> list[str]:
    """Return the first DOSBox command that works, or raise EmulatorError."""
    if options.dosbox_executable:
        return get_executable("DOSBox", options.dosbox_executable)
    return get_command(
        DOSBOX_ERROR,
        [
            *bundled_candidates(),
            ["dosbox"],
            *macos_candidates(["open", "-a", "DOSBox", "--args"]),
            ["/Applications/dosbox.app/Contents/MacOS/DOSBox"],
            *windows_candidates("dosbox*/dosbox.exe"),
        ],
    )


@cache
def get_scummvm_command() -> list[str]:
    """Return the command that runs ScummVM."""
    if options.scummvm_executable:
        return get_executable("ScummVM", options.scummvm_executable)
    return get_command(
        "ScummVM could not be found on your system.",
        [
            ["scummvm"],
            ["/Applications/ScummVM.app/Contents/MacOS/scummvm"],
            *windows_candidates("scummvm*/scummvm.exe"),
        ],
    )


@cache
def get_qemu_command() -> list[str]:
    """Return the command that runs QEMU."""
    if options.qemu_executable:
        return get_executable("QEMU", options.qemu_executable)
    return get_command(
        "QEMU could not be found on your system.",
        [["qemu-system-i386"], *windows_candidates("qemu*/qemu-system-i386.exe")],
    )


def get_dosbox_options() -> list[str]:
    """Return the options that DOSBox Staging runs everything with."""
    settings = {
        "shader": "sharp",
        "shell_config_shortcuts": "on",
        "mididevice": "soundcanvas",
    }
    if not has_opengl():
        settings["output"] = "texture"
    if options.muted:
        settings["nosound"] = "true"
    args = ["-fullscreen", "--nolocalconf"]
    for key, value in settings.items():
        args.extend(["--set", f"{key}={value}"])
    args.extend(["-c", "@mixer master 88 pcspeaker 33 /noshow"])
    args.extend(["-c", "@mixer soundcanvas 150 /noshow"])
    return args


def find_dosbox_config_dir(command: list[str]) -> Path | None:
    """Return the directory that DOSBox prints, or raise EmulatorError if it fails."""
    try:
        result = subprocess.run(  # noqa: S603
            [*command, "--printconf"],
            capture_output=True,
            check=True,
            text=True,
            timeout=TIMEOUT,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        raise EmulatorError(DOSBOX_ERROR) from e
    lines = result.stdout.splitlines()
    return Path(lines[0].strip()).parent if lines else None


def bundled_candidates() -> Iterator[list[str]]:
    """Yield the DOSBox Staging that ships with the Windows installer."""
    if getattr(sys, "frozen", False):
        yield [str(Path(sys.executable).parent / "dosbox-staging" / "dosbox.exe")]


@cache
def has_opengl() -> bool:
    """Check whether this system has OpenGL 3.3.

    This is for extreme backwards compatibility, only.
    """
    if sys.platform != "win32":
        return True
    pg.display.init()
    try:
        pg.display.set_mode((1, 1), pg.OPENGL | pg.HIDDEN)
        # SDL quietly falls back to 1.1, so ask the context instead.
        get_string = ctypes.windll.opengl32.glGetString
        get_string.restype = ctypes.c_char_p
        version = get_string(GL_VERSION) or b""
    except (pg.error, OSError):
        return False
    finally:
        pg.display.quit()
    if match := re.match(rb"(\d+)\.(\d+)", version):
        return (int(match[1]), int(match[2])) >= MINIMUM_OPENGL
    return False


def windows_candidates(pattern: str) -> Iterator[list[str]]:
    """Yield the executables in Program Files that match the pattern."""
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
        if program_files := os.environ.get(var):
            for path in Path(program_files).glob(pattern):
                yield [str(path)]


def macos_candidates(command: list[str]) -> Iterator[list[str]]:
    """Yield the command on macOS only.

    Elsewhere, `open` is often xdg-open, which succeeds with any
    arguments as long as one of them is --version.
    """
    if sys.platform == "darwin":
        yield command


def get_command(error: str, candidates: Iterable[list[str]]) -> list[str]:
    """Return the first candidate command that works, or raise EmulatorError."""
    for command in candidates:
        if works(command):
            return command
    raise EmulatorError(error)


def get_executable(name: str, path: str) -> list[str]:
    """Return the command for the executable given on the command line.

    A file at the path wins over a command of that name on the PATH. It's
    made absolute, because emulators run in the game directory. Raise
    EmulatorError if the executable doesn't work.
    """
    file = Path(path) if Path(path).is_file() else Path(shutil.which(path) or path)
    command = [str(file.absolute())]
    if not works(command):
        option = f"--{name.lower()}"
        msg = f"""
{name} could not be started, because {path},
given with {option}, could not be run.
        """
        raise EmulatorError(msg)
    return command


def works(command: list[str]) -> bool:
    """Return whether the command can be executed."""
    try:
        subprocess.run(  # noqa: S603
            [*command, "--version"],
            capture_output=True,
            check=True,
            timeout=TIMEOUT,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False
    return True
