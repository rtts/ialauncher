"""Starfield Simulation running as a 16-bit executable in DOSBox."""

import subprocess
from pathlib import Path
from typing import override

from ialauncher.emulator import NO_WINDOW, get_dosbox_command, get_dosbox_options
from ialauncher.engine import NextScene
from ialauncher.gamelist import gamelist
from ialauncher.scenes import Blackout, hero


class Stars(Blackout):
    """A black screen behind STARS.EXE."""

    dosbox: subprocess.Popen[bytes]

    @override
    def start(self) -> NextScene:
        """Start stars.exe."""
        options = [
            *get_dosbox_options(),
            *["--set", "dos_rate=host", "--set", "vsync=on"],
            *["-c", "@mixer pcspeaker 100 /noshow"],
        ]
        command = [*get_dosbox_command(), "stars.exe", *options, "-exit"]
        self.dosbox = subprocess.Popen(  # noqa: S603
            command, cwd=Path(__file__).parent, creationflags=NO_WINDOW
        )
        return None

    @override
    def update(self) -> NextScene:
        """Stay black, and show a random game once stars.exe exits."""
        super().update()
        if self.dosbox.poll() is None:
            return None
        gamelist.select_game(gamelist.random_game())
        return hero.Hero()
