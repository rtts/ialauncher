"""Emulator: finding DOSBox and its configuration directory."""

import subprocess
from pathlib import Path
from unittest import TestCase, mock

from ialauncher import emulator, options
from ialauncher.emulator import EmulatorError


class TestDOSBox(TestCase):
    """Checking DOSBox, without running it."""

    def setUp(self) -> None:
        """Forget the last check, and fake the processes."""
        emulator.get_dosbox.cache_clear()
        self.addCleanup(emulator.get_dosbox.cache_clear)
        self.enterContext(mock.patch.object(options, "dosbox_executable", None))
        self.process = self.enterContext(mock.patch.object(subprocess, "run"))
        self.process.return_value.stdout = "/config/dosbox-staging.conf\n"

    def arguments(self) -> list[str]:
        """Return the last argument of each process."""
        return [call.args[0][-1] for call in self.process.call_args_list]

    def test_found(self) -> None:
        """DOSBox runs once for its version, and once for its configuration."""
        for _ in range(2):
            self.assertEqual(emulator.get_dosbox_command(), ["dosbox"])
            self.assertEqual(emulator.get_dosbox_config_dir(), Path("/config"))
        self.assertEqual(self.arguments(), ["--version", "--printconf"])

    def test_timeout(self) -> None:
        """A timeout of either is an error."""
        timeout = subprocess.TimeoutExpired("dosbox", emulator.TIMEOUT)
        for argument in ("--version", "--printconf"):
            with self.subTest(argument):

                def run(
                    command: list[str], *, slow: str = argument, **_: object
                ) -> mock.Mock:
                    if command[-1] == slow:
                        raise timeout
                    return mock.Mock(stdout="")

                emulator.get_dosbox.cache_clear()
                self.process.reset_mock()
                self.process.side_effect = run
                with self.assertRaisesRegex(EmulatorError, "DOSBox could not be found"):
                    emulator.get_dosbox_command()
