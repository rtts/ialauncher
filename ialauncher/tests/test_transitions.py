"""Every scene transition in the docstring of ialauncher.scenes."""

import inspect
import math
import sys
import tempfile
import unittest
from unittest import mock

import pygame as pg

from ialauncher import config, options, scenes
from ialauncher.gamelist import gamelist
from ialauncher.scenes import hero as hero_module
from ialauncher.scenes import snake
from ialauncher.scenes.browse import IDLE
from ialauncher.scenes.crt import CRToff
from ialauncher.scenes.dissolve import Dissolve
from ialauncher.scenes.droste import Droste, Flight
from ialauncher.scenes.edit import Edit
from ialauncher.scenes.grid import Grid
from ialauncher.scenes.hero import ADVANCE, Hero
from ialauncher.scenes.install import Install
from ialauncher.scenes.loading import Loading
from ialauncher.scenes.starfield import Starfield, depth_at
from ialauncher.scenes.stars import Stars
from ialauncher.tests.support import Events, HeadlessTestCase, Script, click, key
from ialauncher.utils import letterbox


def collide(starfield: Starfield) -> Events:
    """Add a star that collides with the screen right away."""
    star = starfield.star(center=True)
    star.game = gamelist.games[1]
    star.z = depth_at(starfield.screen.get_height(), starfield.zoom)
    starfield.stars.append(star)
    return None


def fly(starfield: Starfield) -> Events:
    """Add a star that collides right away, with its flight planned."""
    collide(starfield)
    star = starfield.stars[-1]
    for game in gamelist.games:
        game.load_titlescreen()
    flight = Flight(star.game, letterbox(starfield.screen.get_rect()).size)
    flight.prepare(math.inf)
    starfield.flights.append((star, flight))
    return None


def steer(starfield: Starfield) -> Events:
    """Add a star that collides right away, slightly off center as if steered."""
    collide(starfield)
    starfield.stars[-1].x = 0.1
    return None


def click_first(grid: Grid) -> Events:
    """Click the first game of the grid."""
    _, cell = next(grid.cells())
    return click(cell.center)


def menu_space(grid: Grid) -> Events:
    """Open the menu of the first game, and press Space."""
    _, cell = next(grid.cells())
    return [click(cell.center, pg.BUTTON_RIGHT), *key(pg.K_SPACE)]


def zoom_to_snake(grid: Grid) -> Events:
    """Zoom out to one column short of Snake, and then one more."""
    grid.resize(snake.SNAKE_COLS - 1)
    return key(pg.K_MINUS)


def zoom_to_stars(grid: Grid) -> Events:
    """Zoom out to the most columns possible, and then try one more."""
    grid.resize(10_000)
    return key(pg.K_MINUS)


def skip_intro(intro: snake.Intro) -> Events:
    """Let all tiles disappear at once."""
    intro.tiles.clear()
    return None


def make_install() -> Install:
    """Return Install, continuing with Hero, or with Starfield on the first run."""
    return Install(Dissolve(Hero()), first_run=Dissolve(Starfield(Hero())))


class TestInstall(HeadlessTestCase):
    """The transitions from Install."""

    loaded = True

    def test_known(self) -> Script:
        """Install > Dissolve > Hero."""
        yield from self.expect(make_install())

    def test_enter(self) -> Script:
        """Install > enter > Dissolve > Starfield."""
        config.config_file().unlink()
        options.games_dir = None
        directory = self.enterContext(tempfile.TemporaryDirectory())

        def enter(install: Install) -> Events:
            install.text = directory
            return key(pg.K_RETURN)

        yield from self.expect(make_install(), enter)

    def test_create(self) -> Script:
        """Install > enter, Y > Dissolve > Starfield."""
        config.config_file().unlink()
        options.games_dir = None
        directory = self.enterContext(tempfile.TemporaryDirectory())

        def enter_y(install: Install) -> Events:
            install.text = f"{directory}/games"
            return [*key(pg.K_RETURN), *key(pg.K_y, unicode="y")]

        yield from self.expect(make_install(), enter_y)

    def test_escape(self) -> Script:
        """Install > escape > quit."""
        config.config_file().unlink()
        options.games_dir = None
        yield from self.expect(make_install(), key(pg.K_ESCAPE))


class TestLoading(HeadlessTestCase):
    """The transitions from Loading."""

    def test_loaded(self) -> Script:
        """Loading > Install > Dissolve > Hero."""
        yield from self.expect(Loading())

    def test_escape(self) -> Script:
        """Loading > escape > quit."""
        yield from self.expect(Loading(), key(pg.K_ESCAPE))


