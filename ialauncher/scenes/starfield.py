"""Starfield Simulation."""

import bisect
import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

import pygame as pg

from ialauncher import options
from ialauncher.cd import Jukebox
from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.utils import ASPECT_RATIO, sharp_scale

from . import BLACK, WHITE, Scene, hero
from .fade import Fadein

if TYPE_CHECKING:
    from .browse import Browse

FPS = 60
SPEED = 4
ZOOM = 3
HEIGHT = 1024
SHAPE = 3
WAVES = 16
SMALLEST = 0.05
LARGEST = 0.5
CONTRAST = 2
RAMP_UP = 3
RAMP_DOWN = 1
SETTLED = 0.001
RATE = 300
THROTTLE = 2
CRAWL = 0.1


@dataclass(slots=True)
class Star:
    """A star with a fixed x and y and a moving z from 1 to 0."""

    x: float
    y: float
    z: float
    game: Game
    size: int
    width: int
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
        self.distance = 0.0
        self.plasma = Plasma()
        # Chance per frame of adding a star in the exact center.
        self.chance = 1 / (options.mtbc * FPS) if options.mtbc else 0
        self.jukebox = Jukebox()
        self.then: NextScene = None
        self.turn_x = self.turn_y = 0.0

    @override
    def start(self) -> NextScene:
        """Fill the field with stars at random depths."""
        width, height = self.screen.get_size()
        while len(self.stars) < options.density:
            star = self.star(random.uniform(0.33, 1))  # noqa: S311
            scale = 1 / star.z
            size = size_at(star.z, self.zoom)
            star_width = round(size * ASPECT_RATIO)
            left = width // 2 - star_width // 2 + star.x * scale
            top = height // 2 - size // 2 + star.y * scale
            if -star_width < left < width and -size < top < height:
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
        """Fly through space, or continue after the frame of a collision."""
        if self.then:
            self.unchanged = True
            return self.then
        self.screen.fill(BLACK)
        width, height = self.screen.get_size()
        center_x, center_y = self.screen.get_rect().center

        # Each star is a point in space, at a fixed x and y that put it
        # anywhere on the screen at depth z = 1, mostly near the center,
        # and moves toward the viewer at z = 0 by the same distance every
        # frame. Dividing x and y by z projects it onto the screen.
        step = self.step
        zoom = self.zoom
        half = step / 2
        collision_z = depth_at(height, zoom) + half
        self.steer()
        self.accelerate()
        hit = None
        stars = []
        blits = []
        for star in self.stars:
            star.z = z = star.z - step
            if z < collision_z and covers_center(star.x, star.y, max(z, half), zoom):
                hit = star
            if z < half:
                continue
            scale = 1 / z
            size = int(1 + zoom * (scale - 1))
            resized = size != star.size
            star_width = round(size * ASPECT_RATIO) if resized else star.width
            left = center_x - star_width // 2 + star.x * scale
            top = center_y - size // 2 + star.y * scale
            if not (-star_width < left < width and -size < top < height):
                continue
            stars.append(star)
            if resized:
                star.size = size
                star.width = star_width
                star.image = self.image(star.game, star_width, size)
            blits.append((star.image, (left, top)))
        if hit:
            blits = self.collide(hit, stars, blits)
        self.screen.fblits(blits)

        self.distance += step
        self.stars = [self.star() for _ in range(options.density - len(stars))] + stars

        if random.random() < self.chance:  # noqa: S311
            self.add_center_star()
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Exit on Escape, add center star on Space."""
        if event.type != pg.KEYDOWN:
            return None
        if event.key == pg.K_SPACE:
            self.add_center_star()
            return None
        return self.referrer if event.key == pg.K_ESCAPE else None

    def steer(self) -> None:
        """Turn the stars with the arrow keys, easing up and down exponentially."""
        keys = pg.key.get_pressed()
        self.turn_x = ramp(self.turn_x, keys[pg.K_LEFT] - keys[pg.K_RIGHT])
        self.turn_y = ramp(self.turn_y, keys[pg.K_DOWN] - keys[pg.K_UP])
        width = self.screen.get_width()
        dx = width / RATE * self.turn_x
        dy = width / RATE * self.turn_y
        if dx or dy:
            for star in self.stars:
                star.x += dx * star.z
                star.y += dy * star.z

    def accelerate(self) -> None:
        """Multiply the warp plus CRAWL with A and Z."""
        keys = pg.key.get_pressed()
        if throttle := keys[pg.K_a] - keys[pg.K_z]:
            factor = math.exp(THROTTLE * throttle / FPS)
            options.warp = max(0, (options.warp + CRAWL) * factor - CRAWL)

    @property
    def step(self) -> float:
        """Return the distance the stars move per frame at the current warp."""
        return options.warp * SPEED / (100 * FPS)

    @property
    def zoom(self) -> float:
        """Return ZOOM scaled from HEIGHT to the height of the screen."""
        return ZOOM * self.screen.get_height() / HEIGHT

    def collide(
        self,
        hit: Star,
        stars: list[Star],
        blits: list[tuple[pg.Surface, tuple[float, float]]],
    ) -> list[tuple[pg.Surface, tuple[float, float]]]:
        """Draw the star that hit at the size of the collision, and continue after."""
        gamelist.select_game(hit.game)
        then = hero.Hero(screensaver=True)
        self.then = then if hit.x == hit.y == 0 else Fadein(then, color=WHITE)
        center_x, center_y = self.screen.get_rect().center
        height = self.screen.get_height()
        width = round(height * ASPECT_RATIO)
        scale = 1 / depth_at(height, self.zoom)
        left = center_x - width // 2 + hit.x * scale
        top = center_y - height // 2 + hit.y * scale
        blits = [
            blit for blit, star in zip(blits, stars, strict=True) if star is not hit
        ]
        return [*blits, (self.image(hit.game, width, height), (left, top))]

    def add_center_star(self) -> None:
        """Add a star in the exact center."""
        collision_z = depth_at(self.screen.get_height(), self.zoom)
        frames = int((1 - collision_z) // self.step) if self.step else 0
        z = collision_z + frames * self.step if self.step else 1
        star = self.star(z, center=True)
        bisect.insort(self.stars, star, key=lambda star: -star.z)

    def star(self, z: float = 1, *, center: bool = False) -> Star:
        """Return a new star at depth z, optionally in the exact center."""
        width, height = self.screen.get_size()
        zoom = self.zoom
        game = gamelist.random_game(balanced=False) if center else None
        if game is None:
            game = random.choice(self.games)  # noqa: S311
        x = y = 0.0
        while not center:
            x = spread(width / 2)
            y = spread(height / 2)
            outside = abs(x) >= zoom * ASPECT_RATIO / 2 or abs(y) >= zoom / 2
            glow = self.plasma(x / height, y / height, self.distance + z)
            if outside and random.random() < math.exp(CONTRAST * (glow - 2)):  # noqa: S311
                break
        return Star(x, y, z, game, size=1, width=1, image=self.image(game, 1, 1))

    def image(self, game: Game, width: int, height: int) -> pg.Surface:
        """Return the game's title screen as a star of the given width and height."""
        if width == height == 1 and game.color is not None:
            if (dot := self.dots.get(game)) is None:
                dot = self.dots[game] = pg.Surface((1, 1))
                dot.fill(game.color)
            return dot
        thumbnail = game.get_titlescreen((width, height)) or pg.Surface((1, 1))
        return sharp_scale(thumbnail, (width, height))

    @override
    def get_events(self) -> list[pg.event.Event]:
        """Run at FPS frames per second."""
        self.clock.tick(FPS)
        return pg.event.get()


