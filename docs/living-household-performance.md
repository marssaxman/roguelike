# Household performance and idle behavior — Milestone C1.1

This is the historical C1.1 report. [C1.2](living-household.md) removed
household warm-up entirely, retaining the cached approach optimization.
The measurements and reproduction instructions below describe the C1.1
implementation at commit `e398c02`.

## Implementation

Startup still generates all ten floors, their furnishings, monsters, loot and
initial residents. `GameWorld` now warms the destination on its first arrival
while the floor is suspended and before placing the player. The existing
10,000-tick household-only scheduler rebases outstanding readiness to the
original floor clock. Activation then shifts readiness onto the player's clock.
`household_warmed` persists in the save, including C1 saves, and prevents repeated
warm-up. Unvisited floors retain their initial resident state across save/load.

The household environment caches legal cardinal approaches and base traversal
costs for traversable furnishings, including directly from another furnishing.
It uses the production physical step rules. Decisions still resolve one distance
field and apply dynamic occupancy, reservations, actor-specific costs, capability
and validity. Terrain-mask rebuilding invalidates the environment and snapshots
omit it. Placement identity checks accelerate validity checks while retaining
structural equality for equivalent placements. Candidate ordering, population,
scoring, personality parameters and waits are unchanged.

## Performance

`tools/benchmark_household.py` measures `new_game`, generation phases, the actual
first upward transition to floor 2, collective warm-up of all resident floors,
and 20,000 additional ticks (200 ordinary movement turns) of resident actions
on suspended floor 1 with stationary hostile obstructions. The player is on
floor 2 during this last measurement. Instrumentation wraps production functions
only in the tool. Population time excludes warm-up. Startup includes analysis,
entity placement, FOV, and other overhead outside the named phases.

All times are median wall-clock milliseconds on this machine. C1 (`6d68792`),
deferral alone and approach optimization alone each used three trials per seed.
Approach-only runs used the optimized route code with C1-style eager warm-up
forced by the benchmark's `--eager` option. The combined result uses five repeat
trials because the initial combined batch showed unusually high wall-clock
variation on seed 42. Timed trials ran serially. Independent phase medians need
not sum to the startup median.

| Seed | Configuration | Startup | Startup warm-up | All warm-up | First visit 2 | 20,000 ticks | Chooser time in 20,000 ticks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 42 | C1 | 3,826 | 1,692 | 1,692 | 0.1 | 1,022 | 972 |
| 42 | Deferred | 2,448 | 179 | 1,789 | 312.8 | 1,073 | 1,019 |
| 42 | Approaches only | 3,465 | 1,271 | 1,271 | 0.1 | 728 | 679 |
| 42 | Combined | 2,331 | 134 | 1,235 | 228.3 | 708 | 661 |
| 78 | C1 | 3,264 | 1,577 | 1,577 | 0.1 | 1,265 | 1,224 |
| 78 | Deferred | 2,180 | 476 | 1,591 | 186.2 | 1,333 | 1,288 |
| 78 | Approaches only | 2,805 | 1,110 | 1,110 | 0.1 | 836 | 795 |
| 78 | Combined | 2,027 | 321 | 1,124 | 141.6 | 825 | 786 |
| 14 | C1 | 2,923 | 1,221 | 1,221 | 0.1 | 1,010 | 958 |
| 14 | Deferred | 2,033 | 262 | 1,322 | 252.4 | 1,055 | 999 |
| 14 | Approaches only | 2,607 | 887 | 887 | 0.1 | 649 | 598 |
| 14 | Combined | 1,895 | 156 | 915 | 158.3 | 677 | 625 |

Combined median startup is 35–39% faster. Approach optimization alone cuts
aggregate warm-up by 25–30% and resident decision time during the additional
simulation by about 30–38%. The deferred first-visit cost is now visible.

| Seed | Configuration | Geometry | Furnishing | Environment | Population | All warm-up chooser time |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 42 | C1 | 314 | 1,498 | 86 | 14 | 1,440 |
| 42 | Combined | 320 | 1,506 | 115 | 13 | 987 |
| 78 | C1 | 331 | 1,086 | 74 | 12 | 1,386 |
| 78 | Combined | 326 | 1,071 | 99 | 11 | 939 |
| 14 | C1 | 291 | 1,153 | 71 | 12 | 1,006 |
| 14 | Combined | 283 | 1,169 | 97 | 12 | 698 |

Per-floor median warm-up cost (milliseconds). The tenth floor has no ordinary
household. For floors 3–9 the warm-up itself is timed with the player on another
floor, estimating first-arrival overhead without normal gameplay turns.

