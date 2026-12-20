"""Loading: loading all games behind a progress bar."""

from unittest import mock

import pygame as pg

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
