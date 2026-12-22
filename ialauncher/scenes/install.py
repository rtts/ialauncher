"""Title screen with a dialog that asks where to store the games."""

from pathlib import Path
from typing import override

import pygame as pg

from ialauncher import audio, options, vga
from ialauncher.bios import speaker
from ialauncher.config import default_games_dir, read_games_dir, write_games_dir
from ialauncher.engine import NextScene
from ialauncher.gamelist import gamelist
from ialauncher.scenes import WHITE, Scene, TitleScreen, popup
from ialauncher.utils import show_error

BLUE = (0, 0, 170)
RED = (170, 0, 0)
YELLOW = (255, 255, 85)
WELCOME = """\
Welcome to the greatest games launcher ever!

If you leave IA Launcher running as a screensaver,
it will slowly download {count:,} MS-DOS games from
the Internet Archive and play them on its own. The
amount of game data will asymptotically approach a
total of about {size:,} GB.

Where would you like to store the games?"""
CONFIRMATION = """\
That directory does not exist! Create it?

Press 'Y' to create, 'N' to retype directory."""
PROMPT = "\x10 "
COLUMNS = 50
ENTER_KEYS = {pg.K_RETURN, pg.K_KP_ENTER}


def keys_in_yellow(text: str) -> list[tuple[str, tuple[int, int, int]]]:
    """Split the text into white lines, with the keys to press in yellow last."""
    *lines, keys = text.splitlines()
    return [*((line, WHITE) for line in lines), (keys, YELLOW)]


class Install(TitleScreen):
    """On first run, display a welcome message and ask where to store the games."""

    def __init__(self, then: Scene, *, first_run: Scene) -> None:
        """Prefill the saved or default directory and put the cursor at the end."""
        self.then = then
        self.first_run = first_run
        self.games_dir = read_games_dir()
        self.text = str(self.games_dir or default_games_dir())
        self.cursor = len(self.text)
        self.offset = 0
        self.confirming = False
        super().__init__()

    @override
    def start(self) -> NextScene:
        """Continue right away if the games directory is saved and exists, or bleep."""
        if self.games_dir and self.games_dir.is_dir():
            options.games_dir = self.games_dir
            return self.then
        audio.keep_open()
        speaker.bleep()
        return None

    @override
    def update(self) -> NextScene:
        """Open audio device and draw the title screen with a full progress bar."""
        audio.keep_open()
        self.draw_progress(1)
        return None

    @override
    def overlay_state(self) -> object:
        """Return the text, cursor, mode, and whether the cursor blinks on."""
        return self.text, self.cursor, self.confirming, vga.buffer.blink_on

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
        vga.buffer.restart_blink()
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
        """Save the directory, creating it, and start the first run, or show why not."""
        games_dir = self.chosen_dir()
        try:
            games_dir.mkdir(parents=True, exist_ok=True)
            write_games_dir(games_dir)
        except OSError as e:
            show_error(f"Could not save {games_dir}\n\n{e}")
            self.confirming = False
            return None
        options.games_dir = games_dir
        return self.first_run

    def draw_dialog(self) -> None:
        """Draw the welcome popup with a blinking cursor."""
        games = gamelist.all_games
        size = round(sum(game.size or 0 for game in games) / 1e9)
        welcome = WELCOME.format(count=len(games), size=size)
        lines = [(line, WHITE) for line in welcome.splitlines()]
        lines += [("", WHITE), (PROMPT + self.visible_text(), WHITE)]
        left, top = popup(lines, (WHITE, BLUE), COLUMNS)
        column = len(PROMPT) + self.cursor - self.offset
        vga.buffer.cursor = left + column, top + len(lines) - 1

    def draw_confirmation(self) -> None:
        """Ask whether to create the directory."""
        lines = keys_in_yellow(CONFIRMATION)
        columns = max(len(line) for line, _ in lines)
        lines = [(line.center(columns), color) for line, color in lines]
        popup(lines, (WHITE, RED), columns)

    def visible_text(self) -> str:
        """Return the part of the directory that fits, scrolled to show the cursor."""
        width = COLUMNS - len(PROMPT) - 1
        self.offset = min(self.offset, self.cursor)
        self.offset = max(self.offset, self.cursor - width)
        return self.text[self.offset : self.offset + width + 1]
