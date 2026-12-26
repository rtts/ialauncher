"""Cache: the metadata and title screens of all games in metadata.dat."""

import tempfile
from configparser import RawConfigParser
from pathlib import Path
from unittest import TestCase, mock

import pygame as pg

from ialauncher import cache
from ialauncher.game import Game
from ialauncher.gamelist import Gamelist

INI = "[metadata]\ntitle = {}\nyear = 1990\nurl = https://example.com/G.ZIP\n"


class TestCache(TestCase):
    """Writing and reading metadata.dat."""

    def setUp(self) -> None:
        """Create a game with an indexed and one with a truecolor title screen."""
        self.games_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, depth in (("Indexed", 8), ("Truecolor", 24)):
            path = self.games_dir / name
            path.mkdir()
            (path / "metadata.ini").write_text(INI.format(name))
            image = pg.Surface((7, 5), depth=depth)
            if depth == 8:  # noqa: PLR2004
                image.set_palette([(i, 255 - i, i // 2) for i in range(256)])
            for x in range(7):
                for y in range(5):
                    image.set_at((x, y), (x * 30, 255 - y * 40, x * y))
            pg.image.save(image, path / "title.png")
        self.games = self.load()

    def load(self) -> list[Game]:
        """Return both games, with their title screens."""
        games = [Game(self.games_dir / name) for name in ("Indexed", "Truecolor")]
        for game in games:
            game.load_titlescreen()
        return games

    def test_cache(self) -> None:
        """Cached games are the same, without reading any other files."""
        games = [Game(game.path) for game in self.games]
        cache.write_cache(self.games_dir, games)
        gamelist = Gamelist()
        names, cached = cache.read_cache(self.games_dir)
        with (
            mock.patch.object(pg.image, "load", side_effect=AssertionError),
            mock.patch.object(RawConfigParser, "read", side_effect=AssertionError),
        ):
            for name, entry in zip(names, cached, strict=True):
                gamelist.add(self.games_dir / name, entry)
        for old, new in zip(self.games, gamelist.all_games, strict=True):
            self.assertEqual((old.title, old.color), (new.title, new.color))
            self.assertEqual(list(old.thumbnails), list(new.thumbnails))
            for a, b in zip(
                old.thumbnails.values(), new.thumbnails.values(), strict=True
            ):
                self.assertEqual(a.get_bitsize(), b.get_bitsize())
                self.assertEqual(a.get_masks(), b.get_masks())
                self.assertEqual(pg.image.tobytes(a, "RGB"), pg.image.tobytes(b, "RGB"))

    def test_no_cache(self) -> None:
        """Without metadata.dat, there are no cached games."""
        names, cached = cache.read_cache(self.games_dir)
        self.assertEqual((names, list(cached)), ([], []))