class TestHero(HeadlessTestCase):
    """The transitions from Hero."""

    loaded = True

    def test_enter(self) -> Script:
        """Hero > enter > CRToff > Download > Unzip > Play > CRTon > Hero."""
        yield from self.expect(Hero(), key(pg.K_RETURN))

    def test_ctrl_enter(self) -> Script:
        """Hero > ctrl-enter > Download > Unzip > Hero."""
        yield from self.expect(Hero(), key(pg.K_RETURN, pg.KMOD_LCTRL))

    def test_ctrl_r(self) -> Script:
        """Hero > ctrl-R > CRToff > Unzip > Record > CRTon > Hero."""
        self.qualify(gamelist.get_current_game())
        yield from self.expect(Hero(), key(pg.K_r, pg.KMOD_LCTRL, "\x12"))

    def test_ctrl_shift_r(self) -> Script:
        """Hero > ctrl-shift-R > CRToff > Unzip > Record > CRTon > Hero."""
        self.qualify(gamelist.get_current_game(), "ready")
        yield from self.expect(
            Hero(), key(pg.K_r, pg.KMOD_LCTRL | pg.KMOD_LSHIFT, "\x12")
        )

    def test_ctrl_a(self) -> Script:
        """Hero > ctrl-A > CRToff > Unzip > Autoplay > CRTon > Hero."""
        self.qualify(gamelist.get_current_game())
        yield from self.expect(Hero(), key(pg.K_a, pg.KMOD_LCTRL, "\x01"))

    def test_space(self) -> Script:
        """Hero > space > CRToff > Download > Unzip > Autoplay > CRTon > Hero."""
        self.qualify(gamelist.get_current_game())
        yield from self.expect(Hero(), key(pg.K_SPACE))

    def test_space_without_autoplay(self) -> Script:
        """Hero > space > Dissolve > Hero."""
        options.autoplay = False
        yield from self.expect(Hero(), key(pg.K_SPACE))

    def test_slideshow_without_autoplay(self) -> Script:
        """Hero > ADVANCE > Dissolve > Hero."""
        options.autoplay = False
        yield from self.expect(Hero(), pg.event.Event(ADVANCE))

    def test_space_not_autoplayable(self) -> Script:
        """Hero > space > Dissolve > Hero."""
        options.autoplay = True
        self.game().autoplay = 0
        gamelist.current_game = 0
        yield from self.expect(Hero(), key(pg.K_SPACE))

    def test_slideshow_not_autoplayable(self) -> Script:
        """Hero > ADVANCE > Dissolve > Hero."""
        options.autoplay = True
        self.game().autoplay = 0
        gamelist.current_game = 0
        yield from self.expect(Hero(), pg.event.Event(ADVANCE))

    def test_slideshow(self) -> Script:
        """Hero > ADVANCE > CRToff > Download > Unzip > Autoplay > CRTon > Hero."""
        self.qualify(gamelist.get_current_game())
        yield from self.expect(Hero(), pg.event.Event(ADVANCE))

    def test_after_screensaver(self) -> Script:
        """Hero > CRToff > Download > Unzip > Autoplay > Starfield."""
        self.enterContext(mock.patch.object(hero_module, "AFTERGLOW", 1))
        self.qualify(gamelist.get_current_game())
        yield from self.expect(Hero(screensaver=True))

    def test_idle(self) -> Script:
        """Hero > IDLE > Starfield."""
        yield from self.expect(Hero(), pg.event.Event(IDLE))

    def test_delete(self) -> Script:
        """Hero > delete > Starfield."""
        yield from self.expect(Hero(), key(pg.K_DELETE))

    def test_minus(self) -> Script:
        """Hero > minus > Grid."""
        yield from self.expect(Hero(), key(pg.K_MINUS))

    def test_plus(self) -> Script:
        """Hero > plus > Droste."""
        yield from self.expect(Hero(), key(pg.K_PLUS))

    def test_metadata(self) -> Script:
        """Hero > METADATA > Hero."""
        yield from self.expect(Hero(), self.change_metadata)

    def test_ctrl_e(self) -> Script:
        """Hero > ctrl-E > Edit."""
        yield from self.expect(Hero(), key(pg.K_e, pg.KMOD_LCTRL, "\x05"))

    def test_escape(self) -> Script:
        """Hero > escape > quit."""
        yield from self.expect(Hero(), key(pg.K_ESCAPE))


