# Third furnishing experiment — blind review

These case identifiers conceal the placement condition, edge and alignment
settings, and offering order. Dimensions may be apparent in the layouts.
Each command opens the completed arrangement in Tower Lab. Select a
furnishing to inspect geometry, zoom with the wheel and pan with right
drag. Use Reveal when ready to expose settings, playback, and weighting
diagnostics. The separate revealed evidence files contain measurements
and identities, so review these cases first.

Run a case from the repository root:

```sh
venv/bin/python tower_lab.py --case C-07
venv/bin/python tower_lab.py --case C-11
```

The two commands above compare the same geometry and inventory of one large
table and twelve chairs. Replace the identifier to explore any case below.

[View C-07](furnishing-experiment-3-blind-C-07.png) and
[view C-11](furnishing-experiment-3-blind-C-11.png) for saved final maps.

## 3A — Prescribed dimensions

| Comparison | Blind cases |
| --- | --- |
| Hall, one large table and twelve chairs | A-02, A-10 |
| Hall, four smaller tables and the same chairs (equal offered area) | A-18, A-27 |
| Hall, one single-cell table and the same chairs | A-23, A-33 |
| Long wall, two long cases | A-13, A-30 |
| Long wall, four short cases (equal offered area) | A-15, A-19 |
| Long wall interrupted by a door | A-05, A-09 |
| Long wall interrupted by a passage | A-22, A-31 |
| Cramped room | A-07, A-14 |
| Seed 6 floor nine, same object count | A-04, A-24, A-28 |
| Seed 42 floor nine, same object count | A-08, A-20 |
| Seed 6 floor five, same object count | A-06, A-16 |
| Seed 42 ground, same object count | A-01, A-12 |
| Seed 6 floor nine, architectural condition, same dimensions, four offering orders | A-03, A-25, A-28, A-29 |
| Seed 6 floor nine, spatial condition, three offering orders | A-17, A-32, A-34 |
| Seed 42 floor nine, spatial condition, two orders | A-11, A-21 |
| Seed 42 ground, extended spatial condition | A-26 |

## 3B — Independent size selection

| Comparison | Blind cases |
| --- | --- |
| Seed 6 floor nine, 10% target, matched offered area | B-06, B-14 |
| Seed 6 floor nine, 20% target, matched offered area | B-07, B-11 |
| Seed 42 floor nine, 20% target, matched offered area | B-08, B-09 |
| Seed 6 floor five, 10% target, matched offered area | B-12, B-20 |
| Seed 42 ground, 10% target, matched offered area | B-13, B-19 |
| Seed 42 floor nine, four orderings of the same inventory | B-02, B-08, B-10, B-17 |
| Seed 42 ground, three orderings of the same inventory | B-05, B-15, B-19 |
| Seed 6 floor nine, same eleven object identities | B-01, B-04 |
| Seed 42 ground, restricted room 16 | B-03 |
| Seed 42 ground, restricted room 1, two orderings | B-16, B-18 |

## 3C — Edge and alignment preferences

| Comparison | Blind cases |
| --- | --- |
| Hall, table and chairs, four rule configurations | C-07, C-11, C-20, C-25 |
| Long wall, four short bookcases, four rule configurations | C-04, C-10, C-21, C-22 |
| Wall interrupted by a door, four rule configurations | C-02, C-12, C-19, C-24 |
| Wall interrupted by a passage, two alignment settings | C-14, C-29 |
| Seed 6 floor nine, 20% target, four rule configurations | C-13, C-15, C-18, C-27 |
| Seed 42 floor nine, 20% target, four rule configurations | C-01, C-05, C-17, C-26 |
| Seed 6 floor five, 10% target, two rule configurations | C-03, C-08 |
| Seed 42 ground, 10% target, two rule configurations | C-09, C-23 |
| Seed 42 floor nine, four offering orders | C-06, C-16, C-17, C-28 |

## Fresh experiments

These explicit settings are useful after blind review:

```sh
venv/bin/python tower_lab.py --seed 6 --floor 9 --mode prescribed
venv/bin/python tower_lab.py --seed 42 --floor 9 --mode variable --density 0.20 --order largest --alignment
venv/bin/python tower_lab.py --seed 42 --floor 1 --mode variable --density 0.10 --alignment
venv/bin/python tower_lab.py --seed 6 --scenario table-large
venv/bin/python tower_lab.py --seed 42 --floor 1 --mode variable --room 16
```

The Probe size menu measures remaining legal poses in the current
playback prefix. Use it to inspect both large and small furnishings
at any point in a history.
