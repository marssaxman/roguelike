# Third furnishing experiment — revealed measurements

[Blind review cases](furnishing-experiment-3-blind.md) retain the original
experimental arrangements. This file contains condition identities and
descriptive measurements. The accompanying [case manifest](furnishing-experiment-3-cases.json)
reproduces each case; [numeric evidence](furnishing-experiment-3-evidence.jsonl)
retains settings, offering identities, dimensions, quantiles, positions,
per-draw candidate counts and probability opportunities, skips, occupancy
by room, capacities, shelf runs and directional nearest relations.
The [final investigation closure](#final-investigation-closure) records the later reviewed spatial configuration.

## Design and controls

The original fixed-inventory and density experiment paths remain
available. Geometric unit mode uses the new orientation and accessibility
rules with 1×1 dimensions. All rectangle trials use stable identity,
canonical top-left anchors, distinct physical orientations, complete
footprint collisions and cardinal reachability. Tables preserve at least
one reachable nonlanding perimeter interaction throughout placement.
A witness retained in the decision is evidence of access at that draw.
It does not reserve that tile in subsequent draws. Full bookshelf fronts
are required to remain reachable. Passable chairs retain their existing
circulation semantics.

The original architectural coefficients and coarse affinities remain fixed.
Architecture uses a normalized in-room architectural perimeter fraction
for space-around suitability, and coarse adjacency uses actual touching
footprints. Spatial table edge rules retain ×12 for reachable seating and
×8/×3 for working-face proximity. Alignment is ×4 once from the strongest
compatible adjacent shelf. The spatial chair-to-desk rule remains ×40.
The 3C controls hold size, geometry, order and quantiles fixed, toggling
table edges and alignment independently. Realized layout differences
change later legal sites and weight distributions. Draw-time mass traces
describe the enabled directed rules on their exact candidate sets.

The variable mode samples sizes independently from identity-keyed
uniform size draws. Extended density uses the approved tile-budget
prefix policy. Its unit controls use the same offered area, so object
counts differ. No geometry-triggered resizing occurs; smaller feasibility
probes for omitted objects are reported as diagnostics.

## Placement measurements

Each row reports successful/offered objects, target budget where used,
offered and occupied tiles, blocking tiles, unfilled budget and missing
offered area from geometric failures. The seating column gives seated
tables/placed tables, followed by distinct chairs served by tables/all
placed chairs and distinct reachable seating positions (union across
tables). Aligned runs lists lengths of multi-object aligned shelves.
Frontage is total reachable/total theoretical and the number clear of
furniture. Time includes preparing geometry, weighted generation and
observation (except the legacy reference); summary measurements are
excluded. Numeric snapshots exclude object records and renderer memory.

### Experiment 3A

| Blind ID | Setting | Objects | Budget / offered / occupied / blocking | Unused / omitted tiles | Seated tables; distinct chairs; capacity | Frontage reachable/total; clear | Aligned runs | Time (s) / fields (MiB) |
| --- | --- | ---: | ---: | ---: | --- | --- | --- | ---: |
| A-10 | table-large prescribed, architecture, standard | 13/13 | — / 28 / 28 (23.1%) / 16 (13.2%) | — / 0 | 1/1; 5/12; 20 | 0/0; 0 | — | 0.13 / 0.064 |
| A-02 | table-large prescribed, spatial, standard | 13/13 | — / 28 / 28 (23.1%) / 16 (13.2%) | — / 0 | 1/1; 12/12; 20 | 0/0; 0 | — | 0.15 / 0.064 |
| A-18 | table-small prescribed, architecture, standard | 16/16 | — / 28 / 28 (23.1%) / 16 (13.2%) | — / 0 | 3/4; 4/12; 27 | 0/0; 0 | — | 0.29 / 0.087 |
| A-27 | table-small prescribed, spatial, standard | 16/16 | — / 28 / 28 (23.1%) / 16 (13.2%) | — / 0 | 4/4; 11/12; 27 | 0/0; 0 | — | 0.36 / 0.087 |
| A-33 | table-unit prescribed, architecture, standard | 13/13 | — / 13 / 13 (10.7%) / 1 (0.8%) | — / 0 | 1/1; 1/12; 3 | 0/0; 0 | — | 0.14 / 0.075 |
| A-23 | table-unit prescribed, spatial, standard | 13/13 | — / 13 / 13 (10.7%) / 1 (0.8%) | — / 0 | 1/1; 3/12; 3 | 0/0; 0 | — | 0.26 / 0.075 |
| A-30 | shelves-long prescribed, architecture, standard | 2/2 | — / 16 / 16 (11.4%) / 16 (11.4%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.06 / 0.003 |
| A-13 | shelves-long prescribed, spatial, standard | 2/2 | — / 16 / 16 (11.4%) / 16 (11.4%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.06 / 0.003 |
| A-15 | shelves-short prescribed, architecture, standard | 4/4 | — / 16 / 16 (11.4%) / 16 (11.4%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.13 / 0.007 |
| A-19 | shelves-short prescribed, spatial, standard | 4/4 | — / 16 / 16 (11.4%) / 16 (11.4%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | 8 | 0.12 / 0.007 |
| A-09 | shelves-door prescribed, architecture, standard | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |
| A-05 | shelves-door prescribed, spatial, standard | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |
| A-07 | cramped prescribed, architecture, standard | 12/13 | — / 28 / 12 (57.1%) / 0 (0.0%) | — / 16 | 0/0; 0/12; 0 | 0/0; 0 | — | 0.02 / 0.009 |
| A-14 | cramped prescribed, spatial, standard | 12/13 | — / 28 / 12 (57.1%) / 0 (0.0%) | — / 16 | 0/0; 0/12; 0 | 0/0; 0 | — | 0.03 / 0.009 |
| A-24 | 6/9 unit, architecture, standard | 11/11 | — / 11 / 11 (6.3%) / 8 (4.6%) | — / 0 | 0/1; 0/3; 4 | 3/3; 3 | — | 1.09 / 0.133 |
| A-28 | 6/9 prescribed, architecture, standard | 10/11 | — / 41 / 25 (14.3%) / 22 (12.6%) | — / 16 | 0/0; 0/3; 0 | 18/18; 18 | — | 0.91 / 0.117 |
| A-08 | 42/9 unit, architecture, standard | 11/11 | — / 11 / 11 (4.5%) / 8 (3.2%) | — / 0 | 0/1; 0/3; 4 | 3/3; 3 | — | 1.33 / 0.151 |
| A-20 | 42/9 prescribed, architecture, standard | 11/11 | — / 41 / 41 (16.6%) / 38 (15.4%) | — / 0 | 0/1; 0/3; 20 | 18/18; 18 | — | 1.23 / 0.133 |
| A-16 | 6/5 unit, architecture, standard | 11/11 | — / 11 / 11 (1.2%) / 8 (0.9%) | — / 0 | 0/1; 0/3; 4 | 3/3; 3 | — | 3.14 / 0.396 |
| A-06 | 6/5 prescribed, architecture, standard | 11/11 | — / 41 / 41 (4.4%) / 38 (4.1%) | — / 0 | 0/1; 0/3; 20 | 18/18; 17 | — | 2.20 / 0.323 |
| A-01 | 42/1 unit, architecture, standard | 11/11 | — / 11 / 11 (0.6%) / 8 (0.5%) | — / 0 | 0/1; 0/3; 4 | 3/3; 3 | — | 3.82 / 0.722 |
| A-12 | 42/1 prescribed, architecture, standard | 11/11 | — / 41 / 41 (2.3%) / 38 (2.2%) | — / 0 | 0/1; 0/3; 18 | 18/18; 18 | — | 3.23 / 0.557 |
| A-32 | 6/9 prescribed, spatial, standard | 11/11 | — / 41 / 41 (23.4%) / 38 (21.7%) | — / 0 | 1/1; 3/3; 19 | 18/18; 18 | — | 0.88 / 0.115 |
| A-34 | 6/9 prescribed, spatial, reverse | 10/11 | — / 41 / 33 (18.9%) / 30 (17.1%) | — / 8 | 1/1; 1/3; 20 | 10/10; 10 | — | 0.79 / 0.117 |
| A-17 | 6/9 prescribed, spatial, largest | 11/11 | — / 41 / 41 (23.4%) / 38 (21.7%) | — / 0 | 1/1; 2/3; 12 | 18/18; 18 | — | 0.81 / 0.109 |
| A-21 | 42/9 prescribed, spatial, standard | 11/11 | — / 41 / 41 (16.6%) / 38 (15.4%) | — / 0 | 0/1; 0/3; 20 | 18/18; 18 | — | 0.92 / 0.133 |
| A-11 | 42/9 prescribed, spatial, largest | 11/11 | — / 41 / 41 (16.6%) / 38 (15.4%) | — / 0 | 1/1; 2/3; 20 | 18/18; 18 | — | 0.72 / 0.129 |
| A-26 | 42/1 prescribed, spatial, standard | 11/11 | — / 41 / 41 (2.3%) / 38 (2.2%) | — / 0 | 1/1; 1/3; 20 | 18/18; 18 | — | 2.77 / 0.558 |
| A-04 | 6/9 legacy, architecture, standard | 11/11 | — / 11 / 11 (6.3%) / 8 (4.6%) | — / 0 | 0/1; 0/3; 4 | 3/3; 3 | — | 0.54 / 0.000 |
| A-25 | 6/9 prescribed, architecture, largest | 11/11 | — / 41 / 41 (23.4%) / 38 (21.7%) | — / 0 | 0/1; 0/3; 11 | 18/18; 18 | — | 0.65 / 0.109 |
| A-29 | 6/9 prescribed, architecture, reverse | 10/11 | — / 41 / 33 (18.9%) / 30 (17.1%) | — / 8 | 0/1; 0/3; 20 | 10/10; 10 | — | 0.86 / 0.117 |
| A-03 | 6/9 prescribed, architecture, shuffled | 11/11 | — / 41 / 41 (23.4%) / 38 (21.7%) | — / 0 | 0/1; 0/3; 20 | 18/18; 18 | — | 0.69 / 0.113 |
| A-31 | shelves-passage prescribed, architecture, standard | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |
| A-22 | shelves-passage prescribed, spatial, standard | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |

### Experiment 3B

| Blind ID | Setting | Objects | Budget / offered / occupied / blocking | Unused / omitted tiles | Seated tables; distinct chairs; capacity | Frontage reachable/total; clear | Aligned runs | Time (s) / fields (MiB) |
| --- | --- | ---: | ---: | ---: | --- | --- | --- | ---: |
| B-06 | 6/9 unit, spatial, standard, 10.29% | 18/18 | 18 / 18 / 18 (10.3%) / 13 (7.4%) | 0 / 0 | 0/1; 0/5; 3 | 5/5; 5 | — | 1.12 / 0.212 |
| B-14 | 6/9 variable, spatial, standard, 10.00% | 9/9 | 18 / 18 / 18 (10.3%) / 15 (8.6%) | 0 / 0 | 0/0; 0/3; 0 | 11/11; 11 | — | 0.78 / 0.101 |
| B-07 | 6/9 unit, spatial, standard, 20.00% | 35/35 | 35 / 35 / 35 (20.0%) / 25 (14.3%) | 0 / 0 | 2/3; 2/10; 10 | 10/10; 8 | 3, 2 | 1.53 / 0.405 |
| B-11 | 6/9 variable, spatial, standard, 20.00% | 13/13 | 35 / 35 / 35 (20.0%) / 32 (18.3%) | 0 / 0 | 0/1; 0/3; 8 | 15/15; 15 | — | 0.84 / 0.146 |
| B-09 | 42/9 unit, spatial, standard, 17.81% | 44/44 | 44 / 44 / 44 (17.8%) / 32 (13.0%) | 0 / 0 | 3/4; 5/12; 13 | 12/12; 12 | 2 | 2.68 / 0.569 |
| B-08 | 42/9 variable, spatial, standard, 20.00% | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 1/2; 3/6; 18 | 18/18; 18 | — | 1.25 / 0.247 |
| B-12 | 6/5 unit, spatial, standard, 9.84% | 92/92 | 92 / 92 / 92 (9.8%) / 67 (7.2%) | 0 / 0 | 4/8; 5/25; 25 | 25/25; 22 | 5, 2, 2, 3 | 19.47 / 3.103 |
| B-20 | 6/5 variable, spatial, standard, 10.00% | 34/34 | 94 / 92 / 92 (9.8%) / 83 (8.9%) | 2 / 0 | 2/3; 3/9; 31 | 44/44; 44 | — | 5.62 / 1.045 |
| B-13 | 42/1 unit, spatial, standard, 9.93% | 174/174 | 174 / 174 / 174 (9.9%) / 127 (7.2%) | 0 / 0 | 4/16; 8/47; 50 | 47/47; 46 | 2, 2, 2, 3 | 82.09 / 10.594 |
| B-19 | 42/1 variable, spatial, standard, 10.00% | 80/80 | 175 / 174 / 174 (9.9%) / 152 (8.7%) | 1 / 0 | 2/7; 9/22; 61 | 83/83; 81 | — | 27.11 / 4.466 |
| B-02 | 42/9 variable, spatial, reverse, 20.00% | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 2/2; 4/6; 20 | 18/18; 18 | — | 1.31 / 0.248 |
| B-17 | 42/9 variable, spatial, shuffled, 20.00% | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 1/2; 1/6; 18 | 18/18; 18 | — | 1.36 / 0.247 |
| B-10 | 42/9 variable, spatial, largest, 20.00% | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 1/2; 3/6; 22 | 18/18; 17 | — | 1.13 / 0.244 |
| B-15 | 42/1 variable, spatial, largest, 10.00% | 80/80 | 175 / 174 / 174 (9.9%) / 152 (8.7%) | 1 / 0 | 5/7; 15/22; 69 | 83/83; 83 | — | 26.47 / 4.310 |
| B-05 | 42/1 variable, spatial, reverse, 10.00% | 80/80 | 175 / 174 / 174 (9.9%) / 152 (8.7%) | 1 / 0 | 3/7; 9/22; 63 | 83/83; 82 | — | 26.96 / 4.415 |
| B-01 | 6/9 unit, spatial, standard | 11/11 | — / 11 / 11 (6.3%) / 8 (4.6%) | — / 0 | 1/1; 2/3; 4 | 3/3; 3 | — | 0.88 / 0.133 |
| B-04 | 6/9 variable, spatial, standard | 11/11 | — / 28 / 28 (16.0%) / 25 (14.3%) | — / 0 | 1/1; 2/3; 9 | 17/17; 17 | — | 0.78 / 0.125 |
| B-03 | 42/1 room 16 variable, spatial, standard | 6/11 | — / 23 / 6 (0.3%) / 3 (0.2%) | — / 17 | 0/0; 0/3; 0 | 0/0; 0 | — | 0.51 / 0.078 |
| B-18 | 42/1 room 1 variable, spatial, standard | 8/11 | — / 23 / 9 (0.5%) / 6 (0.3%) | — / 14 | 1/1; 1/3; 3 | 0/0; 0 | — | 0.59 / 0.080 |
| B-16 | 42/1 room 1 variable, spatial, largest | 8/11 | — / 23 / 11 (0.6%) / 8 (0.5%) | — / 12 | 1/1; 2/3; 3 | 3/3; 3 | — | 0.66 / 0.079 |

### Experiment 3C

| Blind ID | Setting | Objects | Budget / offered / occupied / blocking | Unused / omitted tiles | Seated tables; distinct chairs; capacity | Frontage reachable/total; clear | Aligned runs | Time (s) / fields (MiB) |
| --- | --- | ---: | ---: | ---: | --- | --- | --- | ---: |
| C-07 | table-large prescribed, spatial, standard, edge off, align off | 13/13 | — / 28 / 28 (23.1%) / 16 (13.2%) | — / 0 | 1/1; 6/12; 20 | 0/0; 0 | — | 0.16 / 0.064 |
| C-11 | table-large prescribed, spatial, standard, edge on, align off | 13/13 | — / 28 / 28 (23.1%) / 16 (13.2%) | — / 0 | 1/1; 12/12; 20 | 0/0; 0 | — | 0.16 / 0.064 |
| C-25 | table-large prescribed, spatial, standard, edge off, align on | 13/13 | — / 28 / 28 (23.1%) / 16 (13.2%) | — / 0 | 1/1; 6/12; 20 | 0/0; 0 | — | 0.17 / 0.064 |
| C-20 | table-large prescribed, spatial, standard, edge on, align on | 13/13 | — / 28 / 28 (23.1%) / 16 (13.2%) | — / 0 | 1/1; 12/12; 20 | 0/0; 0 | — | 0.19 / 0.064 |
| C-04 | shelves-short prescribed, spatial, standard, edge off, align off | 4/4 | — / 16 / 16 (11.4%) / 16 (11.4%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | 8 | 0.07 / 0.007 |
| C-21 | shelves-short prescribed, spatial, standard, edge on, align off | 4/4 | — / 16 / 16 (11.4%) / 16 (11.4%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | 8 | 0.08 / 0.007 |
| C-22 | shelves-short prescribed, spatial, standard, edge off, align on | 4/4 | — / 16 / 16 (11.4%) / 16 (11.4%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | 12 | 0.10 / 0.006 |
| C-10 | shelves-short prescribed, spatial, standard, edge on, align on | 4/4 | — / 16 / 16 (11.4%) / 16 (11.4%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | 12 | 0.12 / 0.006 |
| C-19 | shelves-door prescribed, spatial, standard, edge off, align off | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |
| C-24 | shelves-door prescribed, spatial, standard, edge on, align off | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |
| C-12 | shelves-door prescribed, spatial, standard, edge off, align on | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |
| C-02 | shelves-door prescribed, spatial, standard, edge on, align on | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.05 / 0.003 |
| C-27 | 6/9 variable, spatial, standard, 20.00%, edge off, align off | 13/13 | 35 / 35 / 35 (20.0%) / 32 (18.3%) | 0 / 0 | 0/1; 0/3; 13 | 15/15; 15 | — | 0.88 / 0.146 |
| C-13 | 6/9 variable, spatial, standard, 20.00%, edge on, align off | 13/13 | 35 / 35 / 35 (20.0%) / 32 (18.3%) | 0 / 0 | 0/1; 0/3; 8 | 15/15; 15 | — | 0.82 / 0.146 |
| C-18 | 6/9 variable, spatial, standard, 20.00%, edge off, align on | 13/13 | 35 / 35 / 35 (20.0%) / 32 (18.3%) | 0 / 0 | 0/1; 0/3; 14 | 15/15; 15 | — | 0.88 / 0.146 |
| C-15 | 6/9 variable, spatial, standard, 20.00%, edge on, align on | 13/13 | 35 / 35 / 35 (20.0%) / 32 (18.3%) | 0 / 0 | 0/1; 0/3; 8 | 15/15; 15 | — | 0.78 / 0.146 |
| C-01 | 42/9 variable, spatial, standard, 20.00%, edge off, align off | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 2/2; 3/6; 18 | 18/18; 18 | 3 | 1.39 / 0.247 |
| C-26 | 42/9 variable, spatial, standard, 20.00%, edge on, align off | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 1/2; 3/6; 18 | 18/18; 18 | — | 1.44 / 0.247 |
| C-05 | 42/9 variable, spatial, standard, 20.00%, edge off, align on | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 2/2; 3/6; 18 | 18/18; 18 | 3 | 1.31 / 0.247 |
| C-17 | 42/9 variable, spatial, standard, 20.00%, edge on, align on | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 1/2; 3/6; 18 | 18/18; 18 | 3 | 1.31 / 0.247 |
| C-08 | 6/5 variable, spatial, standard, 10.00%, edge off, align off | 34/34 | 94 / 92 / 92 (9.8%) / 83 (8.9%) | 2 / 0 | 1/3; 1/9; 24 | 44/44; 43 | — | 5.85 / 1.045 |
| C-03 | 6/5 variable, spatial, standard, 10.00%, edge on, align on | 34/34 | 94 / 92 / 92 (9.8%) / 83 (8.9%) | 2 / 0 | 2/3; 3/9; 31 | 44/44; 44 | — | 6.12 / 1.045 |
| C-23 | 42/1 variable, spatial, standard, 10.00%, edge off, align off | 80/80 | 175 / 174 / 174 (9.9%) / 152 (8.7%) | 1 / 0 | 2/7; 4/22; 67 | 83/83; 83 | — | 24.22 / 4.447 |
| C-09 | 42/1 variable, spatial, standard, 10.00%, edge on, align on | 80/80 | 175 / 174 / 174 (9.9%) / 152 (8.7%) | 1 / 0 | 3/7; 11/22; 62 | 83/83; 83 | 8 | 23.54 / 4.470 |
| C-06 | 42/9 variable, spatial, reverse, 20.00%, edge on, align on | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 2/2; 3/6; 18 | 18/18; 18 | — | 1.18 / 0.248 |
| C-16 | 42/9 variable, spatial, shuffled, 20.00%, edge on, align on | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 1/2; 2/6; 21 | 18/18; 18 | 4, 10 | 1.18 / 0.248 |
| C-28 | 42/9 variable, spatial, largest, 20.00%, edge on, align on | 19/19 | 49 / 44 / 44 (17.8%) / 38 (15.4%) | 5 / 0 | 1/2; 3/6; 22 | 18/18; 17 | — | 1.05 / 0.244 |
| C-29 | shelves-passage prescribed, spatial, standard, edge on, align off | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |
| C-14 | shelves-passage prescribed, spatial, standard, edge on, align on | 2/2 | — / 16 / 16 (10.3%) / 16 (10.3%) | — / 0 | 0/0; 0/0; 0 | 16/16; 16 | — | 0.04 / 0.003 |

All 83 layouts preserved all required route cells and furnishing access invariants. The raw evidence records isolated unrequired cells, empty rooms, per-room object/area counts and every selected pose and omission.

### Selected quantitative counterexamples and comparisons

- On the same seed-6 architectural prescribed inventory, A-28 (standard) missed the 2×8 table and occupied 25/41 offered tiles. A-25 (largest-first) and A-03 (shuffled) placed 41/41 tiles; A-29 (reverse) missed a 1×8 shelf and placed 33/41. The four cases share identity-keyed draws and dimensions.
- A-02 and A-27 each offered 28 occupied tiles including the same twelve chairs. The single table had 20 reachable places and 12 associated chairs. The four smaller tables had 32 summed reachable places and 14 summed chair associations; the distinct counts are 27 reachable seats and 11 chairs.
- A-07 and A-14 retained the 2×8 table omission in the cramped fixture; both placed all twelve chairs with no table.
- Restricted real-room case B-03 placed 6/11 objects, occupying 6/23 tiles. At omitted larger offers, independent on-demand smaller-size checks showed #8 bookcase 1×8 → 2 legal 1×1 poses, #6 bookcase 1×3 → 2 legal 1×1 poses, #3 worktable 1×2 → 1 legal 1×1 poses, #7 bookcase 1×3 → 1 legal 1×1 poses. All original requests and failures were retained.
- Restricted real-room case B-18 placed 8/11 objects, occupying 9/23 tiles. At omitted larger offers, independent on-demand smaller-size checks showed #8 bookcase 1×8 → 5 legal 1×1 poses, #6 bookcase 1×3 → 5 legal 1×1 poses, #7 bookcase 1×3 → 3 legal 1×1 poses. All original requests and failures were retained.
- Restricted real-room case B-16 placed 8/11 objects, occupying 11/23 tiles. At omitted larger offers, independent on-demand smaller-size checks showed #8 bookcase 1×8 → 9 legal 1×1 poses, #7 bookcase 1×3 → 5 legal 1×1 poses. All original requests and failures were retained.
- C-04 and C-22 use the same four 1×4 bookcases. Their longest aligned runs measure 8 and 12 tiles, respectively. The door and passage fixtures (C-02, C-12, C-14, C-19, C-24, C-29) each placed two independent 1×8 cases.
- In C-26, chair #19 missed a preferred worktable relationship despite mass increasing from 16.5% to 61.0%. In C-28, a chair missed a table preference with an after mass of 76.6%. The exact opportunities are preserved in the evidence.
- Ground-floor case B-19 (standard) has 80 objects and 174 occupied tiles. Its most occupied room is 11 with 18/121 tiles occupied, containing 2 bookcase, 8 chair, 1 cupboard, 1 desk, 1 worktable. Distinct seated chairs: 9.
- Ground-floor case B-15 (largest) has 80 objects and 174 occupied tiles. Its most occupied room is 11 with 31/121 tiles occupied, containing 1 bookcase, 8 chair, 1 cupboard, 2 desk, 1 worktable. Distinct seated chairs: 15.
- Ground-floor case B-05 (reverse) has 80 objects and 174 occupied tiles. Its most occupied room is 11 with 37/121 tiles occupied, containing 1 bookcase, 10 chair, 1 cupboard, 2 desk, 1 range, 2 worktable. Distinct seated chairs: 9.

## Capability and observation costs

For a controlled comparison on the same completed 80-object seed 42
ground-floor variable-size layout, enumerate a new 1×2 table in both
orientations. The flexible table-access invariant admits 1915 poses.
A comparison in which each existing table reserves its first currently
reachable witness admits 1903. Two repeated geometry-only sweeps took
0.512/0.528 seconds (flexible) and 0.522/0.454 seconds (fixed witness).
Both use the same flood fill, with a perimeter-intersection check for
each prior table in the flexible variant. Retain the flexible invariant.

The largest observed unit-density control offered 174 single-cell
objects. The equivalent variable-size offered-area case requested
80 objects covering 174 tiles (one tile of budget unused). See rows
for timing and recorded numeric field memory. These measurements
include observer rejection grids, so they are comparable within this
trial, with timing variation from machine load.

### Future observation

The rapid disappearance of long legal poses as rooms acquire small
objects raises the possibility that open space has value through
preserving future placement opportunities. Record this alongside
the open-space and activity-inventory design discussions for a
subsequent experiment. The current sampler has no lookahead weighting,
opportunity preservation or relocation pass.

### Observed and unobserved comparison

Independent headless runs of the spatial rectangular condition with alignment
enabled used the same pre-sized inventory. Peak RSS is for the complete
process, while numeric fields count the actual retained NumPy arrays.
Timing varied with concurrent development checks.

| Seed/floor | Target | Objects | Plain time / RSS | Observed time / RSS | Numeric fields |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6/9 | 20% | 13 | 0.785 s / 34.86 MiB | 0.690 s / 35.06 MiB | 0.146 MiB |
| 42/1 | 10% | 80 | 22.288 s / 40.44 MiB | 26.090 s / 44.34 MiB | 4.470 MiB |

Full decision and placement record hashes matched in each plain/observed
pair. The additional time on the large run was approximately 17%.
The small timing difference is within run-to-run noise.

All size substitutions are zero by the approved experimental policy. The
numeric evidence records omitted objects and omitted footprint area
separately from the area budget left unused by inventory construction.
It also preserves independent size quantiles and the first unaffordable
offering for variable-density cases.

### Requested and realized dimensions in primary variable-density trials

Counts below pool the five standard-order variable-size runs on their
respective 10%/20% offered-area budgets. The restricted-room and changed-order
trials are deliberately excluded from these pooled counts; their individual
size counts and omitted requests remain in the evidence.

| Kind and requested size | Offered | Placed |
| --- | ---: | ---: |
| bookcase 1x1 | 9 | 9 |
| bookcase 1x2 | 5 | 5 |
| bookcase 1x3 | 8 | 8 |
| bookcase 1x4 | 5 | 5 |
| bookcase 1x6 | 6 | 6 |
| bookcase 1x8 | 9 | 9 |
| chair 1x1 | 43 | 43 |
| cupboard 1x1 | 28 | 28 |
| desk 1x1 | 14 | 14 |
| range 1x1 | 15 | 15 |
| worktable 1x2 | 3 | 3 |
| worktable 1x3 | 2 | 2 |
| worktable 1x4 | 2 | 2 |
| worktable 2x4 | 2 | 2 |
| worktable 2x6 | 2 | 2 |
| worktable 2x8 | 2 | 2 |

### Graphical validation

The full 80-object ground-floor graphical trial published its first
decision in 1.46 seconds and completed in 25.97 seconds. While rendering
during generation with SDL's offscreen software renderer, the median draw
took 63.85 ms. Resizing, selecting an earlier decision, switching the
orientation and inspecting an on-demand 2×8 feasibility field worked
while using the generated history.

[Technical preview screenshot](furnishing-experiment-3-preview.png)
shows a rejected horizontal table pose alongside the actual selected
vertical pose. The inspector reports 66 legal poses across 54 anchors
and identifies the offending cell for the inspected orientation.


## Final investigation closure

The later subjective reviews of experiments four and five accepted rectangular
geometry, geometry-sensitive sizes, table-edge affinities and shelf alignment.
Experiment seven's final review carries these forward in the
[local furnishing reference](local-furnishing.md). The earlier experiment-three
evaluation and epic are closed with that completed local investigation.
The recorded controls, original size policies and blind cases remain available.