class Plasma:
    """A mix of WAVES sine waves frozen in space in random directions."""

    def __init__(self) -> None:
        """Pick a random direction, wavelength and phase for each wave."""
        self.waves = []
        for _ in range(WAVES):
            direction = [random.gauss(0, 1) for _ in range(3)]
            wavelength = random.uniform(SMALLEST, LARGEST)  # noqa: S311
            k = 2 * math.pi / (wavelength * math.hypot(*direction))
            phase = random.uniform(0, 2 * math.pi)  # noqa: S311
            self.waves.append((*(k * d for d in direction), phase))

    def __call__(self, x: float, y: float, z: float) -> float:
        """Return the mix at x, y, z in screen heights, mostly from -2 to 2."""
        waves = (math.sin(a * x + b * y + c * z + p) for a, b, c, p in self.waves)
        return math.sqrt(2 / WAVES) * sum(waves)


def spread(half: float) -> float:
    """Return a random offset from -half to half, peaked at 0 by SHAPE."""
    distance = half * (1 - random.random() ** (1 / (SHAPE + 1)))  # noqa: S311
    return random.choice((distance, -distance))  # noqa: S311


def ramp(turn: float, target: int) -> float:
    """Return the turn one frame closer to the target, slower up than down."""
    tau = RAMP_UP if target and target * turn >= 0 else RAMP_DOWN
    turn += (target - turn) * (1 - math.exp(-1 / (tau * FPS)))
    return target if abs(target - turn) < SETTLED else turn


def covers_center(x: float, y: float, z: float, zoom: float) -> bool:
    """Return whether a star at x, y and depth z covers the center of the screen."""
    scale = 1 / z
    size = size_at(z, zoom)
    width = round(size * ASPECT_RATIO)
    return (
        width // 2 - width < x * scale <= width // 2
        and size // 2 - size < y * scale <= size // 2
    )


def size_at(z: float, zoom: float) -> int:
    """Return the size of a star at depth z and zoom, in pixels."""
    return int(1 + zoom * (1 / z - 1))


def depth_at(size: int, zoom: float) -> float:
    """Return the depth z at which a star becomes the given size at zoom."""
    return zoom / (zoom + size - 1)
