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
        self.enterContext(
            mock.patch.object(
                loading_module, "get_dosbox", side_effect=EmulatorError("Oops")
            )
        )
        yield Loading()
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

    def test_slurp(self) -> Script:
        """Slurping downloads every game, and then quits."""
        loading = Loading(slurp=True)
        del loading.todo[3:]
        loading.total = 3
        yield loading
        yield from self.wait_until_quit()
        self.assertEqual(len(self.downloads), 3)
        self.assertEqual(set(self.files.values()), {"downloaded"})

    def test_slurp_downloaded(self) -> Script:
        """With every game downloaded, slurping fills the bar over many frames."""
        self.enterContext(
            mock.patch.object(loading_module, "downloaded_filenames", return_value=[])
        )
        frames = 0
        scene = yield Loading(slurp=True)
        while scene is not None:
            frames += 1
            scene = yield None
        self.assertGreater(frames, 10)
        self.assertEqual(self.downloads, [])
