"""The user's configuration, stored in ialauncher.ini."""

import configparser
import os
import sys
from pathlib import Path

SECTION = "ialauncher"
OPTIONS = {
    "fullscreen": "getboolean",
    "slideshow": "getint",
    "idle": "getint",
    "warp": "getfloat",
    "density": "getint",
    "mtbc": "getint",
    "autoplay": "getboolean",
    "muted": "getboolean",
    "dosbox": "get",
    "scummvm": "get",
    "qemu": "get",
}


def config_dir() -> Path:
    """Return the platform's usual place for our configuration."""
    home = Path.home()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local"
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or home / ".config"
    return Path(base) / "ialauncher"


def config_file() -> Path:
    """Return the path of ialauncher.ini."""
    return config_dir() / "ialauncher.ini"


def where_was_i_file() -> Path:
    """Return the path of where_was_i.txt, next to ialauncher.ini."""
    return config_file().parent / "where_was_i.txt"


def default_games_dir() -> Path:
    """Return the suggested games directory, in the platform's usual place for data."""
    home = Path.home()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local"
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_DATA_HOME") or home / ".local" / "share"
    return Path(base) / "ialauncher" / "games"


def read_option(name: str) -> str | None:
    """Return the value of the option in ialauncher.ini, if it's there."""
    config = configparser.ConfigParser(interpolation=None)
    config.read(config_file(), encoding="utf-8")
    return config.get(SECTION, name, fallback=None) or None


def read_games_dir() -> Path | None:
    """Return the games directory from ialauncher.ini, if it's there."""
    games_dir = read_option("games_dir")
    return Path(games_dir) if games_dir else None


def read_options() -> dict[str, bool | int | float | str]:
    """Return the command-line options set in ialauncher.ini, or raise ValueError."""
    config = configparser.ConfigParser(interpolation=None)
    try:
        config.read(config_file(), encoding="utf-8")
    except configparser.Error as e:
        msg = f"Invalid {config_file()}\n\n{e}"
        raise ValueError(msg) from e
    values = {}
    for name, getter in OPTIONS.items():
        if config.has_option(SECTION, name):
            try:
                values[name] = getattr(config, getter)(SECTION, name)
            except ValueError as e:
                msg = f"Invalid {name} in {config_file()}\n\n{e}"
                raise ValueError(msg) from e
    return values


def write_option(name: str, value: str) -> None:
    """Save the option to ialauncher.ini, keeping any other settings."""
    path = config_file()
    config = configparser.ConfigParser(interpolation=None)
    config.read(path, encoding="utf-8")
    if not config.has_section(SECTION):
        config.add_section(SECTION)
    config.set(SECTION, name, value)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        config.write(file)


def write_games_dir(games_dir: Path) -> None:
    """Save the games directory to ialauncher.ini."""
    write_option("games_dir", str(games_dir))
