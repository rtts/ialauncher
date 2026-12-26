"""Title screen with progress bar while games are loading.

We could technically load all the games in a fraction of a second,
but where's the fun in that?

So we load 30 games per frame and uncap the framerate. This allows
the loading time to double as a benchmark.
"""

from contextlib import suppress
from pathlib import Path
from threading import Thread
from typing import TYPE_CHECKING, override

import pygame as pg

import games as gd
from ialauncher import audio
from ialauncher.config import read_option
from ialauncher.emulator import EmulatorError, get_dosbox
from ialauncher.engine import NextScene
from ialauncher.game import MetadataError, downloaded_filenames, read_metadata_cache
from ialauncher.gamelist import gamelist
from ialauncher.scenes import TitleScreen
from ialauncher.scenes.dissolve import Dissolve
from ialauncher.scenes.hero import Hero
from ialauncher.scenes.install import Install
from ialauncher.scenes.starfield import Starfield
from ialauncher.utils import show_error

if TYPE_CHECKING:
    from ialauncher.game import Game


class Loading(TitleScreen):
    """Title screen with progress bar while games are loading."""

    def __init__(self, *, slurp: bool = False) -> None:
        """Find all games in the metadata cache, or else in their directories."""
        self.slurp = slurp
        self.games_dir = Path(gd.__file__).parent
        cache = read_metadata_cache(self.games_dir)
        self.todo: list[tuple[Path, dict[str, str] | None]] = [
            (self.games_dir / identifier, metadata)
            for identifier, metadata in cache.items()
        ] or [
            (entry, None)
            for entry in self.games_dir.iterdir()
            if (entry / "metadata.ini").exists()
        ]
        self.total = len(self.todo)
        self.downloading: Game | None = None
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
        """Load (or in slurp mode, download) games and draw the progress.

        Quit if DOSBox doesn't work or a game has invalid metadata.
        """
        checking = self.dosbox_check.is_alive()
        if self.dosbox_error:
            show_error(self.dosbox_error)
            return False
        try:
            if self.slurp:
                # Loading doesn't cap the frame rate and the download
                # happens in a separate thread, so cap the framerate to
                # prevent 100% CPU.
                self.clock.tick(30)

                if not checking:
                    self.download_game(30)
            else:
                self.load_games(30)
        except MetadataError as e:
            show_error(str(e))
            return False
        if not self.todo and not self.downloading:
            if not checking:
                return self.done()
            self.clock.tick(30)
        finished = self.total - len(self.todo) - bool(self.downloading)
        self.draw_progress(finished / max(self.total, 1))
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Quit on Escape."""
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
            return False
        return None

    @override
    def stop(self) -> None:
        """Cancel the download in progress.

        This waits for the download thread to terminate by calling
        Thread.join(). If the network is stalled, that can take up to
        60 seconds, and the window is frozen until then.

        Using processes instead of threads would fix this, but they
        don't play nice on Windows.
        """
        if self.downloading and (thread := self.downloading.download_thread):
            thread.cancel()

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
            path, metadata = self.todo.pop()
            gamelist.add(path, metadata)
            number_of_games -= 1

    def download_game(self, number_of_games: int) -> None:
        """Download the first of the next N games that is missing any downloads."""
        if self.downloading:
            thread = self.downloading.download_thread
            if thread is not None and thread.is_alive():
                return
            self.downloading = None
        while self.todo and number_of_games:
            path, _ = self.todo.pop()
            gamelist.add(path)
            game = gamelist.games[-1]
            files = downloaded_filenames(game.urls, game.gamedir.parent)
            if not all(file.is_file() for file in files):
                self.downloading = game
                game.download()
                return
            number_of_games -= 1

    def done(self) -> NextScene:
        """Choose the next scene."""
        if self.slurp:
            return False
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
        gamelist.watch()
        return Install(Dissolve(Hero()), first_run=Dissolve(Starfield(Hero())))
