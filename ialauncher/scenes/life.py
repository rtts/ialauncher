"""Conway's Game of Life.

The rules:
- A living cell with two or three living neighbors stays alive.
- Any other living cell dies.
- A dead cell with exactly three living neighbors comes to life.
"""

import random
from collections import defaultdict
from functools import cache
from typing import override

import pygame as pg

from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes import BLACK
from ialauncher.scenes.snake import Cell, Field

DENSITY = 0.35
FPS = 10
NEIGHBORS = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if (x, y) != (0, 0)]


class Life(Field):
    """Conway's Game of Life."""

    @override
    def start(self) -> NextScene:
        """Let a random part of the grid's games live."""
        self.layout()
        self.image = cache(self.title)
        games, top = gamelist.games, self.referrer.top
        self.alive: dict[Cell, Game] = {
            (i % self.cols, i // self.cols): games[(top + i) % len(games)]
            for i in range(self.cols * self.rows)
            if random.random() < DENSITY  # noqa: S311
        }
        return super().start()

    @override
    def update(self) -> NextScene:
        """Draw this generation, and make way for the next."""
        self.screen.fill(BLACK)
        self.screen.fblits(
            (self.image(game), self.cell(pos)) for pos, game in self.alive.items()
        )
        self.alive = self.next_generation()
        return None

    @override
    def get_events(self) -> list[pg.event.Event]:
        """Run at FPS generations per second."""
        self.clock.tick(FPS)
        return pg.event.get()

    def next_generation(self) -> dict[Cell, Game]:
        """Apply the rules to every cell at once."""
        neighbors: defaultdict[Cell, list[Game]] = defaultdict(list)
        for (x, y), game in self.alive.items():
            for dx, dy in NEIGHBORS:
                neighbors[(x + dx) % self.cols, (y + dy) % self.rows].append(game)
        return {
            pos: self.alive[pos] if pos in self.alive else random.choice(games)  # noqa: S311
            for pos, games in neighbors.items()
            if len(games) == 3 or (len(games) == 2 and pos in self.alive)  # noqa: PLR2004
        }
