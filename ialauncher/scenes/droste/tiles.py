"""Common logic for drawing title screens made of title screens."""

import math
import time
from collections import OrderedDict
from collections.abc import Iterator
from functools import lru_cache

import pygame as pg

from ialauncher.cga import cga
from ialauncher.game import Game
from ialauncher.scenes.droste.library import title
from ialauncher.utils import sharp_scale

type Point = tuple[float, float]

BUDGET = 0.004
CACHE_SIZE = 8192
CACHE_LARGEST = 64 * 64
MISSING = object()


def run(job: Iterator[None], deadline: float) -> bool:
    """Run the job until it's done or the deadline passes, and return whether done."""
    return all(time.perf_counter() < deadline for _ in job)


class Thumbnails:
    """Small scaled thumbnails that were used recently, the oldest forgotten first."""

    def __init__(self) -> None:
        """Start empty."""
        self.images: OrderedDict[tuple[object, ...], pg.Surface | None] = OrderedDict()

    def get(self, key: tuple[Game, tuple[int, int]], default: object) -> object:
        """Return the thumbnail, made the most recent, or the default if not kept."""
        full = *key, cga.palette
        image = self.images.get(full, default)
        if image is not default:
            self.images.move_to_end(full)
        return image

    def __setitem__(
        self, key: tuple[Game, tuple[int, int]], image: pg.Surface | None
    ) -> None:
        """Keep the thumbnail if it's small, and forget the oldest if too many."""
        width, height = key[1]
        if width * height > CACHE_LARGEST:
            return
        self.images[*key, cga.palette] = image
        if len(self.images) > CACHE_SIZE:
            self.images.popitem(last=False)


recent = Thumbnails()


class Tiled:
    """A title screen whose pixels are title screens."""

    size: tuple[int, int]
    tiles: list[Game]

    def draw_tiles(
        self,
        target: pg.Surface,
        rect: pg.Rect,
        origin: Point,
        scale: Point,
        scaled: dict[tuple[Game, tuple[int, int]], pg.Surface | None]
        | Thumbnails
        | None = None,
    ) -> None:
        """Draw the pixels' title screens in the rect, via a canvas for fast frees."""
        width, height = self.size
        xs = edges(origin[0], scale[0], rect.left, rect.right, width)
        ys = edges(origin[1], scale[1], rect.top, rect.bottom, height)
        scaled = recent if scaled is None else scaled
        get, tiles, largest = scaled.get, self.tiles, rect.width // 4
        canvas = pg.Surface(rect.size)
        x, y = rect.topleft
        blits = []
        append = blits.append
        for v, top, bottom in ys:
            row, tall = v * width, bottom - top
            for u, left, right in xs:
                game, wide = tiles[row + u], right - left
                if wide > largest:
                    box = pg.Rect(left - x, top - y, wide, tall)
                    draw_part(canvas, title(game), box, canvas.get_rect())
                    continue
                key = game, (wide, tall)
                image = get(key, MISSING)
                if image is MISSING:
                    image = scaled[key] = thumbnail(game, key[1])
                if image:
                    append((image, (left - x, top - y)))
        canvas.fblits(blits)
        target.blit(canvas, rect)


@lru_cache(maxsize=16)
def edges(
    origin: float, scale: float, start: int, end: int, length: int
) -> tuple[tuple[int, int, int], ...]:
    """Return each visible pixel along an axis, with its screen edges."""
    first = max(0, math.floor((start - origin) / scale))
    last = min(length, math.ceil((end - origin) / scale))
    positions = [round(origin + i * scale) for i in range(first, last + 1)]
    return tuple(
        (i, positions[n], positions[n + 1])
        for n, i in enumerate(range(first, last))
        if positions[n + 1] > positions[n]
    )


def draw_part(
    target: pg.Surface, image: pg.Surface, box: pg.Rect, visible: pg.Rect
) -> None:
    """Draw the image scaled to the box, but only the part that's visible."""
    visible = box.clip(visible)
    if not visible:
        return
    width, height = image.get_size()
    left = min(width - 1, (visible.left - box.left) * width // box.width)
    top = min(height - 1, (visible.top - box.top) * height // box.height)
    right = -(-(visible.right - box.left) * width // box.width)
    bottom = -(-(visible.bottom - box.top) * height // box.height)
    right, bottom = max(left + 1, min(width, right)), max(top + 1, min(height, bottom))
    part = image.subsurface(left, top, right - left, bottom - top)
    x, y = box.left + left * box.width // width, box.top + top * box.height // height
    size = (
        max(1, box.left + right * box.width // width - x),
        max(1, box.top + bottom * box.height // height - y),
    )
    target.blit(sharp_scale(cga.apply(part), size), (x, y))


def thumbnail(game: Game, size: tuple[int, int]) -> pg.Surface | None:
    """Return the game's title screen at the given size, if loaded yet."""
    image = game.get_titlescreen(size)
    return None if image is None else sharp_scale(cga.apply(image), size)
