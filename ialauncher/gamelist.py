"""The list of games."""

import bisect
import gc
import hashlib
import itertools
import math
import random
import re
import traceback
from contextlib import suppress
from pathlib import Path
from threading import Event, Thread
from typing import override

import pygame as pg

from ialauncher.cache import Cached
from ialauncher.config import write_option
from ialauncher.game import Game
from ialauncher.watcher import MetadataWatcher

GAMES_LOADED = pg.event.custom_type()
LOADING_FAILED = pg.event.custom_type()
BATCH_SIZE = 30
GOLDEN_STEP = (math.sqrt(5) - 1) / 2
SHUFFLES = 1_000_000
FLOOR = 30
CEILING = 300


class Gamelist:
    """The list of games."""

    def __init__(self) -> None:
        """Start with an empty list."""
        self.all_games: list[Game] = []
        self.ready_games = self.all_games  # The games to be shown, pre-filter
        self.games = self.all_games  # The games to be shown, post-filter
        self.ready = False
        self.current_game = 0
        self.current_identifier = ""
        self.query = ""
        self.loader: GameLoader | None = None
        self.watcher: MetadataWatcher | None = None
        self.rotation = random.uniform(0, SHUFFLES)  # noqa: S311

    def add(self, game_dir: Path, cached: Cached | None = None) -> None:
        """Add the game in the given directory, with its thumbnails if cached."""
        metadata, image = cached or (None, None)
        game = Game(game_dir, metadata)
        if image:
            game.create_thumbnails(image)
        self.all_games.append(game)

    def sort(self) -> None:
        """Sort the games by identifier, ignoring case."""
        self.all_games.sort(key=lambda game: game.identifier.lower())

    def load_titlescreens(self) -> None:
        """Load the title screens that weren't cached in the background."""
        count = len(self.games)
        order = dict.fromkeys(
            (self.current_game + sign * step) % count
            for step in range(count // 2 + 1)
            for sign in (-1, 1)
        )
        games = [self.games[i] for i in order if not self.games[i].thumbnails]
        if not games:
            freeze()
            return
        self.loader = GameLoader(games)
        self.loader.start()

    def stop_loading(self) -> None:
        """Stop loading the title screens, if that's still going on."""
        if self.loader:
            self.loader.stop()

    def watch(self) -> None:
        """Watch the metadata.ini files of all games for changes, on Linux."""
        self.watcher = MetadataWatcher([game.path for game in self.all_games])
        self.watcher.start()

    def stop_watching(self) -> None:
        """Stop watching the metadata.ini files, if that's going on."""
        if self.watcher:
            self.watcher.stop()
            self.watcher = None

    def changed_games(self) -> list[Game]:
        """Return the games whose metadata.ini changed since the last call."""
        if not self.watcher:
            return []
        changed = self.watcher.pop_changed()
        return [game for game in self.all_games if game.path in changed]

    def show_game(self, game: Game) -> None:
        """Show all games, without any filter, and select the given game."""
        self.query = ""
        self.show_ready(ready=False)
        self.current_game = self.games.index(game)

    def show_ready(self, *, ready: bool) -> None:
        """Show only the games that are ready to play, or all games.

        If no game is ready, show all games. Keep the filter, even if no
        ready game matches it.
        """
        ready_games = [g for g in self.all_games if g.is_ready()] if ready else []
        self.ready = bool(ready_games)
        self.ready_games = ready_games or self.all_games
        self.show(self.matching(self.query))

    def show(self, games: list[Game]) -> None:
        """Show the given games; keep the current game, or select the next one.

        While no games are shown, remember the current game for when
        games are shown again.
        """
        if game := self.get_current_game():
            self.current_identifier = game.identifier.lower()
        self.games = games

        # Update the current_game index to still point to the same
        # game, or the nearest one after it, or 0.
        self.current_game = next(
            (
                i
                for i, g in enumerate(self.games)
                if g.identifier.lower() >= self.current_identifier
            ),
            0,
        )

    def matching(self, query: str) -> list[Game]:
        """Return the ready games whose identifier matches the regex, ignoring case.

        Games whose year matches at the start match as well, so that
        typing a year shows all games from that year. While the regex
        is incomplete, like "(doom", its longest valid prefix is used.
        """
        pattern = self.compile(query)
        return [
            g
            for g in self.ready_games
            if pattern.search(g.identifier) or pattern.match(g.year)
        ]

    @staticmethod
    def compile(query: str) -> re.Pattern[str]:
        """Compile the longest prefix of the query that is a valid regex."""
        for end in range(len(query), 0, -1):
            try:
                return re.compile(query[:end], re.IGNORECASE)
            except re.error:
                continue
        return re.compile("")

    def add_to_filter(self, char: str) -> None:
        """Add a character to the filter, even if no ready game matches."""
        self.query += char
        self.show(self.matching(self.query))

    def clear_filter(self) -> None:
        """Show all ready games again."""
        if self.query:
            self.query = ""
            self.show(self.ready_games)

    def get_current_game(self) -> Game | None:
        """Return the current game, or None if no games are shown."""
        return self.games[self.current_game] if self.games else None

    def next_game(self) -> None:
        """Move to the next game, wrapping around at the end."""
        if self.games:
            self.current_game = (self.current_game + 1) % len(self.games)

    def previous_game(self) -> None:
        """Move to the previous game, wrapping around at the start."""
        if self.games:
            self.current_game = (self.current_game - 1) % len(self.games)

    def select_game(self, game: Game | None) -> None:
        """Make the game the current game, if any."""
        if game:
            self.current_game = self.games.index(game)

    def random_game(self, *, balanced: bool = True) -> Game | None:
        """Pick random game using golden ratio rotation.

        Picking games at random gets the distribution right in the
        long run, but random picks clump together. It's the birthday
        paradox: in a room of only 23 people, two of them probably
        share a birthday. In the same way, picking from 3000 games
        uniformly, the first repeat already appears after about 70
        games.

        Using golden ratio rotation avoids that. The golden ratio
        minus one, about 0.618, is the "most irrational" number: no
        fraction with a small denominator comes close to it. So when
        you keep stepping around a circle by that amount, the steps
        never fall into a repeating pattern, and every new step lands
        in one of the biggest gaps left by the earlier ones. The
        three-gap theorem makes this exact: after any number of steps,
        the gaps between all the points visited so far come in at most
        three different lengths.

        Two things follow when the circle is divided into arcs, one
        per game, each as long as that game's share of the total
        weight. First, the steps land on each arc as often as the arc
        is long, so every game comes up exactly as often as its weight
        says. Second, the visits to an arc are evenly spaced as well:
        a game with a share of 1 in 500 comes up about once every 500
        picks, not twice in quick succession by bad luck. Repeats
        still happen, but only as often as the weights require.

        The weights are determined by `balanced`. When it's true, a
        game's weight is 1/T, where T is its autoplay time. Short
        games come up more often, but since each pick of a game lasts
        T seconds, the expected screen time is proportional to 1/T * T
        = 1, so in the long run every game gets the same share of
        screen time. When it's false, the weights are reversed: long
        games come up more often. This is reserved for Starfield.

        The rotation is a single number, saved every time it changes. Its
        whole part determines the order of the games on the circle,
        and its fraction is the current position on the circle.
        """
        games = [game for game in self.games if game.autoplay > 0]
        if not games:
            return None
        shuffle, position = divmod(self.rotation, 1)
        games.sort(
            key=lambda game: hashlib.sha256(
                f"{shuffle:.0f} {game.identifier}".encode()
            ).digest()
        )
        weights = [
            1 / max(game.autoplay, FLOOR) if balanced else min(game.autoplay, CEILING)
            for game in games
        ]
        position = (position + GOLDEN_STEP) % 1
        self.rotation = shuffle + position
        with suppress(OSError):
            write_option("rotation", str(self.rotation))
        ends = list(itertools.accumulate(weights))
        index = bisect.bisect(ends, position * ends[-1])
        return games[min(index, len(games) - 1)]


class GameLoader(Thread):
    """A thread that loads the title screens of games.

    After every BATCH_SIZE games, and after the last one, it posts
    GAMES_LOADED, so that the scene draws the new thumbnails.
    If a title screen can't be loaded, it posts LOADING_FAILED
    with the traceback, and stops.

    Once all are loaded, freeze them.
    """

    def __init__(self, games: list[Game]) -> None:
        """Prepare to load the title screens of the games, in order."""
        self.games = games
        self.stopped = Event()
        super().__init__(daemon=True)

    @override
    def run(self) -> None:
        """Load the title screens until all are loaded, or stop() is called."""
        for count, game in enumerate(self.games, 1):
            if self.stopped.is_set():
                return
            try:
                game.load_titlescreen()
            except Exception:  # noqa: BLE001
                message = f"Failed to load {game.title}\n\n{traceback.format_exc()}"
                pg.event.post(pg.event.Event(LOADING_FAILED, message=message))
                return
            if count % BATCH_SIZE == 0 or count == len(self.games):
                pg.event.post(pg.event.Event(GAMES_LOADED))
        freeze()

    def stop(self) -> None:
        """Stop loading, and wait for the title screen being loaded."""
        self.stopped.set()
        self.join()


def freeze() -> None:
    """Make the garbage collector skip all games, instead of dropping frames."""
    gc.collect()
    gc.freeze()


gamelist = Gamelist()
