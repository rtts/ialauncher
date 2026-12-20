"""The user's configuration in ialauncher.ini."""

from ialauncher import config
from ialauncher.tests.support import HeadlessTestCase


class TestConfig(HeadlessTestCase):
    """ialauncher.ini."""

    def test_malformed(self) -> None:
        """A malformed ialauncher.ini is invalid, not a bug."""
        config.config_file().write_text("autoplay = yes\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "^Invalid "):
            config.read_options()

    def test_invalid_value(self) -> None:
        """An option of the wrong type is invalid, not a bug."""
        config.config_file().write_text("[ialauncher]\nidle = soon\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "^Invalid idle "):
            config.read_options()
