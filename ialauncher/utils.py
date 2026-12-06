"""Helper functions."""

import math
import ssl
from typing import TYPE_CHECKING

import pygame as pg

from ialauncher.emulator import EmulatorError

if TYPE_CHECKING:
    from ialauncher.game import Game

GRID_MARGIN = 1 / 60
ASPECT_RATIO = 4 / 3
TEXT_MODE = 80, 25


def grid_margin(cell_width: int) -> int:
    """Return the minimum gap between tiles, in proportion to the cells."""
    return max(1, round(GRID_MARGIN * cell_width))


def letterbox(rect: pg.Rect) -> pg.Rect:
    """Return the largest 4:3 rect centered within the rect."""
    width = min(rect.width, round(rect.height * ASPECT_RATIO))
    height = min(rect.height, round(rect.width / ASPECT_RATIO))
    letterboxed = pg.Rect(0, 0, width, height)
    letterboxed.center = rect.center
    return letterboxed


def text_area() -> pg.Rect:
    """Return the letterboxed area of the display that holds the 80x25 text grid."""
    return letterbox(pg.Rect((0, 0), pg.display.get_window_size()))


def cell(column: int, row: int) -> pg.Rect:
    """Return the cell of the 80x25 text grid on the letterboxed display."""
    area = text_area()
    left = area.left + round(column * area.width / TEXT_MODE[0])
    top = area.top + round(row * area.height / TEXT_MODE[1])
    right = area.left + round((column + 1) * area.width / TEXT_MODE[0])
    bottom = area.top + round((row + 1) * area.height / TEXT_MODE[1])
    return pg.Rect(left, top, right - left, bottom - top)


def fill_cells(image: pg.Surface, columns: int) -> pg.Surface:
    """Return the image scaled to cover a row of columns cells, without gaps."""
    area = text_area()
    size = (
        math.ceil(columns * area.width / TEXT_MODE[0]),
        math.ceil(area.height / TEXT_MODE[1]),
    )
    return sharp_scale(image, size)


def sharp_scale(image: pg.Surface, size: tuple[int, int]) -> pg.Surface:
    """Emulate DOSBox Staging's "sharp" shader.

    Scale up by the largest integer factor with nearest neighbor, then
    smoothly scale to final size.
    """
    width, height = image.get_size()
    prescaled = (
        max(1, size[0] // width) * width,
        max(1, size[1] // height) * height,
    )
    image = image.convert(32)
    if prescaled != (width, height):
        image = pg.transform.scale(image, prescaled)
    if prescaled == size:
        return image
    return pg.transform.smoothscale(image, size)


def gradient(
    size: tuple[int, int], start: tuple[int, int, int], end: tuple[int, int, int]
) -> pg.Surface:
    """Return a surface filled with a horizontal gradient."""
    width, height = size
    surface = pg.Surface(size)
    for x in range(width):
        color = pg.Color(start).lerp(end, x / max(width - 1, 1))
        pg.draw.line(surface, color, (x, 0), (x, height - 1))
    return surface


def show_error(message: str) -> None:
    """Show the error to the user."""
    print(message)
    pg.display.message_box("IA Launcher", message, message_type="error")


def find_emulator(game: "Game") -> bool:
    """Return whether the game's emulator is correctly installed."""
    try:
        game.get_emulator()
    except EmulatorError as e:
        show_error(str(e).strip())
        return False
    return True


def tls_context() -> ssl.SSLContext:
    """Return a context that also accepts older root certificates.

    Since Python 3.13, strict mode rejects old roots like the Go Daddy
    Class 2 CA, which Windows installs when you visit archive.org in
    your browser.
    """
    context = ssl.create_default_context()
    context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return context