class TestGrid(HeadlessTestCase):
    """The transitions from Grid."""

    loaded = True

    def test_click(self) -> Script:
        """Grid > click > Download > Unzip > Play > Grid."""
        yield from self.expect(Grid(), click_first)

    def test_ctrl_click(self) -> Script:
        """Grid > ctrl-click > Download > Unzip > Grid."""
        self.enterContext(mock.patch.object(pg.key, "get_mods", lambda: pg.KMOD_LCTRL))
        yield from self.expect(Grid(), click_first)

    def test_space(self) -> Script:
        """Grid > right-click, space > Download > Unzip > Autoplay > Grid."""
        self.qualify(gamelist.get_current_game())
        yield from self.expect(Grid(), menu_space)

    def test_escape(self) -> Script:
        """Grid > escape > Hero."""
        yield from self.expect(Grid(), key(pg.K_ESCAPE))

    def test_plus(self) -> Script:
        """Grid > plus > Hero."""
        yield from self.expect(Grid(), key(pg.K_PLUS))

    def test_metadata(self) -> Script:
        """Grid > METADATA > Hero."""
        yield from self.expect(Grid(), self.change_metadata)

    def test_zoom(self) -> Script:
        """Grid > zoom > Intro > Snake > Grid."""
        tile = pg.Surface((1, 1))
        self.enterContext(mock.patch.object(snake.Intro, "title", return_value=tile))
        yield from self.expect(
            Grid(),
            zoom_to_snake,
            {snake.Intro: skip_intro, snake.Snake: key(pg.K_ESCAPE)},
        )

    def test_zoom_out(self) -> Script:
        """Grid > zoom out > Stars > Hero."""
        yield from self.expect(Grid(), zoom_to_stars, {Stars: self.exit_stars})

    def test_idle(self) -> Script:
        """Grid > IDLE > Starfield."""
        yield from self.expect(Grid(), pg.event.Event(IDLE))

    def test_delete(self) -> Script:
        """Grid > delete > Starfield."""
        yield from self.expect(Grid(), key(pg.K_DELETE))


class TestScreensaver(HeadlessTestCase):
    """The transitions from Starfield and Stars."""

    loaded = True

    def test_collision(self) -> Script:
        """Starfield > collision > Hero."""
        yield from self.expect(Starfield(Hero()), collide)

    def test_flight(self) -> Script:
        """Starfield > collision > Wormhole > CRToff > Download > Unzip > Autoplay > Starfield."""  # noqa: E501
        self.qualify(gamelist.games[1])
        yield from self.expect(Starfield(Hero()), fly)

    def test_flight_without_autoplay(self) -> Script:
        """Starfield > collision > Wormhole > Hero."""
        options.autoplay = False
        yield from self.expect(Starfield(Hero()), fly)

    def test_escape_download(self) -> Script:
        """Download > escape > CRTon > Hero."""
        self.finish_jobs = False
        crt_off = Starfield.autoplay(self.game())
        if not isinstance(crt_off, CRToff):
            self.fail("The CRT stays on")
        yield from self.expect(crt_off.then, key(pg.K_ESCAPE))
        self.assertTrue(self.downloads[0].cancelled.is_set())

    def test_steer(self) -> Script:
        """Starfield > steer > Fadein > Hero."""
        yield from self.expect(Starfield(Hero()), steer)

    def test_escape_to_hero(self) -> Script:
        """Starfield > escape > Hero."""
        yield from self.expect(Starfield(Hero()), key(pg.K_ESCAPE))

    def test_escape_to_grid(self) -> Script:
        """Starfield > escape > Grid."""
        yield from self.expect(Starfield(Grid()), key(pg.K_ESCAPE))

    def test_exit(self) -> Script:
        """Stars > exit > Hero."""
        yield from self.expect(Stars(Grid()), self.exit_stars)


class TestEdit(HeadlessTestCase):
    """The transitions from Edit."""

    loaded = True

    def test_escape(self) -> Script:
        """Edit > escape > Hero."""
        yield from self.expect(Edit(), key(pg.K_ESCAPE))

    def test_metadata(self) -> Script:
        """Edit > METADATA > Edit."""
        yield from self.expect(Edit(), self.change_metadata)


class TestDroste(HeadlessTestCase):
    """The transition from Droste."""

    loaded = True

    def test_escape(self) -> Script:
        """Droste > escape > Hero."""
        game = self.game()
        game.load_titlescreen()
        yield from self.expect(Droste(game, Hero()), key(pg.K_ESCAPE))


class TestAny(HeadlessTestCase):
    """The transition from any scene."""

    loaded = True

    def test_close_hero(self) -> Script:
        """Any > close > quit."""
        yield from self.expect(Hero(), pg.event.Event(pg.QUIT))

    def test_close_grid(self) -> Script:
        """Any > close > quit."""
        yield from self.expect(Grid(), pg.event.Event(pg.QUIT))


class TestDocstring(unittest.TestCase):
    """The docstring of ialauncher.scenes."""

    def test_all_tested(self) -> None:
        """Every transition in the docstring has a test, and every test is in it."""
        documented = {
            line.removeprefix("- ")
            for line in (scenes.__doc__ or "").splitlines()
            if line.startswith("- ")
        }
        tested = {
            (method.__doc__ or "").removesuffix(".")
            for _, case in inspect.getmembers(sys.modules[__name__], inspect.isclass)
            if issubclass(case, HeadlessTestCase) and case is not HeadlessTestCase
            for name, method in vars(case).items()
            if name.startswith("test_")
        }
        self.assertEqual(tested, documented)
