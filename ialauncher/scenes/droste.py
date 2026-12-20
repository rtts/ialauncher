"""Title screens made of title screens."""

import math
import time
from collections import defaultdict
from collections.abc import Callable, Iterator
from functools import cache, lru_cache
from itertools import product
from typing import override

import pygame as pg

from ialauncher import options
from ialauncher.cga import cga
from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.utils import letterbox, sharp_scale

from . import BLACK, GRID_LARGER, GRID_SMALLER, Scene

type Color = tuple[int, int, int]

PAN_SPEED = 0.5
LOOKAHEAD = 2
BUDGET = 0.004
ROWS = 16
CELL = 32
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
        self.region = 1.0, 1.0
        self.held: set[int] = set()
        self.kept: set[Layer] = set()
        self.pending = False
        self.ticks = 0

    @override
    def start(self) -> NextScene:
        """Prepare the first layer."""
        self.base.prepare(letterbox(self.screen.get_rect()), math.inf, mosaic=True)
        pressed = pg.key.get_pressed()
        self.held = {key for key in GRID_SMALLER if pressed[key]}
        self.ticks = pg.time.get_ticks()
        return None

    @property
    def velocity(self) -> tuple[int, int, int]:
        """Return the direction of the held keys: across, down, and in."""
        moves = [MOVES[key] for key in self.held]
        x, y, z = (sign(sum(move[axis] for move in moves)) for axis in range(3))
        return x, y, z

    @property
    def level(self) -> float:
        """Return how many times the base layer was doubled in size."""
        return math.log2(self.region[0])

    @override
    def update(self) -> NextScene:
        """Move as far as time allows, prepare what's needed, and draw it."""
        now = pg.time.get_ticks()
        rect = letterbox(self.screen.get_rect())
        self.move((now - self.ticks) / 1000)
        self.ticks = now
        self.prepare(rect)
        self.draw()
        return None

    def move(self, seconds: float) -> None:
        """Pan and zoom in the direction of the held keys."""
        x, y, z = self.velocity
        width, height = self.base.size
        screens = seconds * PAN_SPEED
        self.anchor = (
            self.anchor[0] + x * screens * width / self.region[0],
            self.anchor[1] + y * screens * height / self.region[1],
        )
        levels = z * seconds * options.warp
        self.region = (
            self.region[0] * 2**levels,
            self.region[1] * 2 ** (levels * self.base.stretch),
        )
        self.settle()

    def settle(self) -> None:
        """Make the base the layer under the pin whose pixels fit the screen."""
        while True:
            self.base, self.anchor = locate(self.base, self.anchor)
            (width, height), (region_x, region_y) = self.base.size, self.region
            if region_x >= width:
                self.base, self.anchor = self.base.descend(self.anchor)
                self.region = region_x / width, region_y / height
                self.base.forget_ancestors(ANCESTORS)
            elif region_x < 1:
                self.base, self.anchor = self.base.ascend(self.anchor)
                parent_width, parent_height = self.base.size
                self.region = region_x * parent_width, region_y * parent_height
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
        visible = [layer for layer, _, _ in self.visible(rect)]
        done = [layer.prepare(rect, deadline, mosaic=level < 1) for layer in visible]
        self.pending = not all(done)
        ahead = rect.union(rect.move(x * rect.width, y * rect.height))
        nearby = [layer for layer, _, _ in self.visible(rect, ahead)]
        for layer in nearby:
            layer.prepare(rect, deadline, mosaic=level < 1)
        parent = base.ascend(self.anchor)[0]
        kept = {*visible, *nearby, parent}
        if z > 0 and level > math.log2(base.size[0]) - LOOKAHEAD:
            child = base.descend(self.anchor)[0]
            child.prepare(rect, deadline, mosaic=True)
            kept.add(child)
        if level < LOOKAHEAD:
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
        """Move while plus, minus or arrows are held, and go back on Escape."""
        if event.type == pg.KEYUP:
            self.held.discard(event.key)
        if event.type != pg.KEYDOWN:
            return None
        if event.key == pg.K_ESCAPE:
            return self.then
        if event.key in MOVES:
            self.held.add(event.key)
        return None

    @override
    def get_events(self) -> list[pg.event.Event]:
        """Run at 60fps while moving or preparing, and sleep otherwise."""
        if any(self.velocity) or self.pending:
            return super().get_events()
        events = [pg.event.wait()]
        self.ticks = pg.time.get_ticks()
        return events


