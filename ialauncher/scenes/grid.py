"""All games in a grid with infinite zoom and infinite scrolling."""

from collections.abc import Iterator
from contextlib import suppress
from functools import cached_property
from itertools import pairwise, repeat
from typing import override

import pygame as pg

from ialauncher.bios import held_keys
from ialauncher.cga import cga
from ialauncher.engine import NextScene
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes import (
    BLACK,
    CYAN,
    FONT_FAMILY,
    GRID_LARGER,
    GRID_SMALLER,
    MAGENTA,
    hero,
    snake,
)
from ialauncher.scenes.browse import Browse
from ialauncher.scenes.download import Download
from ialauncher.scenes.play import Autoplay, Play
from ialauncher.scenes.stars import Stars
from ialauncher.scenes.unzip import Unzip
from ialauncher.utils import (
    ASPECT_RATIO,
    find_emulator,
    grid_margin,
    letterbox,
    sharp_scale,
)

GRID_SCROLLS = {
    pg.K_RIGHT: (0, 1),
    pg.K_LEFT: (0, -1),
    pg.K_DOWN: (1, 0),
    pg.K_UP: (-1, 0),
}
MIN_COLS = 2
MOUSE_EXPIRED = pg.event.custom_type()
MOUSE_TIMEOUT = 1000
MENU_ITEMS = [
    ("Autoplay game", "Space", pg.K_SPACE, 0),
    ("Play game", "Enter", pg.K_RETURN, 0),
    ("Reset game", "Shift-Enter", pg.K_RETURN, pg.KMOD_SHIFT),
    ("{} favorites", "Ctrl-Enter", pg.K_RETURN, pg.KMOD_CTRL),  # Add to/Remove from
    ("DOSBox prompt", "Alt-Enter", pg.K_RETURN, pg.KMOD_ALT),
]


