"""The 9x16 font of the VGA BIOS.

The glyphs are those of DOSBox Staging's int10_font_16, with its
int10_font_16_alternate glyphs for 9-dot mode filled in, in code page
437 order, with one byte per row of eight pixels. The ninth column is
blank, except for the line drawing characters 0xC0-0xDF, which repeat
the eighth column so that their lines connect.
"""

from pathlib import Path

import pygame as pg

from ialauncher.utils import fill_cells

FONT = (Path(__file__).parent / "vga.f16").read_bytes()
LINE_DRAWING = range(0xC0, 0xE0)


def render(
    text: str, color: tuple[int, int, int], background: tuple[int, int, int]
) -> pg.Surface:
    """Return the text sized to cover one cell of the 80x25 text grid per character.

    Characters that are not in code page 437 are shown as smiley faces.
    """
    codes = b"".join(c.encode("cp437", errors="ignore") or b"\x01" for c in text)
    width = len(codes) * 9
    pixels = bytearray()
    for row in range(16):
        bits = ""
        for c in codes:
            byte = FONT[c * 16 + row]
            bits += f"{byte:08b}{byte & 1 if c in LINE_DRAWING else 0}"
        pixels += bytes(map(int, bits))
    image = pg.image.frombytes(bytes(pixels), (width, 16), "P")
    image.set_palette([background, color])
    return fill_cells(image, len(codes))
