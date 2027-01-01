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

### Interiors gallery

Run from the project root and open the printed file URL. The standalone HTML shows all ten stories at a common scale. It defaults to seed 42 and decoration variant 0. Use `--output PATH` to choose a location outside `/tmp`.

```sh
venv/bin/python tools/interiors/gallery.py --seed 42 --decoration-variant 0
```

Select a story and use **Side by side** to compare artwork with the prestige heatmap, intended activity, wall construction or flooring family. **Prestige values** overlays room scores on either view. To compare craftsmanship, select **Artwork** in both panes and choose a different appearance in each. Drag to pan and scroll to zoom. Click a room to inspect its assignments and follow connections. **Contact sheet** shows the available finishes.

The gallery shows ordinary furnishing before guard stations are added. **Tower statistics** counts individual objects and independent craftsmanship draws separately. Uniform appearance overrides leave the inspector and statistics on the actual assignments.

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
