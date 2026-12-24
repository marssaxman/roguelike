# Living household — C2 casting and population

C2 expands the peaceful household through deterministic casting and population
planning. The existing activity selection, cached furniture
approaches, movement, clocks, combat and furnishing generation are retained.
Residents begin at their generated positions. As in C1.2, they choose their
first activities through the ordinary scheduler.

The later [Witness milestone](witness.md) adds one station and neutral guard
per suitable residential floor. The following describes the original C2
civilian population model.

## Model

- `household/casting.py` declares 28 occupations in nine categories, apparent
  ancestry, and 31 humanoid appearances plus Cat 0. Each appearance declares
  compatible occupations. Roles are sampled within a category, then an appearance
  is sampled from the eligible catalogue. Unused sprites are preferred across
  the floor, and repeat selections of distinctive occupations have weight .12.
  No role or ancestry influences the individual's personality draw. Human, elven,
  dwarven, goblin, orc, gnomish and fairy residents all use HUMANOID characteristics.
- `ResidentIdentity` stores occupation and apparent ancestry separately from
  the actor's appearance. Its descriptive name is used in ordinary inspection.
  The previous eight sprite IDs remain valid. All proposed cells are included
  using the bundled two-frame Player and Humanoid sheets. Additional cells
  provide alternatives, including a robed elf (Player 63), dwarven tradespeople
  and an orc housekeeper. Existing player and hostile frames are excluded.
- `household/population.py` plans population after the complete tower has been
  constructed and furnished. `HouseholdProfile` is generated once per tower
  and stored on the world. The same resident creation path supplies the common
  AI, declared characteristics, personality and independently jittered initial
  motives. The faction and occupation data can also support future population
  entries with other traits or AI implementations.

### Bob's profile

Sociability, extravagance, pretension, intellectual interests, occult interests
and fondness for cats are independent Beta(2, 2) draws on [0, 1]. This favors
moderate values while admitting combinations of strong preferences. The
parameters are private to development inspection and affect population only.

The relative floor weights are the proposed category table, interpolated
linearly between floors 2, 5 and 8 and clamped outside these centers. Each weight
is multiplied by 2 raised to 3 times (interest - .5), giving a range of .354 to
2.828 before normalization.

| Category | Floors 1–2 | Floor 5 | Floors 8–9 | Interest |
| --- | ---: | ---: | ---: | --- |
| Domestic | 30 | 25 | 25 | Extravagance |
| Kitchen | 20 | 15 | 10 | Extravagance |
| Administration | 10 | 10 | 5 | .7 intellectual + .3 extravagance |
| Trades | 20 | 10 | 5 | Mean of extravagance and sociability |
| Ordinary guests | 12 | 18 | 12 | Sociability |
| Distinguished | 3 | 10 | 20 | .75 pretension + .25 sociability |
| Scholarly | 3 | 7 | 8 | .75 intellectual + .25 sociability |
| Magical | 2 | 5 | 15 | .75 occult + .25 sociability |

### Density and placement

Usable room area comprises ordinary walkable, statically reachable cells
within non-corridor rooms, excluding furniture and the stair, arrival and
doorway cells and their cardinal approaches. Occupied cells count toward
area but cannot receive a resident. Floors must have realized household
opportunities and at least 24 usable cells to receive humanoids.

The nominal humanoid count is the nearest integer to area / 115, multiplied
by (.85 + .15 × (sociability + extravagance)) and an independent uniform
factor from .9 to 1.1. Counts range from one to twelve on suitable floors,
limited by available space. Placement samples without replacement, weighting
a room with actual activity opportunities by an additional .75 and a cell
with at least three walkable cardinal neighbors by .35 over a base weight
of 1. Before accepting each placement, production's ordinary eight-neighbor
terrain graph must retain connectivity among every previously reachable
cell other than the proposed occupant's cell. This check prevents a new
stationary household from immediately cutting off a passage. Monsters and
items remain in their already generated positions. No activity is simulated.

