"""Starfield and Stars: the screensaver."""

from unittest import mock

import pygame as pg

from ialauncher.scenes import BLACK
from ialauncher.scenes import starfield as starfield_module
from ialauncher.scenes.fade import Fadein
from ialauncher.scenes.grid import Grid
from ialauncher.scenes.hero import ADVANCE, Hero
from ialauncher.scenes.starfield import Starfield
from ialauncher.scenes.stars import Stars
from ialauncher.tests.support import HeadlessTestCase, Script, key, screen


class TestStarfield(HeadlessTestCase):
    """Starfield."""

    loaded = True

    def test_far_to_near(self) -> Script:
        """Stars are drawn from far to near, also after adding a center star."""
        starfield = Starfield(Hero())
        yield starfield
        starfield.add_center_star()
        yield None
        depths = [star.z for star in starfield.stars]
        self.assertEqual(depths, sorted(depths, reverse=True))
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_low_framerate(self) -> Script:
        """The center star collides even when a step skips its collision depth."""
        with mock.patch.object(starfield_module, "FPS", 6):
            starfield = Starfield(Hero())
            scene = yield starfield
            starfield.add_center_star()
            while isinstance(scene, Starfield):
                scene = yield None
        self.assertIsInstance(scene, Fadein)
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))

    def test_steered_collision(self) -> Script:
        """Hero doesn't autoplay after colliding with a star without a landing."""
        starfield = Starfield(Hero())
        yield starfield
        star = starfield.star(center=True)
        self.qualify(star.game)
        set_timer = self.enterContext(
            mock.patch.object(pg.time, "set_timer", wraps=pg.time.set_timer)
        )
        starfield.collide(star)
        yield from self.wait_for(Hero)
        timers = [call.args for call in set_timer.call_args_list]
        self.assertEqual({t for t in timers if t[0] == ADVANCE}, {(ADVANCE, 0)})
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))


class TestPlan(HeadlessTestCase):
    """Planning landings."""

    loaded = True

    def test_budget(self) -> None:
        """Landings get a share of the frame time, but never of a very long frame."""
        starfield = Starfield(Hero())
        starfield.screen = pg.Surface((320, 200))
        landing = mock.Mock(ready=False)
        star = starfield.star()
        starfield.stars = [star]
        starfield.center, starfield.landing = star, landing
        self.enterContext(
            mock.patch.object(starfield_module.time, "perf_counter", return_value=0)
        )
        for milliseconds, budget in ((0, 0), (50, 0.01), (5000, 0.02)):
            starfield.clock = mock.Mock()
            starfield.clock.get_time.return_value = milliseconds
            starfield.plan()
            self.assertAlmostEqual(landing.prepare.call_args.args[0], budget)


class TestStars(HeadlessTestCase):
    """Stars."""

    loaded = True

    def test_stars(self) -> Script:
        """The screen is black while stars.exe runs, and keys are ignored."""
        self.keep_running = True
        yield Stars(Grid())
        self.assertIsInstance((yield key(pg.K_ESCAPE)), Stars)
        self.assertEqual(screen().get_at((0, 0)), BLACK)
        self.assertEqual([e.game.title for e in self.emulators], ["STARS.EXE"])
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))
