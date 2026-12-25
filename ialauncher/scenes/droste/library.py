"""Color-matching library of games."""

from array import array
from collections import defaultdict
from collections.abc import Callable, Iterator
from functools import cache, lru_cache
from itertools import accumulate, product
from math import exp
from random import choices

import pygame as pg

from ialauncher.game import Game
from ialauncher.scenes import BLACK

type Color = tuple[int, int, int]

PIXELS = 8
CELL = 64
SPREAD = 16
WEIGHTS = [exp(-squared / (2 * SPREAD**2)) for squared in range(CELL**2 + 1)]


class Library:
    """Color-matching library of games."""

    def __init__(self, games: tuple[Game, ...]) -> None:
        """Sort the games by color, and note the colors of their center pixels."""
        self.games = games
        self.match = matcher(games)
        self.centers = {game: center_color(game) for game in games}

        # Integers rather than Game objects, because otherwise the
        # garbage collector goes berserk.
        self.tiles: dict[Game, array[int]] = {}

    def match_tiles(self, game: Game) -> Iterator[None]:
        """Match each pixel of the game's title screen, a few at a time."""
        if game in self.tiles:
            return
        rgb = pg.image.tobytes(title(game), "RGB")
        band = 3 * PIXELS
        tiles = array("H")
        for start in range(0, len(rgb), band):
            end = min(len(rgb), start + band)
            tiles.extend(
                self.match((rgb[i], rgb[i + 1], rgb[i + 2]))
                for i in range(start, end, 3)
            )
            yield
        self.tiles[game] = tiles

    def matches(self, game: Game) -> list[Game]:
        """Return the matching game of each pixel of the game's title screen."""
        return [self.games[index] for index in self.tiles[game]]

    def parent(self, game: Game) -> Game:
        """Return a game whose center pixel is near the game in color."""
        color = game.color or BLACK
        near = [g for g in self.games if distance(self.centers[g], color) <= CELL**2]
        if near:
            weights = [WEIGHTS[distance(self.centers[g], color)] for g in near]
            return choices(near, weights)[0]  # noqa: S311
        return min(self.games, key=lambda g: distance(self.centers[g], color))


@lru_cache(maxsize=1)
def get_library(games: tuple[Game, ...]) -> Library:
    """Return the library of the games, until the games change."""
    return Library(games)


def title(game: Game) -> pg.Surface:
    """Return the game's title screen at its original size."""
    return next(iter(game.thumbnails.values()))


def center_color(game: Game) -> Color:
    """Return the color of the center pixel of the game's title screen."""
    image = title(game)
    r, g, b, _ = image.get_at((image.get_width() // 2, image.get_height() // 2))
    return r, g, b


def matcher(games: tuple[Game, ...]) -> Callable[[Color], int]:
    """Return a function that picks the index of a game whose color is near a color."""
    cells: defaultdict[Color, list[tuple[Color, int]]] = defaultdict(list)
    for index, game in enumerate(games):
        if game.color:
            cells[cell(game.color)].append((game.color, index))
    everyone = [entry for entries in cells.values() for entry in entries]

    @cache
    def candidates(color: Color) -> tuple[array[int], array[float]]:
        red, green, blue = color
        r, g, b = cell(color)
        indices, weights = array("H"), array("d")
        for dr, dg, db in product((-1, 0, 1), repeat=3):
            for near, index in cells.get((r + dr, g + dg, b + db), ()):
                # Same as distance(), but inlined, because calling it for every
                # nearby game makes looking up a new color much slower.
                x, y, z = near[0] - red, near[1] - green, near[2] - blue
                if (squared := x * x + y * y + z * z) <= CELL**2:
                    indices.append(index)
                    weights.append(WEIGHTS[squared])
        if not indices:
            indices.append(min(everyone, key=lambda e: distance(e[0], color))[1])
            weights.append(1)
        return indices, array("d", accumulate(weights))

    def match(color: Color) -> int:
        indices, cumulative = candidates(color)
        return choices(indices, cum_weights=cumulative)[0]  # noqa: S311

    return match


def cell(color: Color) -> Color:
    """Return the cell of a color."""
    r, g, b = color
    return r // CELL, g // CELL, b // CELL


def distance(a: Color, b: Color) -> int:
    """Return the squared distance between two colors."""
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2
