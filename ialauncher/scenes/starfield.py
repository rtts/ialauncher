"""Starfield Simulation."""

import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

import pygame as pg

from ialauncher import options
from ialauncher.cd import Jukebox
from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.utils import sharp_scale

from . import BLACK, Scene, hero

if TYPE_CHECKING:
    from .browse import Browse

FPS = 60
SPEED = 3
ZOOM = 3
SHAPE = 3

# How long stars live on average before they leave the screen, in seconds
# at warp 1. A star at depth z is on screen with probability
# p(z) = (1 - (1 - z)^(SHAPE + 1))², so they complete ∫p(z) from 0 to 1
# = 1 - 2/(SHAPE + 2) + 1/(2·SHAPE + 3) of the flight, which is 8/15
# for a triangular distribution (SHAPE = 1).
LIFESPAN = (1 - 2 / (SHAPE + 2) + 1 / (2 * SHAPE + 3)) * 100 / SPEED


@dataclass(slots=True)
class Star:
    """A star with a fixed x and y and a moving z from 1 to 0."""

    x: float
    y: float
    z: float
    game: Game
    size: int
    image: pg.Surface


class Starfield(Scene):
    """Starfield Simulation."""

    def __init__(self, referrer: "Browse") -> None:
        """Initialize."""
        super().__init__()
        self.referrer = referrer
        self.stars: list[Star] = []
        self.dots: dict[Game, pg.Surface] = {}
        self.games = gamelist.games
        self.step = options.warp * SPEED / (100 * FPS)
        # Filling at this rate prevents "waves" of stars.
        self.rate = options.density * options.warp / (LIFESPAN * FPS)
        self.due = 0.0
        # Chance per frame of adding a star in the exact center.
        self.chance = 1 / (options.mtbc * FPS) if options.mtbc else 0
        self.jukebox = Jukebox()

    @override
    def start(self) -> NextScene:
        """Fill the field with few stars nearby and more further away.

        Stars at depth z are kept with probability z, so the field gets
        denser as we fly in. Counting the stars that are on screen, also
        the ones not kept, prevents "waves" of stars.
        """
        width, height = self.screen.get_size()
        full = 0
        while full < options.density:
            star = self.star()
            star.z = 1 - random.random()  # noqa: S311
            scale = 1 / star.z
            size = size_at(star.z)
            left = width // 2 - size // 2 + star.x * scale
            top = height // 2 - size // 2 + star.y * scale
            if -size < left < width and -size < top < height:
                full += 1
                # Most visible stars are far away, so keeping them with
                # probability z keeps ∫z·p(z) / ∫p(z) of them, which is
                # (11/30) / (8/15) = 11/16 ≈ 69% for a triangular distribution.
                if random.random() < star.z:  # noqa: S311
                    self.stars.append(star)
        self.stars.sort(key=lambda star: star.z, reverse=True)
        self.jukebox.start()
        return None

    @override
    def stop(self) -> None:
        """Stop the music."""
        self.jukebox.stop()

    @override
    def update(self) -> NextScene:
        """Fly through space."""
        self.screen.fill(BLACK)
        width, height = self.screen.get_size()
        center_x, center_y = self.screen.get_rect().center
        collision_z = depth_at(height)

        # Each star is a point in space, at a fixed x and y that put it
        # anywhere on the screen at depth z = 1, mostly near the center,
        # and moves toward the viewer at z = 0 by the same distance every
        # frame. Dividing x and y by z projects it onto the screen.
        stars = []
        blits = []
        for star in self.stars:
            star.z -= self.step
            if star.x == star.y == 0 and star.z <= collision_z:
                # Collision!
                gamelist.current_game = gamelist.games.index(star.game)
                return hero.Hero(screensaver=True)
            if star.z < self.step / 2:
                continue
            scale = 1 / star.z
            size = size_at(star.z)
            left = center_x - size // 2 + star.x * scale
            top = center_y - size // 2 + star.y * scale
            if not (-size < left < width and -size < top < height):
                continue
            stars.append(star)
            if size != star.size:
                star.size = size
                star.image = self.image(star.game, size)
            blits.append((star.image, (left, top)))
        self.screen.fblits(blits)

        # Replace the stars that left, and add more until the field is full.
        left = len(self.stars) - len(stars)
        self.due += self.rate
        due = int(self.due)
        self.due -= due
        new = min(max(left, due), options.density - len(stars))
        self.stars = [self.star() for _ in range(new)] + stars

        if random.random() < self.chance:  # noqa: S311
            self.stars.insert(0, self.star(center=True))
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Exit on Escape, add center star on Space, change tracks with arrows."""
        if event.type != pg.KEYDOWN:
            return None
        if event.key == pg.K_SPACE:
            self.stars.insert(0, self.star(center=True))
            return None
        if event.key == pg.K_RIGHT:
            self.jukebox.next()
            return None
        if event.key == pg.K_LEFT:
            self.jukebox.previous()
            return None
        return self.referrer if event.key == pg.K_ESCAPE else None

    def star(self, *, center: bool = False) -> Star:
        """Return a new star at depth z = 1, optionally in the exact center."""
        width, height = self.screen.get_size()
        if center:
            gamelist.random_game(balanced=False)
        game = gamelist.get_current_game() if center else None
        if not (game and game.autoplay):
            game = random.choice(self.games)  # noqa: S311
        x = 0.0 if center else spread(width / 2)
        y = 0.0 if center else spread(height / 2)
        if not center and abs(x) < ZOOM / 2 and abs(y) < ZOOM / 2:
            x = spread(width / 2)
            y = spread(height / 2)
        return Star(x, y, 1, game, size=1, image=self.image(game, 1))

    def image(self, game: Game, size: int) -> pg.Surface:
        """Return the game's title screen as a star of the given size."""
        if size == 1 and game.color is not None:
            if (dot := self.dots.get(game)) is None:
                dot = self.dots[game] = pg.Surface((1, 1))
                dot.fill(game.color)
            return dot
        thumbnail = game.get_titlescreen((size, size)) or pg.Surface((1, 1))
        return sharp_scale(thumbnail, (size, size))

    @override
    def get_events(self) -> list[pg.event.Event]:
        """Run at FPS frames per second."""
        self.clock.tick(FPS)
        return pg.event.get()


def spread(half: float) -> float:
    """Return a random offset from -half to half, peaked at 0 by SHAPE."""
    distance = half * (1 - random.random() ** (1 / (SHAPE + 1)))  # noqa: S311
    return random.choice((distance, -distance))  # noqa: S311


def size_at(z: float) -> int:
    """Return the size of a star at depth z, in pixels."""
    return int(1 + ZOOM * (1 / z - 1))


def depth_at(size: int) -> float:
    """Return the depth z at which a star becomes the given size."""
    return ZOOM / (ZOOM + size - 1)