class Grid(Browse):
    """All games in a grid with infinite zoom and infinite scrolling."""

    def __init__(self) -> None:
        """Initialize as a 2-column grid."""
        super().__init__()
        self.cols = MIN_COLS
        self.top = self.pos = gamelist.current_game
        self.scroll_y = 0
        self.cache: dict[tuple[Game, tuple[int, int], int | None], pg.Surface] = {}
        self.menu: Menu | None = None
        self.mouse_until = 0
        self.stars_pending = False
        self.layout_size = 0, 0
        self.set_cursor(pg.SYSTEM_CURSOR_HAND)

    @override
    def update(self) -> NextScene:
        """Lay out the grid when the screen size changed, and update the pointer."""
        if self.screen.get_size() != self.layout_size:
            self.layout_size = self.screen.get_size()
            self.resize(self.cols)
        if self.menu and self.menu.highlighted is None:
            cursor = pg.SYSTEM_CURSOR_ARROW
        else:
            cursor = pg.SYSTEM_CURSOR_HAND
        if cursor != self.cursor:
            self.set_cursor(cursor)
        # Wait until key repeats stop before launching stars.exe
        if self.stars_pending and not held_keys:
            self.stars_pending = False
            return Stars(self)
        return super().update()

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Show the pointer while it's used, and let the menu handle events first."""
        if event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL):
            self.mouse_until = pg.time.get_ticks() + MOUSE_TIMEOUT
            pg.time.set_timer(MOUSE_EXPIRED, MOUSE_TIMEOUT, loops=1)
        elif event.type == MOUSE_EXPIRED:
            self.skip_frame = True
        if menu := self.menu:
            choice = menu.choice(event)
            if self.handle_menu(menu, event):
                return None if choice is None else self.choose(*choice)
        return super().handle(event)

    def choose(self, key: int, mod: int) -> NextScene:
        """Autoplay the current game with Space, or play it with Enter and mod."""
        if key == pg.K_SPACE:
            return self.autoplay()
        return self.play(mod)

    def autoplay(self) -> NextScene:
        """Download the current game if needed, and autoplay it alongside the grid."""
        game = gamelist.get_current_game()
        if game is None or not Autoplay.qualifies(game):
            return None
        if game.is_running() or not find_emulator(game):
            return None
        return self.download_and_autoplay(game, self, aborted=self, wait=False)

    @override
    def launch(self, game: Game, *, autorun: bool) -> NextScene:
        """Get the game ready if needed, and play it alongside the grid."""
        play = Play(game, self, autorun=autorun, wait=False)
        return Download(game, Unzip(game, play))

    @override
    def intercept(self, event: pg.event.Event) -> bool:
        """Clear filter after switching CGA mode with cheat code."""
        if not super().intercept(event):
            return False
        self.clear_filter()
        return True

    def set_cursor(self, cursor: int) -> None:
        """Change the mouse pointer, if the video driver supports that."""
        self.cursor = cursor
        with suppress(pg.error):
            pg.mouse.set_cursor(cursor)

    @cached_property
    def menu_font(self) -> pg.font.Font:
        """The font of the menu."""
        return pg.font.SysFont(FONT_FAMILY, 12)

    @property
    def row_height(self) -> float:
        """The height of a row of 4:3 cells that fill the width of the grid."""
        return max(1, self.screen.get_width() / self.cols / ASPECT_RATIO)

    @property
    def tile_size(self) -> tuple[int, int]:
        """The size of each title screen."""
        cell = pg.Rect(0, 0, self.screen.get_width() // self.cols, int(self.row_height))
        margin = grid_margin(cell.width)
        return letterbox(cell.inflate(-margin, -margin)).size

    def row_top(self, row: int) -> int:
        """Return the top of a row in whole pixels, relative to the grid.

        Like the columns, each row is rounded separately, so that the
        rows fill the grid without gaps. On a 4:3 screen, as many rows
        as columns fit exactly.
        """
        return round(row * self.row_height - self.scroll_y)

    def bottom_scroll_y(self) -> int:
        """Return the scroll_y that aligns the bottom row with the bottom edge."""
        height = self.screen.get_height()
        rows = 1
        while round(rows * self.row_height) < height:
            rows += 1
        return round(rows * self.row_height) - height

    @property
    @override
    def show_mouse(self) -> bool:
        """Show the mouse pointer while the menu is open, or the mouse is used."""
        return self.menu is not None or pg.time.get_ticks() < self.mouse_until

    def edges(self) -> tuple[list[int], list[int]]:
        """Return the x of every column edge and the y of every row edge.

        Both lists start with the left or top edge of the first column
        or row, and end with the right or bottom edge of the last one.
        """
        width, height = self.screen.get_size()
        cols = self.cols

        # Each column spans from width * col // cols to the next
        # column's left, and each row from its own top to the next
        # row's top, so cells differ in size by at most a pixel, but
        # always fill the grid exactly, without gaps or overlaps. The
        # top row may be partly scrolled out of view by self.scroll_y,
        # and the rows continue until one would start below the
        # bottom edge.
        xs = [width * col // cols for col in range(cols + 1)]
        ys = [self.row_top(0)]
        while ys[-1] < height:
            ys.append(self.row_top(len(ys)))
        return xs, ys

    def cells(self) -> Iterator[tuple[int, pg.Rect]]:
        """Yield the position and rectangle of every (partly) visible cell."""
        xs, ys = self.edges()
        cols = self.cols

        # The cells are numbered left to right, row by row, starting
        # with self.top in the top left corner, and wrap around the
        # list of games, so that position pos shows the game at
        # pos % len(games).
        for row, (y, next_y) in enumerate(pairwise(ys)):
            for col, (x, next_x) in enumerate(pairwise(xs)):
                cell = pg.Rect(x, y, next_x - x, next_y - y)
                yield self.top + row * cols + col, cell

    def zoom(self, cols: int) -> NextScene:
        """Change the number of columns, hand over to Hero or Snake, or run stars.exe.

        Snake starts when zooming in or out reaches snake.SNAKE_COLS, and
        stars.exe when zooming out any further isn't possible.
        """
        if cols < MIN_COLS:
            return hero.Hero()
        reached = self.cols != snake.SNAKE_COLS and (
            min(self.cols, cols) <= snake.SNAKE_COLS <= max(self.cols, cols)
        )
        old_cols = self.cols
        self.resize(cols)
        if reached and gamelist.games:
            return snake.Intro(self)
        if cols > self.cols == old_cols:
            self.stars_pending = True
        return None

    def resize(self, cols: int) -> None:
        """Change the number of columns, keeping the selected game under the pointer."""
        self.cols = cols
        while self.cols > MIN_COLS and min(self.tile_size) < 1:
            self.cols -= 1
        self.scroll_y = 0
        self.cache = {}
        self.top = self.pos
        mouse = pg.mouse.get_pos()
        self.top -= next(
            (pos - self.pos for pos, cell in self.cells() if cell.collidepoint(mouse)),
            0,
        )

    def select(self, pos: int) -> None:
        """Select the game at the given position."""
        self.pos = pos
        if gamelist.games:
            gamelist.current_game = pos % len(gamelist.games)

    def point(self, point: tuple[int, int]) -> bool:
        """Select the game under the mouse pointer; return False if there is none."""
        for pos, cell in self.cells():
            if cell.collidepoint(point):
                self.select(pos)
                return True
        return False

    def scroll_by(self, rows: int, cols: int = 0) -> None:
        """Scroll infinitely in all directions."""
        if rows > 0:
            bottom_scroll_y = self.bottom_scroll_y()
            if self.scroll_y != bottom_scroll_y:
                rows -= 1
            self.scroll_y = bottom_scroll_y
        elif rows < 0:
            if self.scroll_y:
                rows += 1
            self.scroll_y = 0

        # The games form one long line that snakes through the rows,
        # and scrolling sideways slides that line along: scrolling
        # right moves every game one cell to the left, and the first
        # game of each row to the end of the row above it. Scrolling
        # left does the opposite.
        delta = rows * self.cols + cols
        self.top += delta
        self.select(self.pos + delta)
        self.point(pg.mouse.get_pos())

    @override
    def reshow(self) -> None:
        """Keep the current game in the same cell after the shown games changed."""
        offset = self.pos - self.top
        self.pos = gamelist.current_game
        self.top = self.pos - offset

    def handle_menu(self, menu: "Menu", event: pg.event.Event) -> bool:
        """Handle an event while the menu is open; return True if it was consumed."""
        if event.type == pg.MOUSEMOTION:
            highlighted = menu.item_at(event.pos)
            self.skip_frame = highlighted == menu.highlighted
            menu.highlighted = highlighted
            return True
        if event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL):
            self.menu = None
            if event.type == pg.MOUSEBUTTONDOWN and event.button == pg.BUTTON_LEFT:
                return True
            return event.type == pg.KEYDOWN and event.key in (
                pg.K_SPACE,
                pg.K_RETURN,
                pg.K_ESCAPE,
            )
        return False

    @override
    def handle_mouse(self, event: pg.event.Event) -> NextScene:
        """Select the game under the pointer; play it or open the menu on click."""
        if event.type == pg.MOUSEMOTION:
            self.skip_frame = True
            self.point(event.pos)
        elif event.button == pg.BUTTON_LEFT and self.point(event.pos):
            return self.play(pg.key.get_mods())
        elif event.button == pg.BUTTON_RIGHT and self.point(event.pos):
            self.open_menu(event.pos)
        return None

    def open_menu(self, pos: tuple[int, int]) -> None:
        """Open the menu of the current game at the given position, if any."""
        if game := gamelist.get_current_game():
            self.menu = Menu(self.menu_font, game, pos, self.screen.get_rect())

    @override
    def handle_wheel(self, event: pg.event.Event) -> NextScene:
        """Zoom with Ctrl and the mouse wheel, or scroll with the wheel alone."""
        if pg.key.get_mods() & pg.KMOD_CTRL:
            if event.y:
                return self.zoom(self.cols - event.y)
        elif event.x or event.y:
            self.scroll_by(-event.y, event.x)
        return None

    @override
    def escape(self) -> NextScene:
        """Go back to Hero."""
        return hero.Hero()

    @override
    def navigate(self, event: pg.event.Event) -> NextScene:
        """Zoom or scroll, depending on the key."""
        if event.key in GRID_LARGER:
            return self.zoom(self.cols + 1)
        if event.key in GRID_SMALLER:
            return self.zoom(self.cols - 1)
        if event.key in GRID_SCROLLS:
            self.scroll_by(*GRID_SCROLLS[event.key])
        return None

    @override
    def draw(self) -> None:
        """Draw the grid, one row at a time.

        Look up each visible game's image once, even when huge grids
        show the games more than once, then draw each row with one
        fblits() call.
        """
        if min(self.tile_size) < 1:
            self.resize(self.cols)
        if min(self.tile_size) < 1:
            self.screen.fill(BLACK)
            return
        games = gamelist.games
        if not games:
            return
        cache: dict[tuple[Game, tuple[int, int], int | None], pg.Surface] = {}
        size = width, height = self.tile_size
        cols = self.cols
        xs, ys = self.edges()
        rows = len(ys) - 1
        images = []
        blank = pg.Surface(size)

        # Collect the image of each visible game, starting with
        # self.top, but only once per game, even when huge grids show
        # the games more than once. Reuse the last frame's images, and
        # cache only these.
        for pos in range(self.top, self.top + min(rows * cols, len(games))):
            game = games[pos % len(games)]
            key = game, size, cga.palette
            image = self.cache.get(key)
            if image is None:
                title = game.get_titlescreen(size)
                if title is None:
                    images.append(blank)
                    continue
                image = sharp_scale(cga.apply(title), size)
            cache[key] = image
            images.append(image)

        # Repeat the list, so each row is one slice of it, even if the
        # row wraps past the last game, or there are fewer games than
        # columns.
        images *= cols // len(images) + 2

        # Same algorithm as cells(), see the explanation there.
        lefts = [x + (next_x - x) // 2 - width // 2 for x, next_x in pairwise(xs)]
        for row, (y, next_y) in enumerate(pairwise(ys)):
            top = y + (next_y - y) // 2 - height // 2
            start = row * cols % len(games)
            row_images = images[start : start + cols]
            self.screen.fblits(zip(row_images, zip(lefts, repeat(top)), strict=True))
        self.cache = cache

    @override
    def draw_overlays(self) -> None:
        """Draw the dots, the message, and the menu, if any."""
        super().draw_overlays()
        if self.menu:
            self.menu.draw(self.screen)


class Menu:
    """The context menu that opens when right-clicking a game."""

    PADDING = 10
    GAP = 20
    TITLE_BACKGROUND = MAGENTA
    TITLE_FOREGROUND = BLACK
    BACKGROUND = MAGENTA
    FOREGROUND = BLACK
    HIGHLIGHT_BACKGROUND = CYAN
    HIGHLIGHT_FOREGROUND = BLACK

    def __init__(
        self, font: pg.font.Font, game: Game, pos: tuple[int, int], bounds: pg.Rect
    ) -> None:
        """Lay out the menu for the game at pos, within the bounds."""
        self.font = font
        add_or_remove = "Remove from" if game.is_ready() else "Add to"
        self.items = [
            item
            for item in MENU_ITEMS
            if item[2] != pg.K_SPACE or Autoplay.qualifies(game)
        ]
        self.labels = [label.format(add_or_remove) for label, _, _, _ in self.items]
        self.highlighted: int | None = None
        font.bold = True
        self.title = font.render(
            f"{game.title} ({game.year})", antialias=True, color=self.TITLE_FOREGROUND
        )
        font.bold = False
        labels = max(font.size(label)[0] for label in self.labels)
        shortcuts = max(font.size(shortcut)[0] for _, shortcut, _, _ in self.items)
        self.shortcut_x = self.PADDING + labels + self.GAP
        width = max(self.PADDING + self.title.get_width(), self.shortcut_x + shortcuts)
        self.line_height = font.get_linesize() + self.PADDING
        size = width + self.PADDING, (len(self.items) + 1) * self.line_height
        self.rect = pg.Rect(pos, size).clamp(bounds)

    def row(self, item: int) -> pg.Rect:
        """Return the rectangle of the given menu item, where -1 is the title."""
        top = self.rect.top + (item + 1) * self.line_height
        return pg.Rect(self.rect.left, top, self.rect.width, self.line_height)

    def choice(self, event: pg.event.Event) -> tuple[int, int] | None:
        """Return the key and modifiers of the item chosen by the event, if any."""
        if event.type == pg.MOUSEBUTTONDOWN and event.button == pg.BUTTON_LEFT:
            if self.highlighted is not None:
                _, _, key, mod = self.items[self.highlighted]
                return key, mod
        elif event.type == pg.KEYDOWN and event.key in (pg.K_SPACE, pg.K_RETURN):
            return event.key, event.mod
        return None

    def item_at(self, point: tuple[int, int]) -> int | None:
        """Return the menu item at the given point, or None."""
        for item in range(len(self.items)):
            if self.row(item).collidepoint(point):
                return item
        return None

    def draw(self, screen: pg.Surface) -> None:
        """Draw the menu."""
        screen.fill(self.BACKGROUND, self.rect)
        screen.fill(self.TITLE_BACKGROUND, self.row(-1))
        x = self.rect.left + self.PADDING
        shortcut_x = self.rect.left + self.shortcut_x
        screen.blit(self.title, (x, self.rect.top + self.PADDING // 2))
        for item, (_, shortcut, _, _) in enumerate(self.items):
            label = self.labels[item]
            row = self.row(item)
            color = self.FOREGROUND
            if item == self.highlighted:
                screen.fill(self.HIGHLIGHT_BACKGROUND, row)
                color = self.HIGHLIGHT_FOREGROUND
            y = row.top + self.PADDING // 2
            screen.blit(self.font.render(label, antialias=True, color=color), (x, y))
            screen.blit(
                self.font.render(shortcut, antialias=True, color=color), (shortcut_x, y)
            )
