"""Network: tests can't use it."""

import socket
from threading import Thread
from unittest import TestCase
from urllib import request
from urllib.error import URLError


class TestNetwork(TestCase):
    """Blocking the network."""

    def test_blocked(self) -> None:
        """Neither names nor addresses can be reached."""
        for url in ("https://splendor.wtf/", "http://127.0.0.1:9/"):
            with (
                self.subTest(url),
                self.assertRaisesRegex(URLError, "Tests can't use the network"),
            ):
                request.urlopen(url, timeout=1)  # noqa: S310

    def test_blocked_in_threads(self) -> None:
        """Other threads can't use it either."""
        errors: list[Exception] = []

        def connect() -> None:
            try:
                socket.create_connection(("127.0.0.1", 9), timeout=1)
            except OSError as e:
                errors.append(e)

        thread = Thread(target=connect)
        thread.start()
        thread.join()
        self.assertRegex(str(errors), "Tests can't use the network")
