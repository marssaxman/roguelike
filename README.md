# Bob's Insanity

Climb a ten-story castle, steal the magical amulet that represents Bob's life
savings, and escape through the front door. Bob has already asked you to leave.

Malcolm and Mars started this game with the [Python roguelike tutorial](http://rogueliketutorials.com/tutorials/tcod/v2/).
The current prototype generates the whole pyramid up front. Travel works in
both directions. The rooms, residents, rendering and finale described below
are the development plan.

## Pick up development

Start with the [game design](docs/design.md). The first creative milestone
is a [kitchen neighborhood](docs/castle.md#the-first-playable-neighborhood)
with several ways in, something worth stealing and someone who minds.
The [graphics plan](docs/graphics.md) covers saves, SDL layers and larger
art. The [playtest notebook](docs/playtesting.md) records what the original
prototype does and how to compare changes.

The `tk` backlog lives in [`.tickets/`](.tickets/). Run these from the project root.

```sh
tk ready -T start
tk show rog-zxgs
tk show rog-9yk9
tk dep tree rog-0xo2
tk ready -T kitchen
```

| Epic | Goal |
| --- | --- |
| [rog-bkka](.tickets/rog-bkka.md) | Reproduce a run, draw the map in layers and resume safely |
| [rog-9yk9](.tickets/rog-9yk9.md) | Generate plausible, furnished neighborhoods |
| [rog-jtnq](.tickets/rog-jtnq.md) | Give residents jobs and offer alternatives to combat |
| [rog-b8u2](.tickets/rog-b8u2.md) | Reach Bob, take the amulet and escape |
| [rog-hxb1](.tickets/rog-hxb1.md) | Finish and playtest the adventure on the bundled art |
| [rog-sh8d](.tickets/rog-sh8d.md) | Evaluate optional custom art after the game settles |

Epics track completion through their child tasks. Use `tk show <id>` to see
the children, `tk ready` to find available work and `tk blocked` to inspect
dependencies. Priorities suggest an order within available work. Use
`tk start <id>` and `tk close <id>` as work progresses.

### Run the type checker

Use Python 3.10 or later. The supported tcod and NumPy ranges are in
[`requirements.txt`](requirements.txt).

Run `./develop.sh` to install the game and development dependencies into
`venv`. It creates the environment if needed and reuses it on later runs.

```sh
./develop.sh
./check.sh
```

`./check.sh` checks all Python modules under `src/` and `tests/`, plus the
standalone `maze_demo.py`. It checks function bodies even where signatures
are still untyped. The core modules named in [mypy.ini](mypy.ini) also
require typed signatures and explicit generic arguments, and flag unexpected
`Any` returns.
The checker uses the installed NumPy and tcod types. It allows missing type
information from older supported Pillow releases.
[Pillow 10.3 release notes](https://pillow.readthedocs.io/en/stable/releasenotes/10.3.0.html#type-hints)

## See the current castle

With the project's Python environment installed, run `./run.sh` from the
repository root. Use **N** to see the castle for a new game, then **Enter**
to go inside or **Esc** to return to the menu. **F11** toggles fullscreen.
Run `./run.sh --sdl-map` to play with the layered SDL map renderer.
Use arrows or the number pad to move,
**Z** to pick up, **E** for inventory, **A** to use or equip, **D** to drop,
**/** to look, **V** for history and **.** to wait. Walk into stairs and the
outside door to use them. **Q** saves an active run and quits. Press **C**
at the main menu to resume it. [Save format and test fixtures](docs/graphics.md#what-persists)

New Game prints the tower seed and records it in the message history.
Seeds are 32-bit decimal numbers from `0` through `4294967295`.
Pass `--seed` to play the same starting tower again.
For development comparisons, launch twice with the same seed and different
decoration variants, then start a new game each time.

```sh
./run.sh --sdl-map --seed 42 --decoration-variant 0
./run.sh --sdl-map --seed 42 --decoration-variant 1
```

The maze demo shows the same geometry with corresponding tower parameters.

```sh
venv/bin/python maze_demo.py -s 42 -x 50 -y 50 --box_size 8 --stories 10
```

To audit the geometry across seeds 1–100, run
`PYTHONPATH=src venv/bin/python -m maze.audit`. Pass `--seed 42` to inspect
one tower. [Audit measurements](docs/playtesting.md#headless-generator-audit)

The [original brainstorm](docs/archive/BRAINSTORM.md), [room measurements](docs/archive/ROOM-SIZES.txt)
and [early to-do list](docs/archive/TODO.txt) retain the design history.

The DawnLike tiles are by DragonDePlatino, using DawnBringer's palette, and are
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

