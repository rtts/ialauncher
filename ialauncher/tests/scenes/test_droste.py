"""Droste: title screens made of title screens."""

from unittest import mock

import pygame as pg

from ialauncher import options
from ialauncher.scenes.droste.droste.droste import Droste
from ialauncher.scenes.hero import Hero
from ialauncher.tests.support import HeadlessTestCase, Script, key


class TestDroste(HeadlessTestCase):
    """Droste."""

    loaded = True

    def test_nudge(self) -> Script:
        """Pressing plus once in Hero zooms in a tiny bit, even without warp."""
        self.enterContext(mock.patch.object(options, "warp", 0))
        yield Hero()
        droste = yield key(pg.K_PLUS)
        if not isinstance(droste, Droste):
            self.fail("Plus doesn't start Droste")
        while droste.pending:
            yield []
        self.assertGreater(droste.level, 0)
        self.assertIsNotNone(droste.base.mosaic)
        self.assertIsInstance((yield key(pg.K_ESCAPE)), Hero)
        self.assertIsNone((yield pg.event.Event(pg.QUIT)))
