"""Color-matching library of games."""

from array import array
from collections.abc import Iterator, Sequence
from functools import cache, lru_cache, partial
from math import dist
from random import choice

import pygame as pg

from ialauncher.game import Game
from ialauncher.scenes import BLACK

type Color = tuple[int, int, int]

PIXELS = 16  # per step
TOLERANCE = 64


class Library:
    """Color-matching library of games."""

    def __init__(self, games: tuple[Game, ...]) -> None:
        """Sort the games by color, and note the colors of their center pixels."""
        self.games = games
        self.near = cache(partial(near, [game.color or BLACK for game in games]))
        self.centers = [center_color(game) for game in games]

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
                choice(self.near((rgb[i], rgb[i + 1], rgb[i + 2])))  # noqa: S311
                for i in range(start, end, 3)
            )
            yield
        self.tiles[game] = tiles

    def matches(self, game: Game) -> list[Game]:
        """Return the matching game of each pixel of the game's title screen."""
        return [self.games[index] for index in self.tiles[game]]

    def parent(self, game: Game) -> Game:
        """Return a game whose center pixel is near the game in color."""
        return self.games[choice(near(self.centers, game.color or BLACK))]  # noqa: S311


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


def near(colors: Sequence[Color], color: Color) -> array[int]:
    """Return the indices of the colors near a color, or else of the nearest one."""
    distances = [dist(other, color) for other in colors]
    limit = max(TOLERANCE, min(distances))
    return array("H", [i for i, distance in enumerate(distances) if distance <= limit])
