> Hurrah, [version 3 has arrived](https://github.com/rtts/ialauncher/releases/tag/3.0.0)!
> In an [actual spaceship](https://github.com/rtts/ialauncher/blob/3.0.0/ialauncher/scenes/__init__.py#L96-L151)!<br>
> It's pretty much perfect now, so expect only small tweaks and the
> occasional bug fix from here on out.<br>
> See you in decades!


IA Launcher
===========

***The greatest games launcher ever***

IA Launcher lets you browse and play a carefully curated collection of
[3000 MS-DOS games](https://ialauncher.created.today/games.htm). It
comes with custom start commands, patches that make games play
themselves, and even some fixes for
[decades-old bugs](https://github.com/rtts/ialauncher/commit/c3d8c07f51396815875fbe35a68952056e104510)!

It doubles as a screensaver that downloads and plays games for
[up to 1 hour](https://github.com/rtts/ialauncher/blob/main/games/Skunny%20Kart/metadata.ini#L15)
each, slowly accumulating the entire collection (140 GB) over several
months. Even so, this consumes the Internet Archive's precious
resources, so please consider donating at https://archive.org/donate


Installation
------------

### GNU/Linux

First, install the following dependencies.

- [Python](https://www.python.org/) version 3.12 or higher.
- [DOSBox Staging](https://www.dosbox-staging.org/) version 0.83.0 or higher.

Then, run:

    pip install ialauncher

### Windows

Download and run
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
