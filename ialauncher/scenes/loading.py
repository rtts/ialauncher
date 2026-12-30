"""Title screen with progress bar while games are loading.

We could technically load all the games in a fraction of a second,
but where's the fun in that?

So we load 30 games per frame and uncap the framerate. This allows
the loading time to double as a benchmark.
"""

from contextlib import suppress
from pathlib import Path
from threading import Thread
from typing import override

import pygame as pg

import games as gd
from ialauncher import audio
from ialauncher.cache import read_cache
from ialauncher.config import read_option
from ialauncher.emulator import EmulatorError, get_dosbox
from ialauncher.engine import NextScene
from ialauncher.game import MetadataError
from ialauncher.gamelist import gamelist
from ialauncher.scenes import TitleScreen
from ialauncher.scenes.dissolve import Dissolve
from ialauncher.scenes.hero import Hero
from ialauncher.scenes.install import Install
from ialauncher.scenes.starfield import Starfield
from ialauncher.utils import show_error


class Loading(TitleScreen):
    """Title screen with progress bar while games are loading."""

    def __init__(self) -> None:
        """Find all games in the metadata cache, or else in their directories."""
        self.games_dir = Path(gd.__file__).parent
        names, self.cached = read_cache(self.games_dir)
        self.todo = [self.games_dir / name for name in reversed(names)] or [
            entry
            for entry in self.games_dir.iterdir()
            if (entry / "metadata.ini").exists()
        ]
        self.total = len(self.todo)
        self.dosbox_check = Thread(target=self.check_dosbox, daemon=True)
        self.dosbox_error = ""
        super().__init__()

    @override
    def start(self) -> NextScene:
        """Open the audio device, and check DOSBox in the background."""
        audio.keep_open()
        self.dosbox_check.start()
        return None

    @override
    def update(self) -> NextScene:
        """Load games and draw the progress.

        Quit if DOSBox doesn't work or a game has invalid metadata.
        """
        checking = self.dosbox_check.is_alive()
        if self.dosbox_error:
            show_error(self.dosbox_error)
            return False
        try:
            self.load_games(30)
        except MetadataError as e:
            show_error(str(e))
            return False
        finished = self.total - len(self.todo)
        self.draw_progress(finished / max(self.total, 1))
        if not self.todo:
            if not checking:
                return self.done()
            self.clock.tick(30)
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Quit on Escape."""
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
            return False
        return None

    @override
    def get_events(self) -> list[pg.event.Event]:
        """Uncap the frame rate."""
        return pg.event.get()

    def check_dosbox(self) -> None:
        """Find DOSBox, and remember the error if it doesn't work."""
        try:
            get_dosbox()
        except EmulatorError as e:
            self.dosbox_error = str(e).strip()

    def load_games(self, number_of_games: int) -> None:
        """Load the next N games."""
        while self.todo and number_of_games:
            gamelist.add(self.todo.pop(), next(self.cached, None))
            number_of_games -= 1

    def done(self) -> NextScene:
        """Choose the next scene."""
        if not gamelist.games:
            show_error(
                f"No games were found!\n\nThere are no games in {self.games_dir}"
            )
            return False
        gamelist.sort()
        with suppress(ValueError):
            gamelist.rotation = float(read_option("rotation") or gamelist.rotation)
        current = read_option("current_game")
        games = (game for game in gamelist.games if game.identifier == current)
        gamelist.select_game(next(games, None) or gamelist.random_game())
        gamelist.load_titlescreens()
        starfield = Dissolve(Starfield(Hero()))
        return Install(
            Dissolve(Hero()) if gamelist.loader else starfield, first_run=starfield
        )
