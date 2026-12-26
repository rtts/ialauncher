IA Launcher
===========

***The games launcher I
[promised](https://github.com/rtts/ialauncher/blob/main/ialauncher/scenes/__init__.py#L99-L153)
my nine-year-old self.***

IA Launcher lets you browse and play a carefully curated collection of
[3000 MS-DOS games](https://ialauncher.created.today/games.htm). It
comes with custom start commands for each game, patches to skip the
copy protection, and even some fixes for
[decades-old bugs](https://github.com/rtts/ialauncher/commit/c3d8c07f51396815875fbe35a68952056e104510)!

If you stay absolutely still, it turns into a screensaver that
downloads and plays random games for up to
[1 hour](https://github.com/rtts/ialauncher/blob/main/games/Skunny%20Kart/metadata.ini#L15)
each, slowly accumulating the entire collection (140 GB). This takes
months, but still consumes the Internet Archive's precious resources,
so please consider donating at https://archive.org/donate

![Screenshot of IA Launcher](https://ialauncher.created.today/imgur.jpg)


Installation
------------

### GNU/Linux

First, install the following dependencies.

- [Python](https://www.python.org/) version 3.12 or higher.
- [Pygame CE](https://pyga.me/) version 2.5.8 or higher.
- [DOSBox Staging](https://www.dosbox-staging.org/) version 0.83.0 or higher.

Then, clone this repository and run:

    python3 -m ialauncher

(The [version on PyPI](https://pypi.org/project/ialauncher/) is
outdated, so don't use it until it's been brought up-to-date again.)

### Windows

Simply download and run
[ialauncher-3.0.0-amd64.msi](https://rtts.eu/ialauncher-3.0.0-amd64.msi).

Windows itself is also [included](https://github.com/rtts/win311) as a
playable game.


Usage
-----

- Arrow keys: navigate
- Minus: zoom out
- Plus: zoom in
- Enter: play game
- Space: autoplay game
- Ctrl-F9: quit DOSBox
- A-Z: start filtering
- Backspace: clear the filter
- Tab: toggle favorites
- Esc: toggle screensaver
- Ctrl-Q: quit
