"""Fade to or from a color, black by default."""

from typing import override

import pygame as pg

from ialauncher.engine import NextScene
from ialauncher.scenes import BLACK, Scene

FRAMES = 60


class Fade(Scene):
    """Fade a picture over a color from one opacity to another."""

    picture: pg.Surface
    opacity: tuple[int, int]

    def __init__(self, then: Scene, *, color: tuple[int, int, int] = BLACK) -> None:
        """Prepare to fade to or from the color, and continue with the next scene."""
        super().__init__()
        self.then = then
        self.color = color
        self.frame = 0

    @override
    def update(self) -> NextScene:
        """Draw the picture over the color at the next opacity."""
        self.frame += 1
        self.picture.set_alpha(int(pg.math.lerp(*self.opacity, self.frame / FRAMES)))
        self.screen.fill(self.color)
        self.screen.blit(self.picture, (0, 0))
        return self.then if self.frame >= FRAMES else None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Ignore everything."""
        return None


class Fadeout(Fade):
    """Fade from last frame to color."""

    opacity = 255, 0

    @override
    def start(self) -> NextScene:
        """Take a picture of the last frame."""
        self.picture = self.screen.copy()
        return None


class Fadein(Fade):
    """Fade from color to first frame of next scene."""

    opacity = 0, 255

    @override
    def start(self) -> NextScene:
        """Take a picture of the next scene's first frame."""
        self.screen.fill(BLACK)
        self.then.screen = self.screen
        self.then.draw()
        self.picture = self.screen.copy()
        return None
