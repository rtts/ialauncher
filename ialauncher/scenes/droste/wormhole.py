"""Title screens made of title screens - wormhole edition."""

import math
from collections.abc import Iterator
from itertools import pairwise
from typing import override

import pygame as pg

from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes import BLACK, Scene
from ialauncher.scenes.droste.library import get_library, title
from ialauncher.scenes.droste.tiles import Tiled, edges, run
from ialauncher.utils import letterbox

type Size = tuple[int, int]

GAMES = 3  # 17 levels
PIXELS = 32  # per step
TOUCHDOWN = 0.01


class Landing:
    """A precomputed landing."""

    def __init__(self, game: Game, size: Size) -> None:
        """Initialize."""
        self.game = game
        self.outer = game
        self.size = size
        self.layers: list[Layer] = []
        self.level = 0.0
        self.ready = False
        self.job = self.plan()

    @property
    def depth(self) -> float:
        """Return how many zoom levels the landing goes through."""
        return sum(layer.depth for layer in self.layers)

    def plan(self) -> Iterator[None]:
        """Match the ancestors, then render the keyframes."""
        library = get_library(
            tuple(g for g in gamelist.all_games if g.color and g.thumbnails)
        )
        yield
        games = [self.game]
        while len(games) < GAMES:
            games.insert(0, library.parent(games[0]))
            yield
        self.outer = games[0]
        for game in games:
            for _ in library.match_tiles(game):
                yield
        for game, center in pairwise(games):
            self.layers.append(Layer(game, library.matches(game), center))
            yield
        for layer in self.layers:
            for level in range(math.ceil(layer.depth)):
                yield from layer.render(level, self.size)

    def prepare(self, deadline: float) -> None:
        """Work on the landing until the deadline, or until it's done."""
        self.ready = run(self.job, deadline)

    def frame(self) -> pg.Surface:
        """Return the frame at the current level, and forget the keyframes passed."""
        level = self.level
        *passing, last = self.layers
        for layer in passing:
            if level < layer.depth:
                return layer.frame(level, self.size)
            layer.keyframes.clear()
            level -= layer.depth
        return last.frame(level, self.size)


class Wormhole(Scene):
    """A wormhole made of title screens made of title screens."""

    def __init__(self, landing: Landing, rate: float, then: NextScene) -> None:
        """Initialize."""
        super().__init__()
        self.landing = landing
        self.frames = landing.depth / rate * -math.log(TOUCHDOWN) / (1 - TOUCHDOWN)
        self.elapsed = 0
        self.then = then

    @override
    def start(self) -> NextScene:
        """Clear the screen."""
        self.screen.fill(BLACK)
        return None

    @override
    def update(self) -> NextScene:
        """Reduce speed until touchdown."""
        self.elapsed += 1
        progress = self.elapsed / self.frames
        if progress >= 1:
            return self.then
        speed = TOUCHDOWN**progress
        self.landing.level = self.landing.depth * (1 - speed) / (1 - TOUCHDOWN)
        self.screen.blit(self.landing.frame(), letterbox(self.screen.get_rect()))
        return None

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Ignore all keys."""
        return None


class Layer(Tiled):
    """Lightweight version of Droste's Layer."""

    def __init__(self, game: Game, tiles: list[Game], center: Game) -> None:
        """Remember the title screen and its tiles, with the center one."""
        self.size = width, height = title(game).get_size()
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
        count = max(1, len(columns) // PIXELS)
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
