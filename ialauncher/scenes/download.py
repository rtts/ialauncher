"""Title screen with progress bar while games are downloading."""

from typing import override

import pygame as pg

from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.scenes import Scene, TitleScreen
from ialauncher.utils import show_error


class Download(TitleScreen):
    """Download the game if needed, and continue with the next scene."""

    def __init__(
        self,
        game: Game,
        then: Scene,
        *,
        autoplay: bool = False,
        aborted: Scene | None = None,
    ) -> None:
        """Prepare to download the game."""
        self.game = game
        self.then = then
        self.autoplay = autoplay
        self.aborted = aborted
        super().__init__()

    @override
    def start(self) -> NextScene:
        """Start downloading, unless the game already is downloaded."""
        if self.game.is_downloaded() and not self.game.missing_roms():
            return self.then
        self.game.download(autoplay=self.autoplay)  # Spawns a new thread
        return None

    @override
    def update(self) -> NextScene:
        """Draw the progress bar once fetching, or show the error if it failed.

        When downloading for autoplay, remember the failure instead.
        """
        thread = self.game.download_thread
        if thread is None or not thread.is_alive():
            if thread is not None and thread.failed:
                if self.autoplay:
                    self.game.download_failed = True
                elif thread.error:
                    show_error(thread.error)
            elif thread is not None and thread.fetching:
                self.draw_progress(thread.progress)
            return self.then
        if thread.fetching:
            self.draw_progress(thread.progress)
        else:
            self.unchanged = True
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Abort on Escape."""
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
            return self.aborted or self.then
        return None

    @override
    def stop(self) -> None:
        """Cancel a download in progress.

        Canceling calls Thread.join, which waits for the download thread
        to finish. If the network is stalled, that can take up to 60
        seconds, and the window will be frozen until then.
        """
        if thread := self.game.download_thread:
            thread.cancel()
