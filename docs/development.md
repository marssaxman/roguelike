# Development guide

Keep game setup and play instructions in the [README](../README.md). Use this
guide for the project plan, ticket workflow, and development commands.

Start with the [game design](design.md). The first creative milestone is a
[kitchen neighborhood](castle.md#the-first-playable-neighborhood) with several
ways in, something worth stealing and someone who minds. The [graphics plan](graphics.md)
covers saves, SDL layers and larger art. The [playtest notebook](playtesting.md)
records the prototype's behavior and how to compare changes.

## Backlog

The local `tk` backlog lives in [`.tickets/`](../.tickets/). Stabilizing the
engine comes first, followed by world generation, composable inhabitants,
gameplay balance, and visual polish. Small playtests and readable
placeholder graphics support the earlier stages. Major visual work waits until
gameplay has settled. [Development priorities](design.md#development-priorities)

| Epic | Goal |
| --- | --- |
| [rog-bkka](../.tickets/rog-bkka.md) | Reproduce a run, draw the map in layers and resume safely |
| [rog-9yk9](../.tickets/rog-9yk9.md) | Generate plausible, furnished neighborhoods |
| [rog-jtnq](../.tickets/rog-jtnq.md) | Give residents jobs and offer alternatives to combat |
| [rog-b8u2](../.tickets/rog-b8u2.md) | Reach Bob, take the amulet and escape |
| [rog-hxb1](../.tickets/rog-hxb1.md) | Finish and playtest the adventure on the bundled art |
| [rog-sh8d](../.tickets/rog-sh8d.md) | Explore procedural materials and floor transitions after gameplay settles |

Epics track completion through their child tasks. Use `tk show <id>` to see
the children, `tk ready` to find available work and `tk blocked` to inspect
dependencies. Priorities suggest an order within available work. Use
`tk start <id>` and `tk close <id>` as work progresses.

```sh
tk ready -T foundation
tk show rog-9yk9
tk dep tree rog-0xo2
tk ready -T kitchen
```

## Run the development checks

Use Python 3.10 or later. The supported tcod and NumPy ranges are in
[`requirements.txt`](../requirements.txt).

Run `./develop.sh` from the repository root to install the game and development
dependencies into `venv`. It creates the environment if needed and reuses it on
later runs.

```sh
./develop.sh
./check.sh
./test.sh
```

`./check.sh` checks all Python modules under `src/` and `tests/`, plus
Python scripts at the repository root. The [mypy configuration](../mypy.ini)
requires typed signatures and explicit generic arguments, and flags unexpected
`Any` returns throughout the project. The checker uses the installed NumPy
and tcod types. It allows missing
type information from older supported Pillow releases.
[Pillow 10.3 release notes](https://pillow.readthedocs.io/en/stable/releasenotes/10.3.0.html#type-hints)

The [game clock design](game-clock.md) documents action costs, actor
readiness, ordering, floor suspension and save validation.
The [furniture movement design](furniture-movement.md) describes physical
occupancy, careful movement, recovery and reproducible manual test routes.

## Reproduce and inspect a castle

New Game prints the tower seed and records it in the message history. Seeds
are 32-bit decimal numbers from `0` through `4294967295`. To compare material
variants, launch twice with the same seed and start a new game each time.

```sh
./run.sh --seed 42 --decoration-variant 0
./run.sh --seed 42 --decoration-variant 1
```

Generator revision 9 uses 49×49 maps. The 48×48 raster inset fits a 12×12
grid of four-cell blocks, keeping upper floors supported by the floors below.
Use the same parameters in the maze demo to reproduce the game's geometry.

```sh
venv/bin/python maze_demo.py -s 42 -x 49 -y 49 --box_size 8 --stories 10
```

Use `plan_demo.py` to inspect the historical prototype plan, including room IDs, connections, landmarks, assigned uses and reserved routes. The playable game uses H2 activity distribution, which Tower Lab can inspect with --planned. Omit `--room` for a summary of every
room on that floor.

```sh
venv/bin/python plan_demo.py --seed 42 --floor 9
venv/bin/python plan_demo.py --seed 42 --floor 1 --room 14
```

### Tower Lab

The interactive debugger exercises the selected room-local furnishing
engine on measured tower floors and small development rooms. It uses
the activity vector and room seed supplied by the caller.

```sh
venv/bin/python tower_lab.py --seed 42 --floor 9 --room 1 --activities 1 .8 0 0
venv/bin/python tower_lab.py --scenario narrow --inventory-seed 29 --activities 0 1 0 0
```

See [Tower Lab](tower-lab.md) for controls, observation and replay, and
[Local furnishing](local-furnishing.md) for the technical reference and
public Python interface. [Production verification](furnishing-verification.md) and the [performance baseline](furnishing-performance.md) give commands for deterministic tower comparisons and headless benchmarks. [Project handoff](project-handoff.md) records
the next investigation.

The annotated local Git tag `local-furnishing-research` identifies the
completed experimental branch at `fe16e1e`. Historical reports, galleries,
case manifests and replay tools live in that archived checkout.

### Furnished game audit

Run `venv/bin/python -B tools/audit_game_furnishing.py` for the ten-tower generation, physical fingerprint, artwork coverage, population and ordinary connectivity audit. The [integration report](furnished-game.md) records the benchmark and playtest checks.

### Geometry audit

To audit the geometry across seeds 1–100, run
`PYTHONPATH=src venv/bin/python -m maze.audit`. Pass `--seed 42` to inspect
one tower. [Audit measurements](playtesting.md#headless-generator-audit)

The [save format and test fixtures](graphics.md#what-persists) document how to
create and resume a reproducible test run.

The [original brainstorm](archive/BRAINSTORM.md), [room measurements](archive/ROOM-SIZES.txt)
and [early to-do list](archive/TODO.txt) retain the design history.
