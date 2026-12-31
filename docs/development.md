# Development guide

See the [README](../README.md) for setup and play. [Project handoff](project-handoff.md) describes the current game and [design horizons](design-horizons.md) collects ideas for later work.

## Checks

From the repository root, run `./develop.sh` to prepare the Python 3.10+ virtual environment. `./check.sh` runs mypy on the game, tests and top-level scripts. `./test.sh` runs the unittest suite. For a focused change, select the affected modules.

```sh
./check.sh src/furnishing/planning.py tests/test_production_furnishing.py
PYTHONPATH=src:tests venv/bin/python -m unittest test_production_furnishing
```

## Reproduce and inspect a castle

New Game prints its 32-bit decimal seed and records it in the message history. Start a new game with the same seed to reproduce the tower. A decoration variant changes room materials. The maze demo shows geometry alone.

```sh
./run.sh --seed 42 --decoration-variant 1
venv/bin/python maze_demo.py -s 42 -x 49 -y 49 --box_size 8 --stories 10
```

[Tower Lab](tower-lab.md) can replay a room's actual furnishing decisions or explore a small scenario with manual demand.

```sh
venv/bin/python tower_lab.py --seed 42 --floor 8 --room 5 --planned
venv/bin/python tower_lab.py --scenario narrow --inventory-seed 29 --activities 0 1 0 0
```

### Blind materials experiment

Run from the project root and open the printed file URL. The standalone gallery defaults to seed 42, floors 1, 5 and 8, variant 0. Use `--output PATH` to keep the file somewhere other than `/tmp`.

```sh
venv/bin/python tools/materials_lab/gallery.py
venv/bin/python tools/materials_lab/gallery.py --seed 73 --floors 2 6 9 --decoration-variant 1
```

Use **1–4** to switch views, **Shift + 1–4** for the right pane, and drag to pan. **Fit** can shrink the overview. Use **+** for whole-pixel magnification. Export notes before closing, since local-file storage varies by browser. **Reveal** unlocks the method key, room inspector, heatmaps, summary and contact sheet. Click inside a room to inspect it.

The [experiment](../tools/materials_lab/decorate.py) uses each room's full intended activity mix. Cooking and storage pull formality down and lounging pulls it up by about .2, comparable to one standard deviation of local chance (.24). Doubling area adds .055. The total rise across ten stories is .11. Separate biases favor paving for cooking and bathing at any expense.

Four synchronous rounds retain the local draw at every step. A passage weighs 1 and a door .24. Strength .43 keeps formality local while 1.4 lets palettes travel farther. Restoring palette spread after averaging keeps junctions colorful. Castle taste contributes 36% of each palette axis where enabled. The [swatch table](../tools/materials_lab/materials.py) matches within the desired family, weighting finish twice as heavily as warmth. The ratings are subjective proxies for the current artwork.

## Inspect a household

```sh
./run.sh --seed 42 --household-floor 8
./run.sh --household-debug
venv/bin/python tools/inspect_household.py --seeds 42
```

A selected floor starts a normal game at its entry with the generated population, enables F9 and uses `developer.sav`. The debug flag alone enables F9 in ordinary play. Press F9 to print resident needs, goals, scores, danger, hostility and known alarms in the terminal. The inspection script reports the cast, placement and personality data for each floor.

## Diagnostics

```sh
PYTHONPATH=src venv/bin/python -m maze.audit --seed 42
venv/bin/python tools/benchmark_furnishing.py --seeds 42
venv/bin/python tools/audit_game_furnishing.py --seeds 42
venv/bin/python tools/benchmark_household.py --seeds 42 --floor 8 --active-turns 50
```

The geometry audit checks routes, landings and support. The furnishing benchmark times geometry, analysis, planning and room generation. It reports occupancy, assemblies and realized capacities and checks physical legality and access. Use `--timing-only` to skip checks or `--repetitions` for repeated timings. The game audit also checks artwork coverage, population, the objective and movement masks. The household benchmark times startup, a floor transition and ordinary waits.

## Backlog

The local [ticket backlog](../.tickets/) uses `tk`. Use `tk ready` to find available work, `tk show <id>` for details and `tk blocked` for dependencies. [Playtest notes](playtesting.md) suggest situations worth trying.
