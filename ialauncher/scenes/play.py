"""The boring scene in the background while you are playing a game."""

from typing import override

import pygame as pg

from ialauncher import vga
from ialauncher.emulator import EmulatorError, get_dosbox_command
from ialauncher.engine import NextScene
from ialauncher.game import EMULATOR_FAILED, Emulator, Game
from ialauncher.utils import TEXT_MODE, show_error

from . import BLACK, LIGHT_GRAY, Blackout, Scene


class Play(Blackout):
    """Start the game, and continue with the next scene when it exits.

    When started from the grid with wait=False, continue immediately
    so the grid will be shown while you're playing.
    """

    def __init__(
        self,
        game: Game,
        then: Scene,
        *,
        autorun: bool = True,
        wait: bool = True,
        autoplay: bool = False,
    ) -> None:
        """Prepare to play the game."""
        super().__init__()
        self.game = game
        self.then = then
        self.autorun = autorun
        self.wait = wait
        self.autoplay = autoplay
        self.emulator: Emulator | None = None

    @override
    def update(self) -> NextScene:
        """Start the game if it's ready, and continue when it exits.

        The error, if any, is posted just before the game exits, so
        handle it now, before changing scenes clears it.
        """
        if self.emulator is None:
            if not self.game.is_ready():  # Downloading or unzipping failed
                return self.then
            self.emulator = self.game.emulator = self.game.start(
                autorun=self.autorun, autoplay=self.autoplay
            )
            if not self.wait:
                return self.then
        super().update()
        if not self.unchanged:
            self.draw_now_playing()
        if self.emulator.is_alive():
            return None
        for event in pg.event.get(EMULATOR_FAILED):
            self.handle(event)
        return self.then

    def draw_now_playing(self) -> None:
        """Draw the title of the game in the center of the black screen."""
        text = f"Now playing: {self.game.title}"
        column, row = (TEXT_MODE[0] - len(text)) // 2, TEXT_MODE[1] // 2
        vga.buffer.write(column, row, text, (LIGHT_GRAY, BLACK))

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Show the error when the game exits suspiciously quickly."""
        if event.type == EMULATOR_FAILED:
            show_error(event.message)
        return None


class Autoplay(Play):
    """Play the game for its autoplay seconds, and continue with the next scene.

    Continue right away if the game doesn't qualify.
    """

    def __init__(self, game: Game, then: Scene) -> None:
        """Prepare to play the game."""
        super().__init__(game, then, autoplay=True)
        self.deadline = 0

    @override
    def update(self) -> NextScene:
        """Stop the game when time is up."""
        if self.emulator is None:
            if not self.qualifies(self.game):
                return self.then
            self.deadline = pg.time.get_ticks() + self.game.autoplay * 1000
        elif (
            self.emulator.is_alive()
            and not self.emulator.stopped
            and pg.time.get_ticks() >= self.deadline
        ):
            self.emulator.stop()
        return super().update()

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Ignore everything, including errors. The show must go on."""
        return None

    @staticmethod
    def qualifies(game: Game) -> bool:
        """Return whether the game qualifies to autoplay.

        A game that failed to download for autoplay before doesn't, until
        it's downloaded some other way.
        """
        if game.download_failed and not game.is_downloaded():
            return False
        if not game.autoplay:
            return False
        if game.engine != "dosbox" or not game.emulator_start:
            return False
        try:
            get_dosbox_command()
        except EmulatorError:
            return False
        return True
