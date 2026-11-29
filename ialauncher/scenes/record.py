"""Play the game, and record how long it ran as its autoplay seconds."""

from time import monotonic
from typing import override

from ialauncher.engine import NextScene
from ialauncher.game import Game

from . import Scene
from .play import Play


class Record(Play):
    """Play the game, and when it exits, save autoplay = n to metadata.ini."""

    def __init__(self, game: Game, then: Scene) -> None:
        """Prepare to play the game as if autoplaying it."""
        super().__init__(game, then, autoplay=True)

    @override
    def update(self) -> NextScene:
        """Start the clock with the game, and save the time when it exits."""
        if self.emulator is None:
            self.started = monotonic()
        next_scene = super().update()
        if next_scene is self.then and self.emulator is not None:
            self.game.autoplay = round(monotonic() - self.started)
            self.game.save_metadata("autoplay", str(self.game.autoplay))
        return next_scene
