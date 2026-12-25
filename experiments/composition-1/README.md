# Tower of Bob · Room composition

How do furnishings and the space between them affect the character and playability of a room? Compare four layouts of each case. The gallery files contain the art and viewer. Open them directly in a browser from the filesystem.

## Suggested review order

1. [Individual rooms](blind-rooms.html) — 28 ordinary rooms and four independent redraws. Look at the spacing between activities, the approaches to objects and the use of corners.
2. [Complete floors](blind-floors.html) — eight stories. Follow routes through rooms and look for differences in character across the floor.
3. [Architectural challenges](blind-stress.html) — 20 deliberately designed cases. Consider the constraints of each space.
4. [Fixed inventories](blind-inventory.html) — 24 ordinary rooms and two crafted challenges. All four layouts in each case use the same physical objects and assemblies.

The room and floor selections use the architecture, assigned uses and a reference inventory. The challenges are a separate sample. Two challenges recur in the fixed-inventory gallery. Some alternatives can coincide. Layout numbers are shuffled independently for each case.

## Controls

- Use **←** and **→** or the selector to change cases. **1–4** inspect one layout, **G** shows all four and **Space** toggles between views.
- Drag to pan. Scroll or press **+** or **−** to zoom. **F** fits the view and **0** centers it at 32 pixels per tile. For floors, try **1**, then **F**, then switch layouts with the number keys. All four share the same center and scale.
- **T** toggles tile lines. **O** highlights ordinary walkable floor in teal and protected approaches and landings in amber. Hover over furniture for its type, dimensions and group. Open **Guide** or press **?** for the illustrated reference.
- Record a preference and a note for each case if desired. **Export notes** saves a JSON file for the current gallery. Notes stay in the current tab until reload or close.

The images show the game's terrain, doors and ordinary furnishings before household population and security fixtures. All tiles are visible. A room view includes the surrounding wall and openings.

## After review

The [separate reveal](reveal/REPORT.md) contains the mapping, results, methods, raw records and diagnostics. Read it after exporting your notes.

## Reproduction

Use the project virtual environment from the repository root. The supplied lock checks the experimental source and generation inputs. The first command below that runs Python resumes completed data files and rebuilds the controlled probes. For a fresh run, use a separate copy of the experiment and omit the resume flag. The following commands regenerate the galleries, verification record and reveal tables. Timing samples vary between runs.

~~~sh
export PYTHONPATH=src:tools:tests:experiments/composition-1
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
venv/bin/python -B experiments/composition-1/run.py all --resume
venv/bin/python -B experiments/composition-1/gallery.py
venv/bin/python -B experiments/composition-1/verify.py
venv/bin/python -B experiments/composition-1/report.py
venv/bin/python -B experiments/composition-1/diagnostics.py
venv/bin/python -B -m unittest -v test_lab
MYPYPATH=tools:tests ./check.sh experiments/composition-1/*.py
~~~

The optional browser check uses local Firefox and writes screenshots outside the experiment. The reveal charts use DejaVu Sans.

~~~sh
venv/bin/python -B experiments/composition-1/browser_check.py /tmp/bob-composition-check
~~~
