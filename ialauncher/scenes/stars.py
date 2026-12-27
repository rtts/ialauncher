"""Starfield Simulation running as a 16-bit executable in DOSBox."""

from pathlib import Path
from typing import override

from ialauncher.bios import held_keys
from ialauncher.emulator import get_dosbox_command, get_dosbox_options
from ialauncher.engine import NextScene
from ialauncher.game import Emulator, Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes import Scene, hero
from ialauncher.scenes.play import Play


class StarsExe(Game):
    """STARS.EXE."""

    def __init__(self) -> None:
        """Create the game without a metadata.ini."""
        metadata = {"title": "STARS.EXE", "year": "", "url": "", "size": "0"}
        super().__init__(Path(__file__).parent, metadata)

    @property
    @override
    def datadir(self) -> Path:
        """Return the directory of stars.exe."""
        return self.path

    @override
    def is_ready(self) -> bool:
        """Return True, because there is nothing to download."""
        return True

    @override
    def start(self, *, autorun: bool = True, autoplay: bool = False) -> Emulator:
        """Start stars.exe and return the thread that runs DOSBox."""
        options = [
            *get_dosbox_options(),
            *["--set", "dos_rate=host", "--set", "vsync=on"],
            *["-c", "@mixer pcspeaker 100 /noshow"],
        ]
        command = [*get_dosbox_command(), "stars.exe", *options, "-exit"]
        emulator = Emulator(self, command)
        emulator.start()
        return emulator


class Stars(Play):
    """Play STARS.EXE, and continue with a random game in Hero."""

    def __init__(self, _: Scene) -> None:
        """Prepare to play stars.exe."""
        gamelist.select_game(gamelist.random_game())
        super().__init__(StarsExe(), hero.Hero())

    @override
    def update(self) -> NextScene:
        """Wait until all keys are released before starting stars.exe."""
        if self.emulator is None and held_keys:
            self.unchanged = True
            return None
        return super().update()
