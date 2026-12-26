"""Cache of metadata and title screens of all games."""

import gzip
import pickle
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pygame as pg

if TYPE_CHECKING:
    from ialauncher.game import Game

type Cached = tuple[dict[str, str], pg.Surface]

FILENAME = "metadata.dat"
COMPRESSION = 6
INDEXED = 8


def write_cache(games_dir: Path, games: list["Game"]) -> None:
    """Write the metadata and title screens of all games to metadata.dat."""
    with gzip.open(games_dir / FILENAME, "wb", COMPRESSION) as f:
        pickle.dump([game.identifier for game in games], f)
        for game in games:
            image = pg.image.load(game.titlescreen)
            palette = None
            if image.get_bitsize() == INDEXED:
                palette = [tuple(color) for color in image.get_palette()]
            pixels = pg.image.tobytes(image, "P" if palette else "RGB")
            metadata = dict(game.config["metadata"])
            pickle.dump((metadata, pixels, image.get_size(), palette), f)


def read_cache(games_dir: Path) -> tuple[list[str], Iterator[Cached]]:
    """Return the names of all games, and an iterator that reads them one by one."""
    file = games_dir / FILENAME
    if not file.is_file():
        return [], iter(())
    games = read_games(file)
    return next(games), games


def read_games(file: Path) -> Iterator:
    """Yield the names of all games, and then the data of each game."""
    with gzip.open(file) as f:
        names = pickle.load(f)  # noqa: S301
        yield names
        for _ in names:
            metadata, pixels, size, palette = pickle.load(f)  # noqa: S301
            image = pg.image.frombuffer(pixels, size, "P" if palette else "RGB")
            if palette:
                image.set_palette(palette)
            yield metadata, image
