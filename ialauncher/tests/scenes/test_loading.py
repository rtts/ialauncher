"""Loading: loading all games behind a progress bar."""

from threading import Event
from unittest import mock

import pygame as pg

from ialauncher.emulator import EmulatorError
from ialauncher.gamelist import gamelist
from ialauncher.scenes import loading as loading_module
from ialauncher.scenes.hero import Hero
from ialauncher.scenes.loading import Loading
from ialauncher.tests.support import GAMES_DIR, HeadlessTestCase, Script, find_games


class TestLoading(HeadlessTestCase):
    """Loading."""

    def test_loading(self) -> Script:
        """All games are loaded in alphabetical order, starting with a random one."""
        yield Loading()
        yield from self.wait_for(Hero)
        names = [game.identifier for game in gamelist.all_games]
        self.assertEqual(sorted(names), sorted(find_games(GAMES_DIR)))
        self.assertEqual(names, sorted(names, key=str.lower))
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_main(self) -> Script:
        """The app starts with Loading, which continues past Install right away."""
        yield None
        yield from self.wait_for(Hero)
        self.assertEqual(self.trace, ["Loading", "Install", "Dissolve", "Hero"])
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_dosbox_error(self) -> Script:
        """Without a working DOSBox, the app shows the error and quits."""
        ready = Event()
        self.addCleanup(ready.set)

        def get_dosbox() -> None:
            ready.wait()
            msg = "Oops"
            raise EmulatorError(msg)

        self.enterContext(mock.patch.object(loading_module, "get_dosbox", get_dosbox))
        yield Loading()
        ready.set()
        yield from self.wait_until_quit()
        self.assertEqual(self.errors, ["Oops"])
        self.assertEqual(self.trace, ["Loading"])

    def test_slow_dosbox(self) -> Script:
        """Loading waits for DOSBox."""
        ready = Event()
        self.addCleanup(ready.set)
        self.enterContext(mock.patch.object(loading_module, "get_dosbox", ready.wait))
        loading = Loading()
        yield loading
        for _ in range(100):
            self.assertIs((yield None), loading)
        self.assertEqual(loading.todo, [])
        ready.set()
        yield from self.wait_for(Hero)
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))
