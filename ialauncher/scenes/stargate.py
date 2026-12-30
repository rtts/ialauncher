"""The Stargate sequence in 2001: A Space Odyssey."""

import random
from functools import cache
from itertools import cycle, product
from math import dist
from typing import TYPE_CHECKING, override

import pygame as pg

from ialauncher import options
from ialauncher.cga import cga
from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes import BLACK, WARP_KEYS, accelerate
from ialauncher.scenes.droste.library import Library, get_library, title
from ialauncher.scenes.droste.tiles import thumbnail
from ialauncher.scenes.snake import Field

if TYPE_CHECKING:
    from ialauncher.scenes.grid import Grid

FPS = 60
WIDTH = 80
PIXEL_RATIO = 4 / 3
SPEED = 1
BRAKE = 0.01
STRETCH = 20
SMEAR = 48
TITLE = 320, 240
ZOOM = 6
COLUMNS = 4
LENGTH = COLUMNS * TITLE[0]
SHADES = 0xEEE
VARIANTS = 16


class Stargate(Field):
    """The Stargate sequence in 2001: A Space Odyssey."""

    def __init__(self, referrer: "Grid") -> None:
        """Store scene to hand back to."""
        super().__init__(referrer)
        self.front: float = STRETCH * (WIDTH // 2 + 1)
        self.position = LENGTH + 1 - self.front
        self.paused = False
        self.mode: object = None

    @override
    def start(self) -> NextScene:
        """Wait for all title screens, and cover both walls with random ones."""
        if gamelist.loader:
            gamelist.loader.join()
        games = tuple(g for g in gamelist.all_games if g.color and g.thumbnails)
        self.palette = palette(get_library(games))
        self.games = cycle(random.sample(games, len(games)))
        size = LENGTH + TITLE[0], TITLE[1]
        self.left, self.right = (pg.Surface(size, depth=32) for _ in range(2))
        for column in range(COLUMNS):
            self.replace(column)
        return super().start()

    @override
    def update(self) -> NextScene:
        """Slide the walls, braking until opened, and replace the titles passed."""
        mode = self.screen.get_size(), cga.palette
        if mode != self.mode:
            self.mode = mode
            self.set_mode()
        half = WIDTH // 2
        column = int(self.position) // TITLE[0]
        speed = self.speed()
        self.position = (self.position + speed) % LENGTH
        self.front -= speed
        self.opened = STRETCH * half / max(1, self.front)
        if int(self.position) // TITLE[0] != column:
            self.replace(column)
        for x in range(half):
            self.monitor.blit(self.expose(self.left, x), (half - 1 - x, 0))
            self.monitor.blit(self.expose(self.right, x), (half + x, 0))
        self.refresh()
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Pause with P, once until it's released, or hand back."""
        if event.type == pg.KEYDOWN and event.key == pg.K_p and pg.K_p not in self.held:
            self.held.add(pg.K_p)
            self.paused = not self.paused
        return super().handle(event)

    def speed(self) -> float:
        """Accelerate with A and Z, and return the speed, or 0 when paused."""
        if self.paused:
            return 0
        keys = pg.key.get_pressed()
        accelerate(sum(keys[key] * sign for key, sign in WARP_KEYS.items()), 1 / FPS)
        return options.warp * (SPEED + BRAKE * max(0, self.front - STRETCH))

    def set_mode(self) -> None:
        """Fit the monitor to the screen, with 80 columns of 4:3 pixels."""
        width, height = self.screen.get_size()
        self.height = max(1, round(WIDTH * height / width * PIXEL_RATIO))
        self.monitor = pg.Surface((WIDTH, self.height), depth=12)
        self.variants = random.choices(range(VARIANTS), k=WIDTH * self.height)  # noqa: S311
        xs = [width * x // WIDTH for x in range(WIDTH + 1)]
        ys = [height * y // self.height for y in range(self.height + 1)]
        self.pixels = [
            pg.Rect(xs[x], ys[y], xs[x + 1] - xs[x], ys[y + 1] - ys[y])
            for y in range(self.height)
            for x in range(WIDTH)
        ]
        half = WIDTH // 2
        self.distances = [max(x - half + 1, half - x) for x in range(WIDTH)]
        self.distances *= self.height
        self.shown: tuple[Game | None, ...] = (None,) * len(self.pixels)
        self.picture = self.screen.copy()
        self.thumbnail = cache(thumbnail)

    def refresh(self) -> None:
        """Draw the pixels that changed as title screens, from the center out."""
        colors = memoryview(self.monitor.get_buffer().raw).cast("H")
        games = [
            self.palette[color & SHADES][variant] if distance <= self.opened else None
            for color, variant, distance in zip(
                colors, self.variants, self.distances, strict=True
            )
        ]
        changed = [
            (self.thumbnail(game, pixel.size), pixel)
            for game, shown, pixel in zip(games, self.shown, self.pixels, strict=True)
            if game and game is not shown
        ]
        self.picture.fblits((image, pixel) for image, pixel in changed if image)
        self.screen.blit(self.picture, (0, 0))
        self.shown = tuple(games)

    def replace(self, column: int) -> None:
        """Replace a title on both walls, flipped on the right one."""
        for wall in (self.left, self.right):
            image = title(next(self.games)).convert(32)
            image = pg.transform.smoothscale(image, TITLE)
            if wall is self.right:
                image = pg.transform.flip(image, flip_x=True, flip_y=False)
            wall.blit(image, (column * TITLE[0], 0))
            if column == 0:
                wall.blit(image, (LENGTH, 0))

    def expose(self, wall: pg.Surface, x: int) -> pg.Surface:
        """Return the slit at x pixels from the center, smeared by the moving wall."""
        near = STRETCH * WIDTH / 2 / (x + 1)
        far = STRETCH * WIDTH / 2 / max(x, 0.5)
        smear = min(SMEAR, max(1, round(far - near)))
        left = (int(self.position) + round(near)) % LENGTH
        visible = TITLE[1] / ZOOM * WIDTH / (2 * x + 1)
        rows = min(TITLE[1], 2 * round(visible / 2))
        slit = wall.subsurface((left, (TITLE[1] - rows) // 2, smear, rows))
        size = max(1, round(self.height * min(1, TITLE[1] / visible)))
        image = pg.transform.smoothscale(slit, (1, size))
        column = pg.Surface((1, self.height), depth=32)
        for y in range((self.height - size) // 2 % size - size, self.height, size):
            column.blit(image, (0, y))
        return column


def palette(library: Library) -> dict[int, list[Game]]:
    """Return the closest matching games of every color of the monitor."""
    colors = {}
    for r, g, b in product(range(0, 16, 2), repeat=3):
        rgb = r * 255 // 14, g * 255 // 14, b * 255 // 14
        games = [library.games[i] for i in library.near(rgb)]
        games.sort(key=lambda game, rgb=rgb: dist(game.color or BLACK, rgb))
        colors[r << 8 | g << 4 | b] = (games * VARIANTS)[:VARIANTS]
    return colors
