"""Title screens made of title screens - interactive edition."""

import math
import time
from collections.abc import Iterator
from itertools import islice
from typing import override

import pygame as pg

from ialauncher import options
from ialauncher.cga import cga
from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes import (
    BLACK,
    GRID_LARGER,
    GRID_SMALLER,
    WARP_KEYS,
    Scene,
    accelerate,
)
from ialauncher.scenes.droste.library import PIXELS, get_library, title
from ialauncher.scenes.droste.tiles import BUDGET, Tiled, draw_part, run
from ialauncher.utils import letterbox, sharp_scale

ROWS = 4
PAN_SPEED = 0.25
NUDGE = 0.0172
NUDGES = 4
LOOKAHEAD = 2
CHILDREN = 9
ANCESTORS = 4
MOVES = (
    dict.fromkeys(GRID_SMALLER, (0, 0, 1))
    | dict.fromkeys(GRID_LARGER, (0, 0, -1))
    | {
        pg.K_LEFT: (-1, 0, 0),
        pg.K_RIGHT: (1, 0, 0),
        pg.K_UP: (0, -1, 0),
        pg.K_DOWN: (0, 1, 0),
    }
)

type Point = tuple[float, float]
type Slot = tuple[int, int]


class Droste(Scene):
    """Title screens made of title screens with infinite zoom and pan."""

    def __init__(self, game: Game, then: Scene) -> None:
        """Initialize."""
        super().__init__()
        self.then = then
        self.base = Layer(game)
        width, height = self.base.size
        self.anchor = focus(width // 2, width), focus(height // 2, height)
        self.pin = self.anchor[0] / width, self.anchor[1] / height
        self.zoom = 1.0
        self.held: set[int] = set()
        self.kept: set[Layer] = set()
        self.pending = True
        self.entrance = self.enter()
        self.ticks = 0

    @override
    def start(self) -> NextScene:
        """Keep zooming in if plus is still held."""
        pressed = pg.key.get_pressed()
        self.held = {key for key in GRID_SMALLER if pressed[key]}
        self.ticks = pg.time.get_ticks()
        return None

    @property
    def velocity(self) -> tuple[int, int, int]:
        """Return the direction of the held keys: across, down, and in."""
        moves = [MOVES[key] for key in self.held if key in MOVES]
        x, y, z = (sign(sum(move[axis] for move in moves)) for axis in range(3))
        return x, y, z

    @property
    def throttle(self) -> int:
        """Return the direction of the held warp keys."""
        return sum(WARP_KEYS.get(key, 0) for key in self.held)

    @property
    def region(self) -> tuple[float, float]:
        """Return the size of the base on screen, in screens across and down."""
        return self.zoom, self.zoom**self.base.stretch

    @property
    def level(self) -> float:
        """Return how many times the base layer was doubled in size."""
        return math.log2(self.zoom)

    @override
    def update(self) -> NextScene:
        """Move as far as time allows, prepare what's needed, and draw it."""
        now = pg.time.get_ticks()
        if not run(self.entrance, 0):
            self.ticks = now
            return None
        rect = letterbox(self.screen.get_rect())
        self.move((now - self.ticks) / 1000)
        self.ticks = now
        self.prepare(rect)
        self.draw()
        return None

    def enter(self) -> Iterator[None]:
        """Nudge a picture of the previous frame while preparing the first layer.

        Each frame does a fixed amount of work, so that slower work
        results in a slower nudge.
        """
        rect = letterbox(self.screen.get_rect())
        picture = self.screen.subsurface(rect).copy()
        width, height = self.base.size
        for _ in work(self.base.matching, width * height // PIXELS):
            self.nudge(picture)
            yield
        self.base.prepare(rect, 0, mosaic=True)
        for _ in work(self.base.rendering, height // ROWS):
            self.nudge(picture)
            yield

    def nudge(self, picture: pg.Surface) -> None:
        """Zoom in a tiny bit, and draw the picture instead of the layers."""
        self.zoom *= 2**NUDGE
        rect = letterbox(self.screen.get_rect())
        (width, height), origin = self.place(rect)
        self.screen.fill(BLACK)
        self.screen.set_clip(rect)
        self.screen.blit(sharp_scale(picture, (round(width), round(height))), origin)
        self.screen.set_clip(None)

    def move(self, seconds: float) -> None:
        """Change the warp, then pan and zoom in the direction of the held keys."""
        accelerate(self.throttle, seconds)
        x, y, z = self.velocity
        width, height = self.base.size
        screens = seconds * PAN_SPEED * options.warp
        region_x, region_y = self.region
        self.anchor = (
            self.anchor[0] + x * screens * width / region_x,
            self.anchor[1] + y * screens * height / region_y,
        )
        self.zoom *= 2 ** (z * seconds * options.warp)
        self.settle()

    def settle(self) -> None:
        """Make the base the layer under the pin whose pixels fit the screen."""
        while True:
            self.base, self.anchor = locate(self.base, self.anchor)
            width = self.base.size[0]
            if self.zoom >= width:
                self.base, self.anchor = self.base.descend(self.anchor)
                self.zoom /= width
                self.base.forget_ancestors(ANCESTORS)
            elif self.zoom < 1:
                self.base, self.anchor = self.base.ascend(self.anchor)
                self.zoom *= self.base.size[0]
            else:
                return

    def place(self, rect: pg.Rect) -> tuple[Point, Point]:
        """Return the size of the base's image on screen, and where it is."""
        width, height = self.base.size
        size = self.region[0] * rect.width, self.region[1] * rect.height
        origin = (
            rect.x + self.pin[0] * rect.width - self.anchor[0] * size[0] / width,
            rect.y + self.pin[1] * rect.height - self.anchor[1] * size[1] / height,
        )
        return size, origin

    def visible(
        self, rect: pg.Rect, area: pg.Rect | None = None
    ) -> list[tuple["Layer", Point, Point]]:
        """Return the layers on screen, or in the area, with size and place."""
        (width, height), base = self.base.size, self.base
        size, (x, y) = self.place(rect)
        area = area or rect
        layers = []
        for row in (-1, 0, 1):
            for column in (-1, 0, 1):
                left, top = x + column * size[0], y + row * size[1]
                if not (
                    left < area.right
                    and left + size[0] > area.left
                    and top < area.bottom
                    and top + size[1] > area.top
                ):
                    continue
                center = (column + 0.5) * width, (row + 0.5) * height
                layer = locate(base, center)[0] if row or column else base
                layers.append((layer, size, (left, top)))
        return layers

    def prepare(self, rect: pg.Rect) -> None:
        """Spend this frame's budget on what's visible, and on what's next."""
        deadline = time.perf_counter() + BUDGET
        level, (x, y, z), base = self.level, self.velocity, self.base
        lookahead = LOOKAHEAD * max(1, options.warp)
        visible = [layer for layer, _, _ in self.visible(rect)]
        done = [layer.prepare(rect, deadline, mosaic=level < 1) for layer in visible]
        self.pending = not all(done)
        ahead = rect.union(rect.move(x * rect.width, y * rect.height))
        nearby = [layer for layer, _, _ in self.visible(rect, ahead)]
        for layer in nearby:
            layer.prepare(rect, deadline, mosaic=level < 1)
        parent = base.ascend(self.anchor)[0]
        kept = {*visible, *nearby, parent}
        if z > 0 and level > math.log2(base.size[0]) - lookahead:
            child = base.descend(self.anchor)[0]
            child.prepare(rect, deadline, mosaic=True)
            kept.add(child)
        if level < lookahead:
            parent.prepare(rect, deadline, mosaic=False)
        for layer in self.kept - kept:
            layer.forget()
        self.kept = kept

    @override
    def draw(self) -> None:
        """Draw the base and its neighbors."""
        self.screen.fill(BLACK)
        rect = letterbox(self.screen.get_rect())
        for layer, size, origin in self.visible(rect):
            layer.draw(self.screen, rect, size, origin, self.level)

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Move while plus, minus, arrows, A or Z are held, and go back on Escape."""
        if event.type == pg.KEYUP:
            self.held.discard(event.key)
        if event.type != pg.KEYDOWN:
            return None
        if event.key == pg.K_ESCAPE:
            return self.then
        if event.key in MOVES or event.key in WARP_KEYS:
            self.held.add(event.key)
        return None

    @override
    def get_events(self) -> list[pg.event.Event]:
        """Run at 60fps while moving or preparing, and sleep otherwise."""
        if any(self.velocity) or self.throttle or self.pending:
            return super().get_events()
        events = [pg.event.wait()]
        self.ticks = pg.time.get_ticks()
        return events


class Layer(Tiled):
    """A title screen whose pixels are the best matching title screens."""

    def __init__(self, game: Game, center: Game | None = None) -> None:
        """Get ready to match each pixel with a game, the center one if given."""
        self.game = game
        self.title = title(game)
        self.size = width, height = self.title.get_size()
        self.stretch = math.log(height) / math.log(width) if width > 1 else 1
        self.library = get_library(
            tuple(g for g in gamelist.all_games if g.color and g.thumbnails)
        )
        self.middle = width // 2, height // 2
        self.tiles: list[Game] = []
        self.matching = self.match_tiles(center)
        self.mosaic: pg.Surface | None = None
        self.rendering: Iterator[None] = iter(())
        self.rendering_key: tuple[object, ...] | None = None
        self.parent: Layer | None = None
        self.slot = self.middle
        self.children: dict[Slot, Layer] = {}

    def descend(self, point: Point) -> tuple["Layer", Point]:
        """Return the child under the point, and where the point is in it."""
        x, y = point
        slot = math.floor(x), math.floor(y)
        child = self.children.pop(slot, None)
        if child is None:
            run(self.matching, math.inf)
            child = Layer(self.tiles[slot[1] * self.size[0] + slot[0]])
        child.parent, child.slot = self, slot
        self.children[slot] = child
        while len(self.children) > CHILDREN:
            del self.children[next(iter(self.children))]
        return child, ((x - slot[0]) * child.size[0], (y - slot[1]) * child.size[1])

    def ascend(self, point: Point) -> tuple["Layer", Point]:
        """Return the parent, adopted by color if need be, and the point in it."""
        if self.parent is None:
            self.parent = Layer(self.library.parent(self.game), self.game)
            self.slot = self.parent.middle
            self.parent.children[self.slot] = self
        (x, y), (width, height) = point, self.size
        return self.parent, (self.slot[0] + x / width, self.slot[1] + y / height)

    def forget_ancestors(self, generations: int) -> None:
        """Forget the ancestors beyond the given number of generations."""
        layer = self
        for _ in range(generations):
            if (layer := layer.parent) is None:
                return
        layer.parent = None

    def forget(self) -> None:
        """Forget the mosaic, which is only needed while visible."""
        self.mosaic = None
        self.rendering = iter(())
        self.rendering_key = None

    def prepare(self, rect: pg.Rect, deadline: float, *, mosaic: bool) -> bool:
        """Match the tiles and render the mosaic if needed; return if done."""
        if not run(self.matching, deadline):
            return False
        if not mosaic:
            return True
        key = rect.size, cga.palette
        if self.rendering_key != key:
            self.mosaic = None
            self.rendering = self.render_mosaic(rect)
            self.rendering_key = key
        return run(self.rendering, deadline)

    def match_tiles(self, center: Game | None) -> Iterator[None]:
        """Match the pixels with games, with the center one if given."""
        yield from self.library.match_tiles(self.game)
        self.tiles = self.library.matches(self.game)
        if center:
            self.tiles[self.middle[1] * self.size[0] + self.middle[0]] = center

    def render_mosaic(self, rect: pg.Rect) -> Iterator[None]:
        """Render the whole mosaic at the first level, a band of rows at a time."""
        width, height = self.size
        mosaic = pg.Surface(
            (round(rect.width), round(2**self.stretch * rect.height / 2))
        )
        scale = mosaic.get_width() / width, mosaic.get_height() / height
        scaled: dict[tuple[Game, tuple[int, int]], pg.Surface | None] = {}
        for row in range(0, height, ROWS):
            top = round(row * scale[1])
            bottom = round(min(height, row + ROWS) * scale[1])
            band = pg.Rect(0, top, mosaic.get_width(), bottom - top)
            self.draw_tiles(mosaic, band, (0, 0), scale, scaled)
            yield
        self.mosaic = mosaic

    def draw(
        self,
        screen: pg.Surface,
        rect: pg.Rect,
        size: Point,
        origin: Point,
        level: float,
    ) -> None:
        """Draw the title screen fading into its pixels, at the size and place."""
        left, top = round(origin[0]), round(origin[1])
        box = pg.Rect(
            left,
            top,
            round(origin[0] + size[0]) - left,
            round(origin[1] + size[1]) - top,
        )
        visible = box.clip(rect)
        if not visible:
            return
        screen.set_clip(visible)
        if level >= 1 and self.tiles:
            scale = size[0] / self.size[0], size[1] / self.size[1]
            self.draw_tiles(screen, visible, origin, scale)
        else:
            draw_part(screen, self.title, box, visible)
            if 0 < level < 1 and self.mosaic:
                self.fade(screen, box, visible, level)
        screen.set_clip(None)

    def fade(
        self, screen: pg.Surface, box: pg.Rect, visible: pg.Rect, level: float
    ) -> None:
        """Draw the visible part of the mosaic over the title screen, by the level."""
        if self.mosaic is None:
            return
        mosaic = self.mosaic
        ratio = mosaic.get_width() / box.width, mosaic.get_height() / box.height
        area = pg.Rect(
            round((visible.x - box.x) * ratio[0]),
            round((visible.y - box.y) * ratio[1]),
            round(visible.width * ratio[0]),
            round(visible.height * ratio[1]),
        ).clip(mosaic.get_rect())
        if not area:
            return
        image = pg.transform.smoothscale(mosaic.subsurface(area), visible.size)
        image.set_alpha(round(255 * level))
        screen.blit(image, visible)


def work(job: Iterator[None], steps: int) -> Iterator[None]:
    """Run the job of about this many steps in at most NUDGES equal parts."""
    part = steps // NUDGES + 1
    while sum(1 for _ in islice(job, part)) == part:
        yield
    yield


def locate(layer: Layer, point: Point) -> tuple[Layer, Point]:
    """Return the layer at the same depth that has the point, and the point there."""
    (x, y), (width, height) = point, layer.size
    if 0 <= x < width and 0 <= y < height:
        return layer, point
    above, point = locate(*layer.ascend(point))
    return above.descend(point)


def focus(center: int, length: int) -> float:
    """Return the point that stays put while zooming in from all pixels to center."""
    return center * length / (length - 1) if length > 1 else 0


def sign(number: int) -> int:
    """Return -1, 0 or 1, for a negative, zero or positive number."""
    return (number > 0) - (number < 0)
