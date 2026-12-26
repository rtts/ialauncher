"""Tests for IA Launcher, run with `python -m unittest`.

The environment is set up here, before any test module imports pygame,
and all network access is blocked, in every thread, until Python exits.
"""

import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"  # But the sound is real, to hear it
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

NETWORK_EVENTS = {
    "socket.connect",
    "socket.getaddrinfo",
    "socket.gethostbyaddr",
    "socket.gethostbyname",
    "socket.sendmsg",
    "socket.sendto",
}


def block_network(event: str, args: tuple[object, ...]) -> None:
    """Raise an error for anything that would use the network."""
    if event in NETWORK_EVENTS:
        msg = f"Tests can't use the network: {event} {args}"
        raise ConnectionRefusedError(msg)


sys.addaudithook(block_network)