The cat target is round(12 × fondness^2.3). Cats supplement the humanoids and
are allocated among eligible residential floors with probability proportional
to usable area, without exceeding four cats, max(1, floor(area / 250)),
or the remaining free-cell count. Floors below 150 usable cells receive no
cats. If there is insufficient legal placement space, the count may fall
short. Cats use Cat 0 and the restricted CAT characteristics.

### Generation and saves

The population generator uses profile stream 10, cat allocation stream 11,
and the existing household stream 9 with floor-local density, casting,
placement and category substreams (keys 1, 2, 3 and 6). Revision 8 samples
[individual personalities](living-household.md#individual-personalities)
and starting levels on separate substreams (keys 4 and 5 with resident
index). A draw for each possible need keeps other levels stable when an
optional appetite is absent. The security stream 12 keeps station and guard
placement separate from guard traits and levels (keys 2 and 3).
No household generation changes geometry, furniture, decorations, monsters,
loot or gameplay randomness. Bob's summit is excluded from ordinary casting.
The demo can replace the chosen floor's household with one humanoid of
each category and one cat, space permitting. Other floor populations are
unchanged.

Saves preserve the profile, each resident's identity and their AI state.

## Inspect a natural household

From the project root:

```sh
./run.sh --seed 32 --household-floor 1
./run.sh --seed 42 --household-demo 8
venv/bin/python tools/inspect_household.py --seeds 32 | venv/bin/python -m json.tool
venv/bin/python tools/inspect_household.py --sample 36 --seeds 42 78 --profiles 10000
venv/bin/python tools/inspect_household.py --personalities 10000
```

Press N then Enter in the launcher. Natural floor starts and the demonstration
use the development save slot and enable the existing F9 decision inspector.
The inspection tool emits one JSON object per tower with profile, floor counts,
cat allocation, roles, ancestry, sprite IDs, personality distributions,
positions, density and placement audits. The personality sample reports
appetite frequencies, growth, weights, curiosity and door-closing correlations
for humanoids, guards and cats without constructing towers. The profile sample adds
a final aggregate JSON object with inexpensive distributions and floor
probabilities. This code does not enter ordinary gameplay.

## Validation sample

The cohort consists of 38 complete production towers, seeds 0–35, 42 and 78,
and 10,000 independently sampled profiles (seeds 0–9999). The following
results describe this seeded cohort, with no special treatment of individual
seeds.

There were 2,765 residents (2,639 humanoids and 126 cats). Tower totals ranged
from 50 to 90, median 74. Across inhabited floors, usable cells per humanoid
were 117.9 at the median and 117.2 when pooling area and counts.

The table shows humanoid counts (minimum / median / maximum), total cats over
38 towers, and the realized percentage of humanoids in each category per floor.

| Floor | Humanoids | Cats | Domestic | Kitchen | Admin | Trades | Ordinary | Distinguished | Scholarly | Magical |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 9 / 12 / 12 | 27 | 28.7 | 16.6 | 10.3 | 21.6 | 14.7 | 3.0 | 2.8 | 2.3 |
| 2 | 9 / 12 / 12 | 22 | 26.6 | 19.4 | 11.8 | 18.9 | 15.0 | 3.5 | 2.8 | 2.1 |
| 3 | 8 / 11 / 12 | 20 | 30.2 | 14.1 | 8.8 | 14.8 | 16.5 | 6.1 | 4.9 | 4.6 |
| 4 | 7 / 10 / 12 | 17 | 23.9 | 17.2 | 11.4 | 13.5 | 14.1 | 7.4 | 6.9 | 5.6 |
| 5 | 5 / 9 / 12 | 13 | 21.4 | 14.6 | 9.6 | 11.1 | 19.5 | 9.6 | 8.4 | 5.9 |
| 6 | 4 / 7 / 10 | 13 | 26.5 | 12.8 | 5.8 | 9.3 | 17.9 | 10.5 | 7.8 | 9.3 |
| 7 | 2 / 5.5 / 8 | 9 | 28.4 | 10.4 | 7.0 | 8.0 | 13.4 | 13.4 | 6.5 | 12.9 |
| 8 | 2 / 3 / 6 | 4 | 29.8 | 8.4 | 4.6 | 6.9 | 9.2 | 19.1 | 11.5 | 10.7 |
| 9 | 1 / 2 / 4 | 1 | 21.1 | 16.9 | 7.0 | 2.8 | 9.9 | 15.5 | 11.3 | 15.5 |
| 10 | 0 / 0 / 0 | 0 | — | — | — | — | — | — | — | — |

In this cohort, the respective profile values and realized category shares had
Pearson correlations of .71 for extravagance and domestic/kitchen staff, .42
for sociability and all visitors, .64 for pretension and distinguished guests,
.78 for intellectual interests and scholarly/administrative residents, and .45
for occult interests and magical visitors. These describe the sampled towers,
including their random architecture and casting variation.

All 28 roles and 32 appearances were realized. Ancestry counts were human
1,370, goblin 334, dwarf 320, orc 245, elf 208, gnome 94, fairy 68 and cat
126. There were four excess repeat humanoid appearances and 23 excess
repeat distinctive occupations across all 380 floors. The six humanoid personality
counts in Ada–Felix order were 476, 430, 450, 444, 397 and 442.

| Cat count | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Complete towers (38) | 5 | 8 | 4 | 7 | 3 | 4 | 1 | 1 | 2 | 2 | 1 | 0 | 0 |
| Profile targets (10,000) | 1530 | 2065 | 1488 | 1164 | 928 | 749 | 638 | 538 | 398 | 253 | 160 | 82 | 7 |

Every sampled tower placed its full cat target. The median realized cat
count was three. Most profiles (62.5%) request zero to three cats, while
14.4% request seven or more. The 10,000-profile mean category probabilities
closely preserve the intended baseline across floors (for example,
distinguished guests increase from 3.2% on floor 1 to 20.0% on floor 9,
and magical visitors from 2.1% to 15.1%).

The placement audit found zero invalid positions or overlaps with existing
entities. An initial weighted-placement trial temporarily disconnected room
cells on 24 floors when holding all residents stationary, most notably the
entrance route on seed 18. The connectivity check eliminated these initial
disconnections in the repeated 380-floor audit. There are 392 residents in
cells with at most two walkable cardinal neighbors. These can still be reached
and walked around via ordinary routes in the generated initial state.
During play residents and monsters may obstruct one another temporarily.

### Example towers

| Seed | Illustrative composition | Residents | Cats |
| --- | --- | ---: | ---: |
| 35 | Heavily staffed (35 domestic, 15 kitchen, 3 administrative) | 79 | 1 |
| 2 | Social visitor household (19 ordinary, 10 distinguished, 11 magical) | 72 | 3 |
| 27 | Distinguished visitors (15, including gentry and princes) | 62 | 0 |
| 15 | Intellectual and occult visitors (10 scholarly, 9 magical) | 83 | 5 |
| 32 | Cat enthusiast (fondness .91) | 74 | 10 |
| 4 | More moderate household (25 domestic, 14 kitchen, 15 ordinary guests) | 85 | 3 |
| 6 | Dense ground floor (12 humanoids, 4 cats) | 67 | 8 |

Use the inspection tool to see each floor's actual cast. The examples arose
from the same generator and were selected from the cohort after generation.

## Performance and ordinary simulation

Three trials per seed, medians, with all actors active during 50 ordinary
player waits. The C1.2 figures were remeasured immediately before changing
the implementation on the same machine. The first transition is from
floor 1 to floor 2 at tick zero. All four C2 players completed all 50 waits
with 30 HP. Rendering time is excluded from these engine timings.

| Seed | C1.2 startup (s) | C2 startup (s) | C1.2 household population (ms) | C2 population (ms) | C1.2 first transition (ms) | C2 transition (ms) | C1.2 ms/turn | C2 ms/turn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42 | 2.237 | 2.323 | 13.3 | 147.6 | .099 | .088 | 4.84 | 7.06 |
| 78 | 1.734 | 1.791 | 11.5 | 125.5 | .083 | .076 | 4.80 | 7.30 |
| 14 | 1.721 | 1.797 | 11.2 | 121.7 | .066 | .102 | 3.34 | 5.24 |
| 6 | — | 1.970 | — | 125.5 | — | .107 | — | 7.02 |

C2 adds about 56–85 ms to median new-game wall time on the three comparison
seeds. Population planning itself is more expensive because of accessibility
checks, casting and connectivity-preserving placement. Furnishing remains
the largest startup cost. Ordinary decisions increased from 17 to 39, 24
to 49 and 13 to 34 respectively over the 50-turn runs. Total chooser time
rose from 46 to 105 ms, 77 to 146 ms and 42 to 108 ms. Per-decision costs are
similar, approximately 2.7–3.2 ms in C2.

The densely inhabited seed 6 ground floor (16 residents) took 161 ms over
59 decisions in the timed run. A separate cProfile pass recorded 224 ms
in the chooser, of which 52 ms was route-field construction and 36 ms
cached approach queries. Startup connectivity checks took 49 ms under
profiling. One route field per decision and the C1.1 furniture approach
cache remain in use. The larger house therefore increases total decisions
without requiring a new navigation algorithm.

Reproduce these measurements with the existing development tools.

```sh
PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py --seeds 42 78 14 6
PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py --seeds 6 --profile /tmp/household.prof
PYTHONHASHSEED=0 venv/bin/python tools/analyze_household_idle.py --case 6 1 --ticks 100000
PYTHONHASHSEED=0 venv/bin/python tools/analyze_household_idle.py --case 42 8 --demo --ticks 10000
```

In separate ordinary player-wait observations, all 16 seed-6 residents
took a walking action on turn 1. At turn 25, twelve occupied furniture,
with eating, resting and reading observed. At turn 50, seven occupied
furniture, and residents had each visited two to five room IDs. The longest
single measured player wait was the first one at 46 ms, with subsequent
waits bringing the median to 5.2 ms and 90th percentile to 10.2 ms. On seeds
42 and 18 all residents also walked on turn 1, with varied activities and
six and five furniture occupants respectively by turn 50. The player
survived all 50 waits on these ordinary floors. The seed-42 floor-8 demo
player was killed during the eleventh wait by the existing hostile actors.

A longer observation of seed 6 using the existing resident-only diagnostic
held hostiles stationary with the player absent. Over 100,000 ticks,
resident time was 33.9% walking, 12.5% resting, 7.2% eating, 1.0% strolling,
2.0% asleep, 8.2% reading and 35.2% idle. All sixteen residents visited
6–36 distinct rooms, and none spent time at or above the severe hunger or
fatigue threshold. The four cats visited 32–36 rooms each and none read.
The longest stationary interval was 43,375 ticks for a comfort-oriented
elven merchant. The longest idle standing interval in a passage was 300
ticks. An additional 10,000-tick observation of the demo recorded every
resident visiting 3–6 rooms, with walking, eating, reading, sleeping and
resting observed. These histories are particular to the selected seeds.

## Regression checks and remaining work

The full suite passed 178 tests and mypy reported no issues across 107
source files. The regression tests cover deterministic profile and cast,
independent individual streams, appearance frames and hostile separation,
valid placement and circulation, cat limits, ordinary simulation, floor
transitions and save/load. Three physical-state comparisons to the actual
C1.2 tree (seeds 42, 78 and 14) matched geometry, furnishings, decorations,
non-household entities and simulation RNG. An actual C1.2 save taken after
25 ordinary waits loaded with identical resident state under both versions,
including motivations and readiness. The new profile and extended identity
data also survive save/load. Twelve old-vs-new reference renders without
peaceful actors matched pixel for pixel, and affected resident-containing
reference frames were updated.

Next playtests should assess congestion under active monster pursuit, access
to food on busy floors, and how recognizable Bob's preferences are from
visible inhabitants. The current low-density upper floors may reveal less
of their intended category mix in a single visit because the samples are
small. Long seated idle intervals and simultaneous initial decisions are
still possible, especially on the busiest floors. Initial connectivity
cannot guarantee circulation when everyone starts walking. Review ordinary
simulation costs with longer play histories before introducing any scheduling
changes. Occupational duties, social behavior, ownership, additional animals
and eventual replacement of hostile population generation remain future work.
