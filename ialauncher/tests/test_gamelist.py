"""The list of games."""

import unittest
from pathlib import Path
from typing import override
from unittest import mock

from ialauncher.game import Game
from ialauncher.gamelist import Gamelist


def game(name: str, *, autoplay: int) -> Game:
    """Return a game that autoplays for the given seconds."""
    metadata = {"title": name, "year": "1990", "url": f"https://example.com/{name}"}
    game = Game(Path(name), metadata)
    game.autoplay = autoplay
    return game


class TestGamelist(unittest.TestCase):
    """The list of games."""

    @override
    def setUp(self) -> None:
        """Don't save the rotation."""
        self.enterContext(mock.patch("ialauncher.gamelist.write_option"))

    def test_random_game(self) -> None:
        """A random game is always one that autoplays."""
        gamelist = Gamelist()
        gamelist.all_games[:] = [
            game("A", autoplay=0),
            game("B", autoplay=60),
            game("C", autoplay=0),
        ]
        for _ in range(20):
            self.assertEqual(gamelist.random_game(), gamelist.games[1])

    def test_rotation(self) -> None:
        """The rotation alone determines the next games, in every process."""
        gamelist = Gamelist()
        gamelist.all_games[:] = [game(name, autoplay=60) for name in "ABCDEFGH"]
        gamelist.rotation = 123456.25
        picks = [gamelist.random_game() for _ in range(8)]
        names = "".join(game.identifier for game in picks if game)
        self.assertEqual(names, "HDGFACBE")

    def test_no_random_game(self) -> None:
        """Without games that autoplay, no game is picked and the current game stays."""
        gamelist = Gamelist()
        gamelist.all_games[:] = [
            game("A", autoplay=0),
            game("B", autoplay=0),
        ]
        gamelist.current_game = 1
        gamelist.select_game(gamelist.random_game())
        self.assertEqual(gamelist.current_game, 1)
