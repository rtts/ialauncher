"""Title screens made of title screens - wormhole edition."""

import math
import time
from collections.abc import Iterator
from itertools import pairwise
from typing import override

import pygame as pg

from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes import BLACK, Scene
from ialauncher.scenes.droste.library import get_library, title
from ialauncher.scenes.droste.tiles import Tiled, draw_part, edges
from ialauncher.utils import letterbox

type Size = tuple[int, int]

GAMES = 4
AHEAD = 3
COLUMNS = 32
BUDGET = 0.008
LANDING = 0.01


class Flight:
    """A flight through the wormhole."""

    def __init__(self, game: Game, size: Size) -> None:
        """Get ready to fly into the game, with frames of the size."""
        self.game = game
        self.outer = game
        self.size = size
        self.layers: list[Layer] = []
        self.level = 0.0
        self.job = self.plan()

    @property
    def ready(self) -> bool:
        """Return whether the first keyframe is rendered."""
        return bool(self.layers and self.layers[0].keyframes)

    @property
    def depth(self) -> float:
        """Return how many levels the flight goes in."""
        return sum(layer.depth for layer in self.layers)

    def plan(self) -> Iterator[bool]:
        """Match the ancestors, then render the keyframes not passed, up to AHEAD."""
        library = get_library(
            tuple(g for g in gamelist.all_games if g.color and g.thumbnails)
        )
        yield True
        games = [self.game]
        while len(games) < GAMES:
            games.insert(0, library.parent(games[0]))
            yield True
        self.outer = games[0]
        for game in games:
            for _ in library.match_tiles(game):
                yield True
        layers = []
        for game, center in pairwise(games):
            layers.append(Layer(game, library.matches(game), center))
            yield True
        self.layers = layers
        size = self.size
        start = 0.0
        for index, layer in enumerate(self.layers):
            for level in range(math.ceil(layer.depth)):
                while start + level > self.level + AHEAD:
                    yield False
                for _ in layer.render(level, size):
                    if self.keyframe() > (index, level):
                        break
                    yield True
            start += layer.depth

    def prepare(self, deadline: float) -> None:
        """Work on the flight until the deadline, or until it's far enough ahead."""
        for busy in self.job:
            if not busy or time.perf_counter() > deadline:
                return

    def position(self) -> tuple[int, float]:
        """Return the layer at the current level, and the level in that layer."""
        level = self.level
        for index, layer in enumerate(self.layers):
            if level < layer.depth:
                return index, level
            level -= layer.depth
        return len(self.layers), 0.0

    def keyframe(self) -> tuple[int, int]:
        """Return the layer and level of the keyframe the current frame is cut from."""
        index, level = self.position()
        return index, math.floor(level)

    def frame(self) -> pg.Surface | None:
        """Return the frame at the current level, rendering its keyframe if need be."""
        index, level = self.position()
        for layer in self.layers[:index]:
            layer.keyframes.clear()
        if index == len(self.layers):
            return None
        layer = self.layers[index]
        if math.floor(level) not in layer.keyframes:
            for _ in self.job:
                if math.floor(level) in layer.keyframes:
                    break
        return layer.frame(level, self.size)


