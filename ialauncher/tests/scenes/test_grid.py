"""Grid: all games in a grid, with a menu."""

from unittest import mock

import pygame as pg

from ialauncher import engine
from ialauncher.gamelist import gamelist
from ialauncher.scenes import play
from ialauncher.scenes.grid import SMALLEST_TILE, Grid
from ialauncher.scenes.starfield import Starfield
from ialauncher.scenes.stars import Stars
from ialauncher.scenes.wobbler import Wobbler
from ialauncher.tests.support import HeadlessTestCase, Script, click, key


class TestGrid(HeadlessTestCase):
    """Grid."""

    loaded = True

    def test_zoom(self) -> Script:
        """Minus shows more columns, Plus fewer."""
        grid = Grid()
        yield grid
        self.assertEqual(grid.cols, 2)
        yield key(pg.K_MINUS)
        self.assertEqual(grid.cols, 3)
        yield key(pg.K_PLUS)
        self.assertEqual(grid.cols, 2)
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_hold(self) -> Script:
        """A held key doesn't leave Wobbler, or launch stars.exe, until released."""
        grid = Grid()
        yield grid
        self.keep_running = True
        press, release = key(pg.K_MINUS)
        for cols, scene in ((20, Wobbler), (grid.screen.get_width(), Stars)):
            with self.subTest(scene=scene.__name__):
                grid.resize(cols - 1)
                self.assertIsInstance((yield press), scene)
                self.assertIsInstance((yield press), scene)
                self.assertEqual(self.emulators, [])
                self.assertIsInstance((yield release), scene)
                if scene is Wobbler:
                    self.assertIs((yield [press, release]), grid)
        self.assertEqual(len(self.emulators), 1)
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_smallest(self) -> Script:
        """Stars starts as soon as the title screens are 4x3 pixels."""
        grid = Grid()
        yield grid
        grid.resize(61)
        while grid.tile_size > SMALLEST_TILE:
            self.assertIs(grid.zoom(grid.cols + 1) is None, grid.tile_size > (4, 3))
        self.assertEqual(grid.tile_size, (4, 3))
        cols = grid.cols
        self.assertIsNone(grid.zoom(cols - 1))
        self.assertIsInstance(grid.zoom(cols), Stars)
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_escape(self) -> Script:
        """Escape toggles the screensaver, but only once until released."""
        grid = Grid()
        yield grid
        press, release = key(pg.K_ESCAPE)
        grid.resize(5)
        self.assertIsInstance((yield press), Starfield)
        self.assertIsInstance((yield press), Starfield)
        self.assertIsInstance((yield release), Starfield)
        self.assertIs((yield press), grid)
        self.assertIs((yield press), grid)
        self.assertEqual(grid.cols, 5)
        yield release
        _, cell = next(grid.cells())
        yield click(cell.center, pg.BUTTON_RIGHT)
        self.assertIs((yield press), grid)
        self.assertIsNone(grid.menu)
        self.assertIs((yield press), grid)
        yield release
        self.assertIsInstance((yield press), Starfield)
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_select(self) -> Script:
        """Pointing at a game selects it."""
        grid = Grid()
        yield grid
        pos, cell = list(grid.cells())[1]
        yield pg.event.Event(pg.MOUSEMOTION, pos=cell.center, rel=(0, 0), buttons=())
        self.assertEqual(gamelist.current_game, pos % len(gamelist.games))
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_menu(self) -> Script:
        """Right-clicking opens the menu, Escape closes it, and Enter plays."""
        grid = Grid()
        yield grid
        _, cell = next(grid.cells())
        yield click(cell.center, pg.BUTTON_RIGHT)
        self.assertIsNotNone(grid.menu)
        yield key(pg.K_ESCAPE)
        self.assertIsNone(grid.menu)
        yield click(cell.center, pg.BUTTON_RIGHT)
        yield key(pg.K_RETURN)
        self.assertIs((yield from self.wait_for(Grid)), grid)
        self.assertEqual(len(self.emulators), 1)
        self.assertEqual(self.trace, ["Grid", "Download", "Unzip", "Play", "Grid"])
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_space(self) -> Script:
        """Space only autoplays with the menu open, and the timer stops the game."""
        game = self.qualify(gamelist.get_current_game())
        timers = []

        def timer(seconds: float, stop: object) -> mock.Mock:
            timers.append((seconds, stop))
            return mock.Mock()

        self.enterContext(mock.patch.object(play, "Timer", timer))
        grid = Grid()
        yield grid
        yield key(pg.K_SPACE)
        self.assertEqual(self.trace, ["Grid"])
        _, cell = next(grid.cells())
        yield click(cell.center, pg.BUTTON_RIGHT)
        if grid.menu is None:
            self.fail("No menu")
        self.assertEqual(grid.menu.labels[0], "Autoplay game")
        yield key(pg.K_SPACE)
        self.assertIs((yield from self.wait_for(Grid)), grid)
        self.assertEqual(self.trace, ["Grid", "Download", "Unzip", "Autoplay", "Grid"])
        self.assertTrue(self.emulators[0].autoplay)
        [(seconds, stop)] = timers
        self.assertEqual(seconds, game.autoplay)
        self.assertEqual(stop, self.emulators[0].stop)
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_layout(self) -> Script:
        """The grid is laid out again when the window changes size."""
        grid = Grid()
        yield grid
        self.enterContext(mock.patch.object(engine, "window_size", [800, 500]))
        engine.set_mode(fullscreen=False)
        yield None
        self.assertEqual(grid.layout_size, (800, 500))
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))
