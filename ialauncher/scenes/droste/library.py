"""Color-matching library of games."""

from array import array
from collections import defaultdict
from collections.abc import Callable, Iterator
from functools import cache, lru_cache
from heapq import nsmallest
from itertools import product
from random import choice

import pygame as pg

from ialauncher.game import Game
from ialauncher.scenes import BLACK, WHITE

type Color = tuple[int, int, int]

ROWS = 4
CELL = 32
WHITES = 7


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
        """Match each pixel of the game's title screen, a band of rows at a time."""
        if game in self.tiles:
            return
        image = title(game)
        rgb = pg.image.tobytes(image, "RGB")
        band = image.get_width() * 3 * ROWS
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
            return choice(near)  # noqa: S311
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
    def candidates(color: Color) -> tuple[int, ...]:
        if color == WHITE:
            whites = nsmallest(WHITES, everyone, key=lambda e: distance(e[0], color))
            return tuple(index for _, index in whites)
        r, g, b = cell(color)
        near = tuple(
            index
            for dr, dg, db in product((-1, 0, 1), repeat=3)
            for near_color, index in cells.get((r + dr, g + dg, b + db), ())
            if distance(near_color, color) <= CELL**2
        )
        return near or (min(everyone, key=lambda e: distance(e[0], color))[1],)

    def match(color: Color) -> int:
        return choice(candidates(color))  # noqa: S311

    return match


def cell(color: Color) -> Color:
    """Return the cell of a color."""
    r, g, b = color
    return r // CELL, g // CELL, b // CELL


def distance(a: Color, b: Color) -> int:
    """Return the squared distance between two colors."""
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2