| Seed | Configuration | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42 | C1 | 176 | 303 | 194 | 354 | 233 | 150 | 192 | 44 | 29 | 0 |
| 42 | Combined | 134 | 228 | 144 | 248 | 176 | 116 | 132 | 38 | 22 | 0 |
| 78 | C1 | 473 | 188 | 218 | 196 | 269 | 137 | 57 | 10 | 16 | 0 |
| 78 | Combined | 321 | 142 | 160 | 143 | 190 | 106 | 46 | 8 | 14 | 0 |
| 14 | C1 | 232 | 225 | 217 | 213 | 128 | 103 | 69 | 17 | 15 | 0 |
| 14 | Combined | 156 | 158 | 164 | 155 | 107 | 79 | 58 | 12 | 10 | 0 |

A separate `cProfile` trial of seed 42 (all warm-ups plus the additional 20,000
ticks) recorded 3,233 resident actions, 699 decisions and 126,596 approach queries
in both builds. Warm-up alone made 434 decisions. The profile includes furnishing
generation and is separate from the unprofiled timing trials.

| Profiled operation | C1 calls | Combined calls | C1 cumulative seconds | Combined cumulative seconds |
| --- | ---: | ---: | ---: | ---: |
| `HouseholdAI.choose` | 699 | 699 | 4.599 | 2.581 |
| `Routes.approach` | 126,596 | 126,596 | 1.910 | .438 |
| `physical.step_ticks` | 64,188 | 8,874 | 1.127 | .124 |
| `Opportunity.valid` | 100,290 | 100,290 | .701 | .452 |

The cache reduces step-cost calculations by 86% and adds roughly 25–30 ms to
startup environment construction. Furnishing generation (1.1–1.5 seconds) is now
the largest startup component. The chooser still dominates resident simulation,
including candidate scoring and distance-field resolution.

A supplemental benchmark ran 50 ordinary player waits with active hostiles and
residents on the starting floor, three trials per seed. C1 used an untouched
archive of `6d68792`. Every trial completed 50 waits, 5,000 ticks, with player HP
30 and identical numbers of decisions and final resident states. Startup is
excluded from these figures.

