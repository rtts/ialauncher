"""Starfield Simulation."""

import bisect
import math
import random
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

import pygame as pg

from ialauncher import options
from ialauncher.cd import Jukebox
from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes import BLACK, WARP_KEYS, WHITE, Scene, accelerate, hero
from ialauncher.scenes.crt import CRToff, CRTon
from ialauncher.scenes.droste.wormhole import Flight, Wormhole
from ialauncher.scenes.fade import Fadein
from ialauncher.utils import ASPECT_RATIO, letterbox, sharp_scale

if TYPE_CHECKING:
    from ialauncher.scenes.browse import Browse

FPS = 60
SPEED = 4
ZOOM = 3
HEIGHT = 1024
SHAPE = 4
WAVES = 7
SMALLEST = 0.07
LARGEST = 0.28
CONTRAST = 2.3
RAMP_UP = 3
RAMP_DOWN = 1
SETTLED = 0.001
RATE = 300
SHARE = 0.2
LARGEST_SHARE = 0.5
LONGEST_FRAME = 100
AXIAL_DENSITY = 1e-6
AXIAL_WIDTH = 4
LIFETIME = 0.71  # found by simulation
MUTE_KEYS = {pg.K_m, pg.K_s}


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
        self.blank = pg.Surface((1, 1))
        self.games = gamelist.games
        self.distance = 0.0
        self.plasma = Plasma()
        # Chance per frame of adding a star in the exact center.
        self.chance = 1 / (options.mtbc * FPS) if options.mtbc else 0
        self.jukebox = Jukebox()
        self.then: NextScene = None
        self.escape_held = False
        self.paused = False
        self.toggle_held: int | None = None
        self.turn_x = self.turn_y = 0.0
        self.flights: list[tuple[Star, Flight]] = []
        self.candidates: list[Star] = []

    @override
    def start(self) -> NextScene:
        """Fill the field with stars, unless draw() did, and start the music."""
        self.escape_held = pg.key.get_pressed()[pg.K_ESCAPE]
        if not self.stars:
            self.populate()
        self.jukebox.start()
        return None

    @override
    def draw(self) -> None:
        """Fill the field with stars and draw the first frame, for Dissolve."""
        self.populate()
        self.update()

    def populate(self) -> None:
        """Fill the field with stars at random depths, some of them offscreen."""
        for _ in range(round(options.density / LIFETIME * (1 - 0.33))):
            self.stars.append(self.star(random.uniform(0.33, 1)))  # noqa: S311
        if self.step:
            expected = AXIAL_DENSITY * options.density * 0.95 / self.step
            for _ in range(int(expected + random.random())):  # noqa: S311
                self.stars.append(self.star(random.uniform(0.33, 1), axial=True))  # noqa: S311
        self.stars.sort(key=lambda star: star.z, reverse=True)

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
        step = 0 if self.paused else self.step
        zoom = self.zoom
        half = step / 2
        collision_z = depth_at(height, zoom) + half
        self.steer()
        hit = None
        stars = []
        blits = []
        for star in self.stars:
            star.z = z = star.z - step
            if z < collision_z and covers_center(star.x, star.y, max(z, half), zoom):
                hit = star
                continue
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
            if star.image is self.blank:
                continue
            blits.append(
                self.close(star, left, top)
                if size > height
                else (star.image, (left, top))
            )
        if hit:
            blits.append(self.collide(hit))
        self.screen.fblits(blits)

        self.distance += step
        self.stars = stars
        if not self.paused:
            self.replenish()
            self.plan()
        return None

    @property
    def growth(self) -> float:
        """Return how many times per frame a colliding star doubles in size."""
        height = self.screen.get_height()
        z = depth_at(height, self.zoom)
        return self.zoom * self.step / (z * z * height * math.log(2))

    def plan(self) -> None:
        """Plan flights into colliding stars, which then show the outermost game."""
        if gamelist.loader and gamelist.loader.is_alive():
            return
        size = letterbox(self.screen.get_rect()).size
        self.flights += [
            (star, Flight(star.game, size))
            for star in self.candidates
            if star.game.thumbnails and star.game.color
        ]
        self.candidates = []
        self.flights = [
            (star, flight)
            for star, flight in self.flights
            if any(other is star for other in self.stars)
        ]
        self.flights.sort(key=lambda pair: pair[0].z)
        share = min(LARGEST_SHARE, SHARE * options.warp)
        frame = min(LONGEST_FRAME, self.clock.get_time())
        deadline = time.perf_counter() + share * frame / 1000
        for star, flight in self.flights:
            flight.prepare(deadline)
            if flight.ready and star.game is not flight.outer:
                star.game = flight.outer
                star.size = 0

    def replenish(self) -> None:
        """Add stars at a steady rate, and now and then an axial or center star."""
        expected = options.density / LIFETIME * self.step
        count = int(expected + random.random())  # noqa: S311
        self.stars = [self.star() for _ in range(count)] + self.stars
        if random.random() < AXIAL_DENSITY * options.density:  # noqa: S311
            self.stars.insert(0, self.star(axial=True))
        if random.random() < self.chance:  # noqa: S311
            self.add_center_star()

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Handle keys."""
        if event.type == pg.KEYUP and event.key == pg.K_ESCAPE:
            self.escape_held = False
        if event.type == pg.KEYUP and event.key == self.toggle_held:
            self.toggle_held = None
        if event.type != pg.KEYDOWN:
            return None
        if event.key == pg.K_SPACE:
            self.add_center_star(0.75)
            return None
        if event.key == pg.K_ESCAPE and not self.escape_held:
            return self.referrer
        if not event.mod & pg.KMOD_SHIFT and event.key != self.toggle_held:
            self.toggle(event.key)
        return None

    def toggle(self, key: int) -> None:
        """Toggle mute or pause, once until the key is released."""
        if key in MUTE_KEYS:
            options.muted = not options.muted
            self.jukebox.update_volume()
        elif key == pg.K_p:
            self.paused = not self.paused
        else:
            return
        self.toggle_held = key

    def steer(self) -> None:
        """Accelerate with A and Z, and turn with the arrow keys, unless paused."""
        if self.paused:
            return
        keys = pg.key.get_pressed()
        accelerate(sum(keys[key] * sign for key, sign in WARP_KEYS.items()), 1 / FPS)
        self.turn_x = ramp(self.turn_x, keys[pg.K_LEFT] - keys[pg.K_RIGHT])
        self.turn_y = ramp(self.turn_y, keys[pg.K_DOWN] - keys[pg.K_UP])
        width = self.screen.get_width()
        dx = width / RATE * self.turn_x
        dy = width / RATE * self.turn_y
        if dx or dy:
            for star in self.stars:
                star.x += dx * star.z
                star.y += dy * star.z

    @property
    def step(self) -> float:
        """Return the distance the stars move per frame at the current warp."""
        return options.warp * SPEED / (100 * FPS)

    @property
    def zoom(self) -> float:
        """Return ZOOM scaled from HEIGHT to the height of the screen."""
        return ZOOM * self.screen.get_height() / HEIGHT

    def collide(self, hit: Star) -> tuple[pg.Surface, tuple[float, float]]:
        """Return the star that hit at the size of the collision, and continue after."""
        flight = next((f for s, f in self.flights if s is hit and f.ready), None)
        gamelist.select_game(flight.game if flight else hit.game)
        then = hero.Hero(screensaver=True)
        if flight:
            arrival = self.autoplay(flight.game) if then.after_screensaver else then
            self.then = Wormhole(flight, self.growth, arrival)
        else:
            self.then = then if hit.x == hit.y == 0 else Fadein(then, color=WHITE)
        center_x, center_y = self.screen.get_rect().center
        height = self.screen.get_height()
        width = round(height * ASPECT_RATIO)
        scale = 1 / depth_at(height, self.zoom)
        left = center_x - width // 2 + hit.x * scale
        top = center_y - height // 2 + hit.y * scale
        return self.image(hit.game, width, height), (left, top)

    @staticmethod
    def autoplay(game: Game) -> Scene:
        """Switch off the CRT, autoplay the game, and show the next screensaver."""
        referrer = hero.Hero()
        then = Starfield(referrer)
        aborted = CRTon(referrer)
        return CRToff(referrer.download_and_autoplay(game, then, aborted=aborted))

    def add_center_star(self, depth: float = 1) -> None:
        """Add a star in the exact center, at most at the depth."""
        collision_z = depth_at(self.screen.get_height(), self.zoom)
        frames = int((depth - collision_z) // self.step) if self.step else 0
        z = collision_z + frames * self.step if self.step else depth
        star = self.star(z, center=True)
        bisect.insort(self.stars, star, key=lambda star: -star.z)

    def star(self, z: float = 1, *, center: bool = False, axial: bool = False) -> Star:
        """Return a new star at depth z, optionally in or near the exact center."""
        width, height = self.screen.get_size()
        half_x = self.zoom * ASPECT_RATIO / 2
        half_y = self.zoom / 2
        reach = AXIAL_WIDTH * height / HEIGHT
        game = gamelist.random_game(balanced=False) if center else None
        if game is None:
            game = random.choice(self.games)  # noqa: S311
        x = y = 0.0
        while not center:
            if axial:
                x = random.uniform(-half_x - reach, half_x + reach)  # noqa: S311
                y = random.uniform(-half_y - reach, half_y + reach)  # noqa: S311
            else:
                x = spread(width / 2)
                y = spread(height / 2)
            if abs(x) < half_x and abs(y) < half_y:
                continue
            if axial:
                break
            glow = self.plasma(x / height, y / height, self.distance + z)
            if random.random() < 1 / (1 + math.exp(CONTRAST * (2 - glow))):  # noqa: S311
                break
        star = Star(x, y, z, game, size=1, width=1, image=self.image(game, 1, 1))
        collision_z = depth_at(height, self.zoom)
        if (center or axial) and covers_center(x, y, collision_z, self.zoom):
            self.candidates.append(star)
        return star

    def image(self, game: Game, width: int, height: int) -> pg.Surface:
        """Return the game's title screen as a star of the given width and height.

        Stars larger than the screen are left unscaled, for close() to scale.
        """
        if width == height == 1 and game.color is not None:
            if (dot := self.dots.get(game)) is None:
                dot = self.dots[game] = pg.Surface((1, 1))
                dot.fill(game.color)
            return dot
        thumbnail = game.get_titlescreen((width, height))
        if thumbnail is None:
            return self.blank
        if height > self.screen.get_height():
            return thumbnail
        return sharp_scale(thumbnail, (width, height))

    def close(
        self, star: Star, left: float, top: float
    ) -> tuple[pg.Surface, tuple[float, float]]:
        """Return a star larger than the screen, scaling up only the part in view."""
        width, height, image = star.width, star.size, star.image
        image_width, image_height = image.get_size()
        screen_width, screen_height = self.screen.get_size()
        pixel_width, pixel_height = width / image_width, height / image_height
        x0 = max(0, math.floor(-left / pixel_width))
        x1 = min(image_width, math.ceil((screen_width - left) / pixel_width))
        y0 = max(0, math.floor(-top / pixel_height))
        y1 = min(image_height, math.ceil((screen_height - top) / pixel_height))
        part = image.subsurface((x0, y0, x1 - x0, y1 - y0))
        size = round((x1 - x0) * pixel_width), round((y1 - y0) * pixel_height)
        position = left + x0 * pixel_width, top + y0 * pixel_height
        return sharp_scale(part, size), position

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
            wavelength = SMALLEST * (LARGEST / SMALLEST) ** random.random()  # noqa: S311
            k = 2 * math.pi / (wavelength * math.hypot(*direction))
            phase = random.uniform(0, 2 * math.pi)  # noqa: S311
            self.waves.append((*(k * d for d in direction), phase))

    def __call__(self, x: float, y: float, z: float) -> float:
        """Return the mix at x, y, z in screen heights, mostly from -2 to 2."""
        waves = (math.sin(a * x + b * y + c * z + p) for a, b, c, p in self.waves)
        return math.sqrt(2 / WAVES) * sum(waves)


def spread(half: float) -> float:
    """Return a random offset from -half to half, peaked at 0 by SHAPE."""
    distance = half * (1 - random.random() ** (1 / SHAPE))  # noqa: S311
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
