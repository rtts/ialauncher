"""Title screen with a dialog that asks where to store the games."""

from pathlib import Path
from typing import override

import pygame as pg

from ialauncher import options, vga
from ialauncher.bios import speaker
from ialauncher.config import default_games_dir, read_games_dir, write_games_dir
from ialauncher.engine import NextScene
from ialauncher.utils import TEXT_MODE, cell, show_error

from . import BLACK, WHITE, Scene, TitleScreen

BLUE = (0, 0, 170)
RED = (170, 0, 0)
YELLOW = (255, 255, 85)
QUESTION = (
    "Welcome to IA Launcher!",
    "",
    "In which directory would you like to store your games?",
)
CONFIRMATION = (
    ("That directory does not exist! Create it?", WHITE),
    ("", WHITE),
    ("Press 'Y' to create, 'N' to retype directory.", YELLOW),
)
PROMPT = "\x10 "
COLUMNS = 56
BLINK_INTERVAL = 250
ENTER_KEYS = {pg.K_RETURN, pg.K_KP_ENTER}


class Install(TitleScreen):
    """Ask where to store the games, in front of the title screen with progress bar."""

    def __init__(self, then: Scene) -> None:
        """Prefill the saved or default directory and put the cursor at the end."""
        self.then = then
        self.games_dir = read_games_dir()
        self.text = str(self.games_dir or default_games_dir())
        self.cursor = len(self.text)
        self.offset = 0
        self.blink_start = 0
        self.confirming = False
        super().__init__()

    @override
    def start(self) -> NextScene:
        """Continue right away if the games directory is saved and exists, or bleep."""
        if self.games_dir and self.games_dir.is_dir():
            options.games_dir = self.games_dir
            return self.then
        speaker.bleep()
        return None

    @override
    def update(self) -> NextScene:
        """Draw the title screen with an empty progress bar, and the dialog on top."""
        self.draw_progress(0)
        return None

    @override
    def overlay_state(self) -> object:
        """Return the text, cursor, mode, and whether the cursor blinks on."""
        blink = (pg.time.get_ticks() - self.blink_start) // BLINK_INTERVAL % 2
        return self.text, self.cursor, self.confirming, blink

    @override
    def draw_overlay(self) -> None:
        """Draw the confirmation, or else the dialog."""
        if self.confirming:
            self.draw_confirmation()
        else:
            self.draw_dialog()

    @override
    def handle(self, event: pg.event.Event) -> NextScene:
        """Edit the directory, save it on Enter, and quit on Escape.

        If the directory doesn't exist, ask first whether to create it.
        """
        if event.type != pg.KEYDOWN:
            return None
        self.blink_start = pg.time.get_ticks()
        if event.key == pg.K_ESCAPE:
            return False
        if self.confirming:
            return self.confirm(event)
        if event.key in ENTER_KEYS:
            return self.enter()
        self.edit(event)
        return None

    def enter(self) -> NextScene:
        """Save an existing directory, or ask whether to create it, unless blank."""
        if not self.text.strip():
            return None
        if self.chosen_dir().is_dir():
            return self.save()
        self.confirming = True
        speaker.bloop()
        return None

    def confirm(self, event: pg.event.Event) -> NextScene:
        """Create the directory with Y, or go back to typing it with N."""
        if event.key == pg.K_y:
            speaker.bleep()
            return self.save()
        if event.key == pg.K_n:
            self.confirming = False
            speaker.bleep()
        return None

    def chosen_dir(self) -> Path:
        """Return the typed directory as an absolute path."""
        return Path(self.text).expanduser().absolute()

    def edit(self, event: pg.event.Event) -> None:
        """Move the cursor, delete a character, or type one."""
        text, cursor = self.text, self.cursor
        if event.key == pg.K_BACKSPACE and cursor:
            self.text = text[: cursor - 1] + text[cursor:]
            self.cursor -= 1
        elif event.key == pg.K_DELETE:
            self.text = text[:cursor] + text[cursor + 1 :]
        elif event.key == pg.K_LEFT:
            self.cursor = max(0, cursor - 1)
        elif event.key == pg.K_RIGHT:
            self.cursor = min(len(text), cursor + 1)
        elif event.key == pg.K_HOME:
            self.cursor = 0
        elif event.key == pg.K_END:
            self.cursor = len(text)
        elif event.unicode and event.unicode.isprintable():
            self.text = text[:cursor] + event.unicode + text[cursor:]
            self.cursor += len(event.unicode)

    def save(self) -> NextScene:
        """Create the directory and save it, then continue, or show why that failed."""
        games_dir = self.chosen_dir()
        try:
            games_dir.mkdir(parents=True, exist_ok=True)
            write_games_dir(games_dir)
        except OSError as e:
            show_error(f"Could not save {games_dir}\n\n{e}")
            self.confirming = False
            return None
        options.games_dir = games_dir
        return self.then

    def draw_dialog(self) -> None:
        """Draw the question and the directory, with a blinking cursor."""
        lines = [(line, WHITE) for line in QUESTION]
        lines += [("", WHITE), (PROMPT + self.visible_text(), WHITE)]
        left, top = draw_box(self.screen, lines, BLUE, COLUMNS)
        if (pg.time.get_ticks() - self.blink_start) // BLINK_INTERVAL % 2 == 0:
            column = len(PROMPT) + self.cursor - self.offset
            rect = cell(left + column, top + len(lines) - 1)
            height = rect.height // 8
            cursor = pg.Rect(
                rect.left, rect.bottom - 3 * height // 2, rect.width, height
            )
            self.screen.fill(WHITE, cursor)

    def draw_confirmation(self) -> None:
        """Ask whether to create the directory."""
        columns = max(len(line) for line, _ in CONFIRMATION)
        draw_box(self.screen, list(CONFIRMATION), RED, columns, centered=True)

    def visible_text(self) -> str:
        """Return the part of the directory that fits, scrolled to show the cursor."""
        width = COLUMNS - len(PROMPT) - 1
        self.offset = min(self.offset, self.cursor)
        self.offset = max(self.offset, self.cursor - width)
        return self.text[self.offset : self.offset + width + 1]


def draw_box(
    screen: pg.Surface,
    lines: list[tuple[str, tuple[int, int, int]]],
    background: tuple[int, int, int],
    columns: int,
    *,
    centered: bool = False,
) -> tuple[int, int]:
    """Draw colored lines in a box with a shadow, and return the text's cell."""
    width, height = columns + 4, len(lines) + 2
    left, top = (TEXT_MODE[0] - width) // 2, (TEXT_MODE[1] - height) // 2
    shadow = vga.render(" " * width, BLACK, BLACK)
    screen.blit(shadow, cell(left + 2, top + height))
    for row in range(top + 1, top + height):
        screen.blit(vga.render("  ", BLACK, BLACK), cell(left + width, row))
    border = "═" * (width - 2)
    screen.blit(vga.render(f"╔{border}╗", WHITE, background), cell(left, top))
    for row, (line, color) in enumerate(lines, top + 1):
        text = line.center(columns) if centered else line.ljust(columns)
        screen.blit(vga.render("║ ", WHITE, background), cell(left, row))
        screen.blit(vga.render(text, color, background), cell(left + 2, row))
        screen.blit(vga.render(" ║", WHITE, background), cell(left + width - 2, row))
    bottom = top + height - 1
    screen.blit(vga.render(f"╚{border}╝", WHITE, background), cell(left, bottom))
    return left + 2, top + 1