class Wormhole(Scene):
    """A wormhole made of title screens made of title screens."""

    def __init__(self, flight: Flight, rate: float, then: NextScene) -> None:
        """Get ready to fly in, slowing from the rate in levels per frame by LANDING."""
        super().__init__()
        self.flight = flight
        self.frames = flight.depth / rate * -math.log(LANDING) / (1 - LANDING)
        self.elapsed = 0
        self.then = then

    @override
    def start(self) -> NextScene:
        """Clear the screen around the frames."""
        self.screen.fill(BLACK)
        return None

    @override
    def update(self) -> NextScene:
        """Zoom in ever slower, and continue after arriving."""
        self.elapsed += 1
        progress = min(1, self.elapsed / self.frames)
        speed = LANDING**progress
        self.flight.level = self.flight.depth * (1 - speed) / (1 - LANDING)
        self.flight.prepare(time.perf_counter() + BUDGET)
        if (frame := self.flight.frame()) is None or progress == 1:
            return self.then
        self.screen.blit(frame, letterbox(self.screen.get_rect()))
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Ignore the keys while flying."""
        return None


class Layer(Tiled):
    """Lightweight version of Droste's Layer."""

    def __init__(self, game: Game, tiles: list[Game], center: Game) -> None:
        """Remember the title screen and its tiles, with the center one."""
        self.title = title(game)
        self.size = width, height = self.title.get_size()
        self.depth = math.log2(width)
        self.stretch = math.log(height) / math.log(width)
        middle = width // 2, height // 2
        self.focus = middle[0] * width / (width - 1), middle[1] * height / (height - 1)
        self.tiles = tiles
        self.tiles[middle[1] * width + middle[0]] = center
        self.keyframes: dict[int, pg.Surface] = {}

    def window(self, level: float) -> tuple[float, float, float, float]:
        """Return the left, top, width and height of what's on screen at the level."""
        zoom_x, zoom_y = 2**-level, 2 ** -(level * self.stretch)
        return (
            self.focus[0] * (1 - zoom_x),
            self.focus[1] * (1 - zoom_y),
            self.size[0] * zoom_x,
            self.size[1] * zoom_y,
        )

    def render(self, level: int, size: Size) -> Iterator[None]:
        """Render the keyframe of what's on screen at the level, part by part."""
        keyframe = pg.Surface(size)
        left, top, width, height = self.window(level)
        scale = size[0] / width, size[1] / height
        origin = -left * scale[0], -top * scale[1]
        scaled: dict[tuple[Game, Size], pg.Surface | None] = {}
        rows = edges(origin[1], scale[1], 0, size[1], self.size[1])
        columns = edges(origin[0], scale[0], 0, size[0], self.size[0])
        count = max(1, len(columns) // COLUMNS)
        splits = [columns[len(columns) * i // count][1] for i in range(1, count)]
        parts = list(pairwise([0, *splits, size[0]]))
        for _, row_top, row_bottom in rows:
            for left, right in parts:
                part = pg.Rect(left, row_top, right - left, row_bottom - row_top)
                self.draw_tiles(keyframe, part, origin, scale, scaled)
                yield
        self.keyframes[level] = keyframe

    def frame(self, level: float, size: Size) -> pg.Surface:
        """Return the frame at the level, cut from its keyframe."""
        start = math.floor(level)
        self.keyframes = {k: v for k, v in self.keyframes.items() if k >= start}
        image = self.cut(start, level, size)
        if level >= 1:
            return image
        frame = pg.Surface(size)
        left, top, width, height = self.window(level)
        scale = size[0] / width, size[1] / height
        x, y = -left * scale[0], -top * scale[1]
        box = pg.Rect(
            round(x),
            round(y),
            round(x + self.size[0] * scale[0]) - round(x),
            round(y + self.size[1] * scale[1]) - round(y),
        )
        draw_part(frame, self.title, box, frame.get_rect())
        image.set_alpha(round(255 * level))
        frame.blit(image, (0, 0))
        return frame

    def cut(self, start: int, level: float, size: Size) -> pg.Surface:
        """Return the frame at the level, cut from the keyframe of the start level."""
        keyframe = self.keyframes[start]
        (left, top, width, height), outer = self.window(level), self.window(start)
        scale = keyframe.get_width() / outer[2], keyframe.get_height() / outer[3]
        area = pg.Rect(
            round((left - outer[0]) * scale[0]),
            round((top - outer[1]) * scale[1]),
            round(width * scale[0]),
            round(height * scale[1]),
        ).clip(keyframe.get_rect())
        return pg.transform.smoothscale(keyframe.subsurface(area), size)
