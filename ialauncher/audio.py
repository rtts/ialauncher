"""Keep the audio device open only while sound plays."""

from collections.abc import Generator
from contextlib import contextmanager
from threading import Lock

import pygame as pg

IDLE_CHECK = pg.event.custom_type()
IDLE_INTERVAL = 1000  # milliseconds
lock = Lock()
state = {"idle": False}


@contextmanager
def opened() -> Generator[tuple[int, int, int] | None]:
    """Open the audio device if needed, and hold it open while in the context."""
    with lock:
        state["idle"] = False
        if not pg.mixer.get_init():
            try:
                pg.mixer.init()
            except pg.error:
                yield None
                return
            pg.time.set_timer(IDLE_CHECK, IDLE_INTERVAL)
        yield pg.mixer.get_init()


def keep_open() -> None:
    """Open the audio device if needed, and keep it open until two idle checks."""
    with opened():
        pass


def close_if_idle() -> None:
    """Close the audio device when it was idle at two checks in a row."""
    with lock:
        if not pg.mixer.get_init():
            pg.time.set_timer(IDLE_CHECK, 0)
        elif pg.mixer.get_busy():
            state["idle"] = False
        elif state["idle"]:
            pg.mixer.quit()
            pg.time.set_timer(IDLE_CHECK, 0)
        else:
            state["idle"] = True
