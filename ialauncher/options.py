"""Default options for IA Launcher.

They can be overridden in ialauncher.ini, and with command-line arguments.
"""

from pathlib import Path

fullscreen: bool = True
slideshow: int = 5
idle: int = 60
warp: float = 1.0
density: int = 3100
mtbc: int = 60
autoplay: bool = True
muted: bool = False
dosbox_executable: str | None = None
scummvm_executable: str | None = None
qemu_executable: str | None = None
games_dir: Path | None = None
