"""Command-line entry point of IA Launcher."""

import argparse
import contextlib
import io
import sys
import traceback
from pathlib import Path

import games
from ialauncher import options
from ialauncher.cache import write_cache
from ialauncher.cleanup import cleanup
from ialauncher.config import read_games_dir, read_options, write_option
from ialauncher.emulator import has_opengl
from ialauncher.engine import run
from ialauncher.game import Game
from ialauncher.gamelist import gamelist
from ialauncher.scenes.loading import Loading
from ialauncher.utils import show_error

BUG_REPORT = """\
Congratulations! You have found a bug in IA Launcher!
The following wasn't supposed to happen:

{}
If you're feeling adventurous, you are welcome to report this bug.
Otherwise, please continue as if nothing happened :-)"""


def main() -> None:
    """Start IA Launcher, and show any unexpected error as a bug."""
    try:
        launch()
    except Exception:  # noqa: BLE001
        show_error(BUG_REPORT.format(traceback.format_exc()))
        sys.exit(1)


def launch() -> None:
    """Parse the command-line arguments and start IA Launcher."""
    parser = argparse.ArgumentParser(description="The greatest games launcher ever")
    parser.add_argument(
        "--slideshow",
        type=int,
        metavar="N",
        help="Advance the slideshow every N seconds "
        f"(default {options.slideshow}, 0 to disable)",
    )
    parser.add_argument(
        "--idle",
        type=int,
        metavar="N",
        help="Start the screensaver after N seconds "
        f"(default {options.idle}, 0 to disable)",
    )
    parser.add_argument(
        "--warp",
        type=float,
        metavar="N",
        help=f"Warp (default {options.warp:.1f})",
    )
    parser.add_argument(
        "--density",
        type=int,
        metavar="N",
        help=f"Density (default {options.density})",
    )
    parser.add_argument(
        "--mtbc",
        type=int,
        metavar="N",
        help="Mean time between collisions in seconds "
        f"(default {options.mtbc}, 0 to disable)",
    )
    parser.add_argument(
        "--autoplay",
        action=argparse.BooleanOptionalAction,
        help="Autoplay games in the slideshow and screensaver (enabled by default)",
    )
    parser.add_argument(
        "--muted",
        action=argparse.BooleanOptionalAction,
        help="Don't make a sound",
    )
    parser.add_argument(
        "--fullscreen",
        action=argparse.BooleanOptionalAction,
        help="Start in fullscreen mode (default) or in a window",
    )
    parser.add_argument(
        "--dosbox",
        metavar="FILE",
        help="Use this DOSBox executable",
    )
    parser.add_argument(
        "--scummvm",
        metavar="FILE",
        help="Use this ScummVM executable",
    )
    parser.add_argument(
        "--qemu",
        metavar="FILE",
        help="Use this QEMU executable",
    )
    parser.add_argument(
        "--slurp",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--build-cache",
        action="store_true",
        help="Build metadata cache (for faster startup!)",
    )
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    use_config(parser)
    args = parser.parse_args()

    if args.build_cache:
        build_cache()
        return

    if args.cleanup:
        games_dir = read_games_dir()
        if games_dir is None:
            sys.exit("Error: no games directory configured.")
        cleanup(games_dir)
        return

    set_options(args)
    if args.slurp:
        options.games_dir = read_games_dir()
        if options.games_dir is None or not options.games_dir.is_dir():
            sys.exit("Error: no games directory configured.")
    has_opengl()
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")
    try:
        run(
            Loading(slurp=args.slurp),
            title="IA Launcher",
            fullscreen=options.fullscreen,
        )
    finally:
        gamelist.stop_loading()
        gamelist.stop_watching()
    if options.games_dir and not args.slurp:
        save_state()


def build_cache() -> None:
    """Write the metadata and title screens of all games to a single file."""
    games_dir = Path(games.__file__).parent
    paths = [ini.parent for ini in sorted(games_dir.glob("*/metadata.ini"))]
    write_cache(games_dir, [Game(path) for path in paths])
    print("Done!")


def save_state() -> None:
    """Save the current game, if possible, for the next startup."""
    gamelist.clear_filter()
    if game := gamelist.get_current_game():
        with contextlib.suppress(OSError):
            write_option("current_game", game.identifier)


def use_config(parser: argparse.ArgumentParser) -> None:
    """Default the command-line arguments to the options in ialauncher.ini."""
    try:
        parser.set_defaults(**read_options())
    except ValueError as e:
        show_error(str(e))
        sys.exit(1)


def set_options(args: argparse.Namespace) -> None:  # noqa: C901
    """Override the default options with the command-line arguments."""
    if args.fullscreen is not None:
        options.fullscreen = args.fullscreen
    if args.slideshow is not None:
        options.slideshow = args.slideshow
    if args.idle is not None:
        options.idle = args.idle
    if args.warp is not None:
        options.warp = max(0, args.warp)
    if args.density is not None:
        options.density = max(0, args.density)
    if args.mtbc is not None:
        options.mtbc = max(0, args.mtbc)
    if args.autoplay is not None:
        options.autoplay = args.autoplay
    if args.muted is not None:
        options.muted = args.muted
    if args.dosbox is not None:
        options.dosbox_executable = args.dosbox
    if args.scummvm is not None:
        options.scummvm_executable = args.scummvm
    if args.qemu is not None:
        options.qemu_executable = args.qemu


if __name__ == "__main__":
    main()
