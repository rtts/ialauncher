"""The 80x25 text mode of a VGA board, with its 9x16 font.

Scenes write characters to the buffer, and the engine draws it over
every new frame: the whole 720x400 text page, scaled to the letterboxed
display. Cells that were not written are transparent.

The glyphs are those of DOSBox Staging's int10_font_16, with its
int10_font_16_alternate glyphs for 9-dot mode filled in, in code page
437 order, with one byte per row of eight pixels. The ninth column is
blank, except for the line drawing characters 0xC0-0xDF, which repeat
the eighth column so that their lines connect.
"""

from functools import lru_cache
from pathlib import Path

import pygame as pg

from ialauncher.utils import TEXT_MODE, sharp_scale, text_area

FONT = (Path(__file__).parent / "vga.f16").read_bytes()
LINE_DRAWING = range(0xC0, 0xE0)
CELL = 9, 16
PAGE = TEXT_MODE[0] * CELL[0], TEXT_MODE[1] * CELL[1]
CURSOR = 13, 2
CURSOR_COLOR = 170, 170, 170
BLINK_INTERVAL = 250

type Color = tuple[int, int, int]
type Cell = tuple[int, Color, Color]


@lru_cache(maxsize=1024)
def glyph(code: int, color: Color, background: Color) -> pg.Surface:
    """Return the 9x16 pixels of the character in code page 437."""
    pixels = bytearray()
    for byte in FONT[code * 16 : code * 16 + 16]:
        bits = f"{byte:08b}{byte & 1 if code in LINE_DRAWING else 0}"
        pixels += bytes(map(int, bits))
    image = pg.image.frombytes(bytes(pixels), CELL, "P")
    image.set_palette([background, color])
    return image.convert(32)


class Buffer:
    """The characters and the cursor on the 80x25 text page."""

    def __init__(self) -> None:
        """Start with an empty page and no cursor."""
        self.cells: list[Cell | None] = [None] * (TEXT_MODE[0] * TEXT_MODE[1])
        self.cursor: tuple[int, int] | None = None
        self.blink_start = 0
        self.drawn: tuple[object, ...] | None = None
        self.image = pg.Surface((0, 0))

    def clear(self) -> None:
        """Remove all characters and the cursor."""
        self.cells = [None] * len(self.cells)
        self.cursor = None

    def write(
        self, column: int, row: int, text: str, colors: tuple[Color, Color]
    ) -> None:
        """Write the text in (color, background) from the cell on, cut off at the edge.

        Characters that are not in code page 437 are shown as smiley faces.
        """
        if not 0 <= row < TEXT_MODE[1]:
            return
        codes = b"".join(c.encode("cp437", errors="ignore") or b"\x01" for c in text)
        for col, code in enumerate(codes, column):
            if 0 <= col < TEXT_MODE[0]:
                self.cells[row * TEXT_MODE[0] + col] = (code, *colors)

    def restart_blink(self) -> None:
        """Show the cursor right away, as after typing."""
        self.blink_start = pg.time.get_ticks()

    @property
    def blink_on(self) -> bool:
        """Whether the blinking cursor is in its visible phase."""
        return (pg.time.get_ticks() - self.blink_start) // BLINK_INTERVAL % 2 == 0

    def render(self) -> pg.Surface:
        """Return the page with its cursor, scaled to the letterboxed display."""
        size = text_area().size
        cursor = self.cursor if self.blink_on else None
        state = (tuple(self.cells), cursor, size)
        if state == self.drawn:
            return self.image
        page = pg.Surface(PAGE, pg.SRCALPHA)
        columns = TEXT_MODE[0]
        page.fblits(
            (glyph(*cell), (i % columns * CELL[0], i // columns * CELL[1]))
            for i, cell in enumerate(self.cells)
            if cell
        )
        if cursor:
            column, row = cursor
            cell = self.cells[row * columns + column]
            color = cell[1] if cell else CURSOR_COLOR
            top = row * CELL[1] + CURSOR[0]
            page.fill(color, (column * CELL[0], top, CELL[0], CURSOR[1]))
        self.drawn, self.image = state, sharp_scale(page, size)
        return self.image

    def draw(self, screen: pg.Surface) -> None:
        """Composite the text over the screen, if there is any."""
        if self.cursor is None and not any(self.cells):
            return
        image = self.render()
        screen.blit(image, text_area().topleft, special_flags=pg.BLEND_PREMULTIPLIED)


buffer = Buffer()