| Seed | Decisions | C1 whole turn loop (ms) | Combined (ms) | C1 chooser time (ms) | Combined (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 42 | 58 | 407 | 348 | 216 | 152 |
| 78 | 60 | 423 | 324 | 273 | 176 |
| 14 | 51 | 379 | 282 | 257 | 162 |

## Behavioral equivalence

All four configurations produced identical resident state digests for seeds 42,
78 and 14 after warming every floor, and again after the additional 20,000
ticks. Digests include identity, appearance, position, relative readiness,
activity, destination, route, memory, motivations, personality, pending rates,
progress and scored alternatives. The ordinary gameplay checks also match.
Permanent tests compare deferred and eager states before and after save/load
with nonzero player time, upward and downward first visits (including the
floor-8 start), and returns after time passes elsewhere. Eager-shaped saves
retain their warmed state. Routing tests check cached versus uncached approach
results, changed occupancy, actor speed and direct furniture-to-furniture steps.
Existing furniture removal invalidates the cached environment.

## Idle analysis

The diagnostic `tools/analyze_household_idle.py` constructs the production tower
and warms the selected floor before player arrival. The subsequent observation
uses the production scheduler for 100,000 ticks (1,000 ordinary movement turns)
with hostiles as stationary physical obstructions and the player absent.
Instrumented action intervals are weighted by elapsed ticks, including the
partial boundary intervals. Modes come from the actual AI. Walking includes
journeys toward exploration goals; strolling is the short arrival pause at such
a goal. No diagnostic instrumentation runs in ordinary gameplay.

### What idle looks like

Each location cell is **percent of idle time / percent of total resident time**.
Passage includes corridor rooms, openings, and tiles with no room ID.

| Seed / floor | Idle share | Standing room | Standing passage | Chair | Armchair/couch | Bed | Other furniture |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42/8 demo | 57.6% | 33.7 / 19.4 | 0.6 / 0.3 | 54.3 / 31.3 | 11.3 / 6.5 | 0 / 0 | 0 / 0 |
| 42/1 | 59.6% | 17.0 / 10.1 | 0 / 0 | 82.4 / 49.1 | 0 / 0 | 0.7 / 0.4 | 0 / 0 |
| 78/1 | 60.3% | 10.2 / 6.1 | 0 / 0 | 84.9 / 51.2 | 3.4 / 2.1 | 1.5 / 0.9 | 0 / 0 |
| 14/1 | 43.7% | 41.0 / 17.9 | 0.1 / 0.1 | 52.0 / 22.7 | 6.9 / 3.0 | 0 / 0 | 0 / 0 |

The earlier sampled idle fractions are confirmed. Much of this is sitting or
lying down, particularly on seeds 42 and 78's ground floors. Standing idle in a
passage accounts for less than 0.4% of total person-time in every case. The
longest passage-idle interval is the house guest at (28, 14) on 42/8, 2,700 ticks
(27 turns). The other observed passage intervals are 300 ticks each for the cat
at (29, 20) on 42/8 and the distinguished guest at (11, 4) on 14/1.

### Why residents decide to wait

Primary reasons use the chooser's actual result: a best reachable score at or
below .10, no reachable candidate, or a disrupted journey. Secondary availability
flags are nonexclusive. A fixed activity counts as relevant if its ideal need
relief alone at quality 1 and zero travel exceeds the .10 idle threshold and
the resident has its capability. For each such activity, the analysis checks
valid compatible destinations, whether any are free of occupancy or reservations,
and whether any free candidate is reachable using the actual distance field.
This relevance criterion assesses possible relief; exercise and curiosity-only
walking is covered by the actual best score. Partly blocked destinations may
coexist with a reachable alternative. An initial partial idle action carried
over from warm-up has no captured availability flags.

| Case | Below threshold (% idle ticks) | Disrupted (% idle ticks) | Median best score | P90 best score | Within .02 of threshold (% idle decisions) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 42/8 demo | 98.8 | 1.2 | .045 | .089 | 18.0 |
| 42/1 | 99.8 | 0.2 | .062 | .092 | 27.5 |
| 78/1 | 99.8 | 0.2 | .056 | .092 | 24.3 |
| 14/1 | 99.3 | 0.7 | .051 | .090 | 19.6 |

Every idle selection had a scored reachable alternative. No relevant fixed
activity had all compatible destinations missing or all occupied or reserved.
On 42/8, 83 idle decisions flagged unreachable eating and 28 flagged unreachable
reading. These flags covered 33,000 person-ticks (6.4% of idle time), counting
any affected interval once. Two idle decisions on 14/1 flagged unreachable
eating (600 ticks). Other availability flags were absent. No resident had severe
fatigue (level ≥ .85), and only the goblin scullion on 42/8 had severe hunger,
for 1,262 ticks (12.62 turns). The dominant pattern is low-utility waiting with
needs being satisfied. Widespread starvation or lack of access is unsupported
by these observations.

### Idle episodes and stationary time

An episode is contiguous idle time across scheduled waits, including clipped
intervals at the observation boundaries. Stationary intervals include other
activities at the same physical tile. A prolonged interval is at least 10,000
ticks (100 ordinary movement turns). Duration is ticks with equivalent movement
turns in parentheses.

| Case | Idle episodes | Median | P90 | Longest idle | Prolonged idle | Prolonged stationary | Longest stationary |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42/8 demo | 148 | 3,300 (33) | 7,500 (75) | 9,300 (93) | 0 | 17 | 47,000 (470) |
| 42/1 | 101 | 3,300 (33) | 7,200 (72) | 9,600 (96) | 0 | 10 | 37,950 (379.5) |
| 78/1 | 91 | 3,900 (39) | 7,500 (75) | 9,300 (93) | 0 | 18 | 36,175 (361.75) |
| 14/1 | 74 | 3,150 (31.5) | 7,200 (72) | 9,900 (99) | 0 | 8 | 28,725 (287.25) |

There are no contiguous idle episodes of 100 turns or more. Long stationary
intervals combine repeated activities with waiting at the same tile. A player
may repeatedly see a resident at a dining chair while that resident is eating,
resting and reconsidering needs. The longest standing-idle interval anywhere is
the visiting scholar on 42/8 at (18, 26), 9,300 ticks (93 turns), in an ordinary
room. Prolonged stationary counts amount to about 1.3–3 episodes per resident per
1,000 observed turns.

### Individual histories

Percentages of 100,000 ticks for each resident, in the order **walking / eating /
reading / resting / sleeping / strolling / idle** (W/E/R/Re/S/St/I). Rooms are
distinct room IDs occupied during observation, including corridor rooms. Longest
stationary and standing-idle intervals are in ticks. Typical idle location is
the category with the most idle ticks. A dash for severe need means neither
hunger nor fatigue reached .85 during observation.

#### 42/8 demo

| Resident | Profile | W/E/R/Re/S/St/I (%) | Rooms | Stationary max | Standing max | Typical idle | Severe need (longest ticks) |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| Orc guest | Ada | 17.9/4.5/11.2/5.4/0.0/0.0/61.1 | 4 | 12,775 | 7,500 | chair | — |
| Housekeeper | Felix | 1.4/7.4/0.0/16.2/0.0/0.0/75.0 | 1 | 47,000 | 0 | chair | — |
| Visiting scholar | Basil | 10.6/5.4/1.5/10.8/0.0/0.1/71.6 | 6 | 22,675 | 9,300 | chair | — |
| House cat | Cat | 28.4/9.0/0.0/16.2/0.0/0.5/45.9 | 8 | 8,900 | 3,300 | armchair/couch | — |
| Cook | Ada | 14.8/5.4/12.0/5.4/0.0/0.0/62.4 | 6 | 10,600 | 7,500 | room | — |
| Distinguished guest | Dorian | 23.2/5.4/10.5/7.2/0.0/0.0/53.7 | 8 | 9,475 | 3,600 | chair | — |
| Goblin scullion | Edith | 28.7/5.4/16.5/7.2/0.0/0.1/42.1 | 8 | 7,000 | 5,400 | room | hunger 1,262 |
| House guest | Ada | 14.6/5.3/11.4/5.4/0.0/0.0/63.3 | 3 | 11,375 | 6,000 | room | — |
| Butler | Celia | 29.7/4.5/10.9/10.8/0.0/0.6/43.5 | 8 | 6,800 | 3,900 | room | — |

#### 42/1

| Resident | Profile | W/E/R/Re/S/St/I (%) | Rooms | Stationary max | Standing max | Typical idle | Severe need (longest ticks) |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| Butler | Dorian | 23.0/5.4/8.8/9.0/6.4/0.6/46.8 | 13 | 9,475 | 7,800 | chair | — |
| Cook | Dorian | 32.6/5.4/9.0/9.0/3.2/1.3/39.5 | 25 | 9,775 | 5,700 | chair | — |
| Visiting scholar | Felix | 2.3/8.1/0.0/14.6/0.0/0.0/75.0 | 3 | 37,950 | 0 | chair | — |
| Goblin scullion | Ada | 5.8/8.1/13.7/5.4/0.0/0.0/67.0 | 3 | 20,875 | 1,200 | chair | — |
| House guest | Basil | 13.5/6.3/0.0/10.8/0.0/0.5/68.9 | 10 | 12,175 | 8,100 | chair | — |
| Distinguished guest | Edith | 8.4/7.2/24.0/0.0/0.0/0.1/60.2 | 3 | 7,975 | 3,900 | chair | — |

#### 78/1

| Resident | Profile | W/E/R/Re/S/St/I (%) | Rooms | Stationary max | Standing max | Typical idle | Severe need (longest ticks) |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| House cat | Cat | 54.1/9.9/0.0/21.6/8.9/2.4/3.0 | 40 | 3,400 | 2,100 | room | — |
| Distinguished guest | Felix | 2.1/8.1/0.0/16.2/0.0/0.0/73.6 | 2 | 31,075 | 0 | chair | — |
| Butler | Basil | 9.0/5.4/1.5/9.0/3.2/0.4/71.5 | 8 | 14,875 | 5,400 | chair | — |
| Housekeeper | Felix | 1.8/8.1/0.0/16.2/0.0/0.0/74.0 | 1 | 29,500 | 0 | chair | — |
| House guest | Ada | 6.2/5.8/16.5/5.4/0.0/0.0/66.1 | 3 | 26,575 | 7,200 | chair | — |
| Orc guest | Felix | 4.0/6.3/0.0/16.2/0.0/0.0/73.5 | 3 | 36,175 | 0 | chair | — |

#### 14/1

| Resident | Profile | W/E/R/Re/S/St/I (%) | Rooms | Stationary max | Standing max | Typical idle | Severe need (longest ticks) |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| Distinguished guest | Ada | 11.9/7.2/11.8/5.4/0.0/0.0/63.6 | 3 | 7,900 | 6,300 | room | — |
| House guest | Celia | 39.6/7.2/10.5/10.8/0.0/1.9/30.0 | 32 | 5,600 | 5,400 | room | — |
| House cat | Cat | 58.8/9.9/0.0/19.8/0.0/3.1/8.4 | 34 | 7,400 | 7,200 | room | — |
| Cook | Celia | 48.8/6.3/15.0/9.0/0.0/2.8/18.1 | 33 | 5,600 | 5,400 | room | — |
| Orc guest | Felix | 2.5/7.2/0.0/16.2/0.0/0.0/74.0 | 2 | 28,725 | 0 | chair | — |
| Visiting scholar | Basil | 11.0/7.2/3.0/10.8/0.0/0.2/67.8 | 7 | 11,275 | 6,300 | chair | — |

| Profile | Residents sampled | Mean idle % | Mean walking % | Mean rooms |
| --- | ---: | ---: | ---: | ---: |
| Ada | 6 | 63.9 | 11.8 | 3.7 |
| Basil | 4 | 70.0 | 11.0 | 7.8 |
| Cat | 3 | 19.1 | 47.1 | 27.3 |
| Celia | 3 | 30.5 | 39.4 | 24.3 |
| Dorian | 3 | 46.7 | 26.3 | 15.3 |
| Edith | 2 | 51.2 | 18.6 | 5.5 |
| Felix | 6 | 74.2 | 2.3 | 2.0 |

The contrast is consistent with the configured interests. Felix residents
usually remain at dining chairs and have the lowest walking fraction. Celia
and the cats explore much more, and Ada and Edith spend substantial time reading.
The 42/8 cat was much less mobile than either ground-floor cat, showing that floor
size and circumstances also matter. These are descriptive comparisons of a small
set of seeded individuals. They do not estimate population-wide effects.

### Cost of reconsideration

Actual chooser time excludes diagnostic classification. Consecutive idle
decisions immediately follow another idle decision by the same resident.
“Same world” means the resident's position, blocking positions, reserved
destinations and static opportunity catalogue are unchanged. Small motivation
drift means no level changed by more than .01. The stricter stable subset
satisfies both criteria, has unchanged room memory, and is at most 300 elapsed
ticks later (limiting novelty drift to about .01). These are measurement
criteria, not new simulation parameters.

| Case | All decisions | Idle decisions | Consecutive idle | Same world | Small drift | Stable | Chooser ms | Idle chooser ms | Stable chooser ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42/8 demo | 1,897 | 1,708 | 1,573 | 103 | 835 | 53 | 1638 | 1464 | 44 |
| 42/1 | 1,329 | 1,190 | 1,091 | 310 | 261 | 91 | 3070 | 2743 | 234 |
| 78/1 | 1,348 | 1,204 | 1,116 | 266 | 678 | 156 | 3967 | 3532 | 453 |
| 14/1 | 1,069 | 868 | 801 | 71 | 441 | 30 | 3247 | 2637 | 90 |

Idle selections account for 81–90% of chooser time. Most repeat a prior idle
selection. The stricter stable subset is smaller (3–13% of idle choices), in
part because other residents keep moving. Caching whole decisions until every
blocking position changes would have limited benefit. The score margins and
quiet seated intervals are useful evidence for future reconsideration deadlines
and local occupancy invalidation. No idle scheduling policy was changed.

## Recommendations

- Retain the motivation tuning for now. Playtest visible seated residents,
  especially the Felix profiles, before trying to increase movement.
- Investigate predicting the next meaningful utility threshold crossing,
  and waking when a relevant destination changes availability. Use the traces
  to evaluate behavior changes and passage congestion.
- Furnishing dominates startup. Keep first-arrival costs visible during
  playtesting, particularly the larger warm-ups.
- Consider further candidate-scoring and path-field optimization before
  expanding the population. Avoid tuning the simulation just to reduce computation.

## Historical reproduction and validation (C1.1)

Use the C1.1 source and its original tools from `e398c02` with the existing
virtual environment. The maintained C1.2 tools have different benchmark
options and use ordinary scheduling.

```sh
PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py --trials 5
PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py --eager
PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py --active-turns 50
PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py --seeds 42 --profile /tmp/household.prof
PYTHONHASHSEED=0 venv/bin/python tools/analyze_household_idle.py
PYTHONHASHSEED=0 venv/bin/python tools/analyze_household_idle.py --case 42 8 --demo
```

The benchmarks report trial rows and medians as JSON lines. The idle tool
reports all four cases as JSON lines, with individual summaries, episode lengths,
threshold score distributions, availability flags and decision costs. `--ticks`
changes the observation length. To reproduce C1, extract `git archive 6d68792`
outside the working tree, copy `tools/benchmark_household.py` into the extracted
`tools/`, and run it there with the existing virtualenv's absolute Python path.
The deferral-only batch was measured before the cache edit.

The full suite passed 174 tests with Python warnings treated as errors, and mypy
passed on 106 source files. Both original C1 render and save regressions and the
new lifecycle and route-cache tests passed. An SDL launcher smoke test verified
ordinary seed 78 startup and the seed 42/floor 8 demo, F9, Save and Continue.
Only the selected arrival floor was warmed in each saved tower.
