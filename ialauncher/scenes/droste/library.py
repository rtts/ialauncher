"""Color-matching library of games."""

from collections import defaultdict
from collections.abc import Callable, Iterator
from functools import cache, lru_cache
from itertools import product

import pygame as pg

from ialauncher.game import Game
from ialauncher.scenes import BLACK

type Color = tuple[int, int, int]

ROWS = 16
CELL = 32


class Library:
    """Color-matching library of games."""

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


def title(game: Game) -> pg.Surface:
    """Return the game's title screen at its original size."""
    return next(iter(game.thumbnails.values()))


def center_color(game: Game) -> Color:
    """Return the color of the center pixel of the game's title screen."""
    image = title(game)
    r, g, b, _ = image.get_at((image.get_width() // 2, image.get_height() // 2))
    return r, g, b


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
