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

## Reproduce and inspect a castle

New Game prints the tower seed and records it in the message history. Seeds
are 32-bit decimal numbers from `0` through `4294967295`. To compare material
variants, launch twice with the same seed and start a new game each time.

```sh
./run.sh --seed 42 --decoration-variant 0
./run.sh --seed 42 --decoration-variant 1
```

The maze demo shows the same geometry with matching tower parameters.

```sh
venv/bin/python maze_demo.py -s 42 -x 50 -y 50 --box_size 8 --stories 10
```

Use `plan_demo.py` to inspect room IDs, connections, landmarks, assigned uses
and reserved routes before furnishing. Omit `--room` for a summary of every
room on that floor.

```sh
venv/bin/python plan_demo.py --seed 42 --floor 9
venv/bin/python plan_demo.py --seed 42 --floor 1 --room 14
```

### Furnishing affinity experiment

Use the opt-in experiment to view two blind arrangements of the same floor
and inventory. The labels A and B conceal which layout uses directed
furniture affinities. The usual invocation still shows the recipe plan.

```sh
venv/bin/python plan_demo.py --seed 42 --floor 9 --experiment
venv/bin/python plan_demo.py --seed 42 --floor 1 --experiment
venv/bin/python plan_demo.py --seed 6 --floor 9 --experiment
venv/bin/python plan_demo.py --seed 42 --floor 9 --experiment --show-constraints
venv/bin/python plan_demo.py --seed 42 --floor 9 --experiment --reverse-order
```

Record your first impressions of the two maps before revealing the
condition labels. The constraints overlay shows the protected lane,
opening approaches and working faces while keeping the comparison blind.
The reverse-order option uses the same quantile for each offering identity
and reverses their order. The comparison is available on non-summit floors.

```sh
venv/bin/python plan_demo.py --seed 42 --floor 9 --experiment --reveal
venv/bin/python plan_demo.py --seed 42 --floor 9 --experiment --inspect A:3
venv/bin/python plan_demo.py --seed 42 --floor 9 --experiment --distances
```

The reveal lists the numbered offerings and skips. Inspect an offering by
map label and offering ID to see the selected and competing site weights
at the time of the draw, along with their working faces and the nearby
influences. Inspection also reveals the condition labels.

The distances option reveals the conditions and lists cardinal walking
distances between usable working faces for all offering pairs, including
omissions. It identifies declared affinities, factors that actually applied
at placement, and pairs with no affinity in either direction. Room
relationships distinguish same-room sites, connected rooms and sites
separated by walls.

### Density and spatial furnishing experiments

Supply `--density` as a fraction of interior room tiles to offer a larger
population in approximately the original six-kind proportions. Each item
occupies one tile, including passable chairs. Standard density order offers
a range, then a desk when available, and shuffles the remaining individual
offerings. Use `--order reverse` to reverse that sequence or `--order shuffled`
to shuffle the entire inventory. Omitting density reproduces the original
eleven-object inventory and order.

```sh
venv/bin/python plan_demo.py --seed 6 --floor 9 --experiment --density 0.10
venv/bin/python plan_demo.py --seed 6 --floor 9 --experiment --conditions affinity,spatial
venv/bin/python plan_demo.py --seed 6 --floor 9 --experiment --density 0.20 --conditions architecture,affinity,spatial
venv/bin/python plan_demo.py --seed 42 --floor 9 --experiment --density 0.15 --conditions architecture,affinity,spatial --order shuffled
```

The three selectable conditions share geometry, inventory, order and random
quantiles. `architecture` uses architectural preferences, `affinity` adds
the original affinities, and `spatial` also weights useful desk seating,
worktable seating and range proximity. Select any two or all three. The
ordinary map remains blind, with labels A, B and C as appropriate.

- `--stack` displays maps vertically for large floors or narrow terminals.
- `--show-constraints` marks working faces, reserved lanes and opening approaches.
- `--identify A:12,23` gives the offering ID and working face at map A's coordinates.
- `--stats` shows achieved occupancy, skips, room occupancy including empty
  rooms, reachability, generation time, useful seating and cooking relationships,
  and probability summaries when spatial opportunities are recorded.
- `--matrix` shows directional nearest working-face walking distances,
  same-room and directly connected-room counts, and authored affinity directions.
  Same-kind observations exclude the source object itself.
- `--reveal` exposes the conditions and draw outcomes. `--inspect A:3` also
  shows the weights and preferred-site probability mass before and after
  spatial weighting for offering 3. In a condition without the new spatial
  weights, the after probability describes a hypothetical distribution over
  that condition's own legal sites.

Upper floors generate quickly. At 20% on a large ground floor, a comparison
can take a few minutes. Begin with the upper-floor examples or inspect the
[recorded blind maps](furnishing-experiment-2-blind.md). The separate
[revealed report](furnishing-experiment-2-results.md) contains the measured
outcomes and replay settings.

### Tower Lab

The interactive furnishing debugger uses the existing experimental
generator and displays its exact decision fields. Launch it from the
repository root.

```sh
venv/bin/python tower_lab.py
venv/bin/python tower_lab.py --seed 6 --floor 9 --condition spatial
```

See [Tower Lab](tower-lab.md) for generation controls, playback, tile
inspection, field legends, screenshots and observation measurements.
The terminal demo remains available for reproducible comparisons.

### Rectangular furnishing experiment

The original Tower Lab controls remain the default. The rectangular
modes supply unit, prescribed, or independently sampled dimensions.
Review [blind cases](furnishing-experiment-3-blind.md) before revealing
the measured outcomes.

```sh
venv/bin/python tower_lab.py --mode prescribed --seed 6 --floor 9
venv/bin/python tower_lab.py --mode variable --seed 42 --floor 9 --density 0.20 --order largest --alignment
venv/bin/python tower_lab.py --case C-07
```

The pose menu selects an orientation or aggregates all poses at an anchor.
Aggregate probability is the sum over the globally normalized candidate
probabilities. The Preview and Seats overlays show the complete footprint
and interaction opportunities. The Probe size menu enumerates one chosen
size in the current pre-placement history, on demand. The Table edges and
Alignment toggles apply in the spatial condition. Regenerate after changing
an experimental setting. Select Reveal in a blind case when ready to examine
the history and rule settings. A prescribed per-object size list such as
`--sizes 3:2x8,6:1x6` is available for the fixed inventory, and `--room 16`
restricts the rectangular placement candidates to a measured room.

### Geometry audit

To audit the geometry across seeds 1–100, run
`PYTHONPATH=src venv/bin/python -m maze.audit`. Pass `--seed 42` to inspect
one tower. [Audit measurements](playtesting.md#headless-generator-audit)

The [save format and test fixtures](graphics.md#what-persists) document how to
create and resume a reproducible test run.

The [original brainstorm](archive/BRAINSTORM.md), [room measurements](archive/ROOM-SIZES.txt)
and [early to-do list](archive/TODO.txt) retain the design history.