class Layer:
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
        self.tiles = self.library.tiles[self.game]
        if center:
            self.tiles = self.tiles.copy()
            self.tiles[self.middle[1] * self.size[0] + self.middle[0]] = center

    def render_mosaic(self, rect: pg.Rect) -> Iterator[None]:
        """Render the whole mosaic at the first level, a band of rows at a time."""
        width, height = self.size
        mosaic = pg.Surface(
            (round(2 * rect.width), round(2**self.stretch * rect.height))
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

    def draw_tiles(
        self,
        target: pg.Surface,
        rect: pg.Rect,
        origin: Point,
        scale: Point,
        scaled: dict[tuple[Game, tuple[int, int]], pg.Surface | None] | None = None,
    ) -> None:
        """Draw the title screens of the visible pixels."""
        width, height = self.size
        xs = edges(origin[0], scale[0], rect.left, rect.right, width)
        ys = edges(origin[1], scale[1], rect.top, rect.bottom, height)
        scaled = {} if scaled is None else scaled
        blits = []
        for v, top, bottom in ys:
            row = v * width
            for u, left, right in xs:
                game = self.tiles[row + u]
                key = game, (right - left, bottom - top)
                if key not in scaled:
                    scaled[key] = thumbnail(game, key[1])
                if image := scaled[key]:
                    blits.append((image, (left, top)))
        target.blits(blits, doreturn=False)


def locate(layer: Layer, point: Point) -> tuple[Layer, Point]:
    """Return the layer at the same depth that has the point, and the point there."""
    (x, y), (width, height) = point, layer.size
    if 0 <= x < width and 0 <= y < height:
        return layer, point
    above, point = locate(*layer.ascend(point))
    return above.descend(point)


class Library:
    """The games to match colors with."""

    def __init__(self, games: tuple[Game, ...]) -> None:
        """Sort the games by color, and note the colors of their center pixels."""
        self.games = games
        self.match = matcher(games)
        self.tiles: dict[Game, list[Game]] = {}
        self.centers = {game: center_color(game) for game in games}

    def match_tiles(self, game: Game) -> Iterator[None]:
        """Match each pixel of the game's title screen, a band of rows at a time."""
        if game in self.tiles:
            return
        image = title(game)
        rgb = pg.image.tobytes(image, "RGB")
        band = image.get_width() * 3 * ROWS
        tiles: list[Game] = []
        for start in range(0, len(rgb), band):
            end = min(len(rgb), start + band)
            tiles.extend(
                self.match((rgb[i], rgb[i + 1], rgb[i + 2]))
                for i in range(start, end, 3)
            )
            yield
        self.tiles[game] = tiles

    def parent(self, game: Game) -> Game:
        """Return the game whose center pixel is nearest to the game in color."""
        color = game.color or BLACK
        return min(self.games, key=lambda g: distance(self.centers[g], color))


@lru_cache(maxsize=1)
def get_library(games: tuple[Game, ...]) -> Library:
    """Return the library of the games, until the games change."""
    return Library(games)


def run(job: Iterator[None], deadline: float) -> bool:
    """Run the job until it's done or the deadline passes, and return whether done."""
    return all(time.perf_counter() < deadline for _ in job)


def focus(center: int, length: int) -> float:
    """Return the point that stays put while zooming in from all pixels to center."""
    return center * length / (length - 1) if length > 1 else 0


def edges(
    origin: float, scale: float, start: int, end: int, length: int
) -> list[tuple[int, int, int]]:
    """Return each visible pixel along an axis, with its screen edges."""
    first = max(0, math.floor((start - origin) / scale))
    last = min(length, math.ceil((end - origin) / scale))
    positions = [round(origin + i * scale) for i in range(first, last + 1)]
    return [
        (i, positions[n], positions[n + 1])
        for n, i in enumerate(range(first, last))
        if positions[n + 1] > positions[n]
    ]


def sign(number: int) -> int:
    """Return -1, 0 or 1, for a negative, zero or positive number."""
    return (number > 0) - (number < 0)


def draw_part(
    target: pg.Surface, image: pg.Surface, box: pg.Rect, visible: pg.Rect
) -> None:
    """Draw the image scaled to the box, but only the part that's visible."""
    visible = box.clip(visible)
    if not visible:
        return
    width, height = image.get_size()
    left = min(width - 1, (visible.left - box.left) * width // box.width)
    top = min(height - 1, (visible.top - box.top) * height // box.height)
    right = -(-(visible.right - box.left) * width // box.width)
    bottom = -(-(visible.bottom - box.top) * height // box.height)
    right, bottom = max(left + 1, min(width, right)), max(top + 1, min(height, bottom))
    part = image.subsurface(left, top, right - left, bottom - top)
    x, y = box.left + left * box.width // width, box.top + top * box.height // height
    size = (
        max(1, box.left + right * box.width // width - x),
        max(1, box.top + bottom * box.height // height - y),
    )
    target.blit(sharp_scale(cga.apply(part), size), (x, y))


def title(game: Game) -> pg.Surface:
    """Return the game's title screen at its original size."""
    return next(iter(game.thumbnails.values()))


def center_color(game: Game) -> Color:
    """Return the color of the center pixel of the game's title screen."""
    image = title(game)
    r, g, b, _ = image.get_at((image.get_width() // 2, image.get_height() // 2))
    return r, g, b


def thumbnail(game: Game, size: tuple[int, int]) -> pg.Surface | None:
    """Return the game's title screen at the given size, if loaded yet."""
    image = game.get_titlescreen(size)
    return None if image is None else sharp_scale(cga.apply(image), size)


def matcher(games: tuple[Game, ...]) -> Callable[[Color], Game]:
    """Return a function that finds the game whose color is nearest to a color."""
    cells: defaultdict[Color, list[tuple[Color, Game]]] = defaultdict(list)
    for game in games:
        if game.color:
            cells[cell(game.color)].append((game.color, game))
    everyone = [entry for entries in cells.values() for entry in entries]

    @cache
    def match(color: Color) -> Game:
        r, g, b = cell(color)
        nearby = [
            entry
            for dr, dg, db in product((-1, 0, 1), repeat=3)
            for entry in cells.get((r + dr, g + dg, b + db), ())
        ]
        best = min(nearby, key=lambda e: distance(e[0], color), default=None)
        if best is None or distance(best[0], color) > CELL**2:
            best = min(everyone, key=lambda e: distance(e[0], color))
        return best[1]

    return match


def cell(color: Color) -> Color:
    """Return the cell of a color."""
    r, g, b = color
    return r // CELL, g // CELL, b // CELL


def distance(a: Color, b: Color) -> int:
    """Return the squared distance between two colors."""
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2
