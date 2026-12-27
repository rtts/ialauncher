"""Wave like a flag."""

import math
from typing import override

import pygame as pg

from ialauncher.bios import held_keys
from ialauncher.engine import NextScene
from ialauncher.scenes import BLACK, GRID_LARGER, GRID_SMALLER, Scene

AMPLITUDE = 0.003
WAVES = 10
SPEED = 3


class Wobbler(Scene):
    """Shift the rows and columns of the referrer along two sine waves."""

    def __init__(self, referrer: Scene) -> None:
        """Store scene to hand back to."""
        super().__init__()
        self.referrer = referrer

    @override
    def start(self) -> NextScene:
        """Take the picture: the referrer's next frame."""
        self.screen.fill(BLACK)
        self.referrer.draw()
        self.picture = self.screen.copy()
        self.held = set(held_keys)
        return None

    @override
    def update(self) -> NextScene:
        """Shift every row sideways, and then every column up or down."""
        screen = self.screen
        width, height = screen.get_size()
        time = pg.time.get_ticks() / 1000 * SPEED

        def wave(pos: int) -> int:
            angle = math.tau * WAVES * pos / width + time
            return round(AMPLITUDE * height * math.sin(angle))

        pg.transform.scale(self.picture, (width, height), screen)
        strip = math.ceil(height / 720)
        for y in range(0, height, strip):
            screen.set_clip((0, y, width, strip))
            screen.scroll(wave(y), 0, pg.SCROLL_REPEAT)
        for x in range(0, width, strip):
            screen.set_clip((x, 0, strip, height))
            screen.scroll(0, wave(x), pg.SCROLL_REPEAT)
        screen.set_clip(None)
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Hand back on plus or minus, unless it's still held."""
        if event.type == pg.KEYUP:
            self.held.discard(event.key)
        zoom_keys = (GRID_LARGER | GRID_SMALLER) - self.held
        if event.type == pg.KEYDOWN and event.key in zoom_keys:
            return self.referrer
        return None
