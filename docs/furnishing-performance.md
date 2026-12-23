# Production placement catalogue performance

See the [furnished game report](furnished-game.md) for the end-to-end gameplay generation benchmark.

December 2026. This is the engine-only production baseline for the selected placement catalogue (method B), with the full ordinary bare-floor accessibility correction. The previous [optimization report](furnishing-optimization.md) records the superseded exhaustive engine and its reduction from 37.888 s to 12.983 s median complete tower generation. The placement experiment measured medians of 12.605 s for that engine and 1.960 s for the original catalogue. The corrected catalogue changes a small number of layouts to preserve ordinary access.

## Method

Same local machine (Intel Core i7-8550U, x86-64, Linux), Python 3.10.12 and NumPy 2.1.0. One process and one worker per measurement with OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS set to one. Standard ten-story geometry, H2 planned intentions, seeds 6, 42, 109, 17, 53, 83, 131, 257, 701 and 20261220. Each isolated run warms up the seed 42 floor 8 workload first.

Architecture generation, preparation/analysis, graph exposure, allocation, room furnishing and final physical record construction are timed. Full tower generation retains all physical floors. The first-floor time includes architecture generation for the entire tower and generation of its first floor. Independent audit, realization, profiling, serialization and memory tracing are outside the wall-clock generation timer. Peak resident memory is the process high-water RSS at completion of generation before the independent audit, measured on Linux. Per-room times include physical record construction. Reported p95 uses the observed value at zero-based index ceil((n−1) × .95) after sorting (ten tower samples make p95 equal to the maximum).

The fair three-way comparison uses one isolated process per tower and rotates old, reference and production invocation order from seed to seed. An initial old/reference pass took longer on this machine (17.248 s and 2.765 s median). Three intervening production runs and one extra reference run provide repeatability and show timing variation. No measurements are pooled across different timed methodologies. One short audit check ran during the rotated sequence, so small timing differences between corrected reference and production should be interpreted cautiously.

## Matched complete towers

| Configuration | Median tower (s) | Min–max (s) | Median first floor (s) | Median peak RSS (MiB) | Max peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Previous optimized production | 14.508 | 12.840–16.222 | 2.289 | 50.47 | 51.55 |
| Corrected experimental catalogue | 2.244 | 1.850–2.481 | .649 | 40.85 | 41.75 |
| Consolidated catalogue | 2.051 | 1.756–2.255 | .603 | 40.16 | 41.14 |

The matched median gives a 7.07× speedup over previous production and about 9% lower wall time than the corrected experimental implementation. Peak RSS is about 10 MiB lower than the old engine. The three other complete production repetitions had medians 1.813, 1.831 and 1.830 seconds, respectively. After removing two unused fields from the physical dataclasses, an additional three complete same-process repetitions of the final engine measured medians of 2.042, 2.082 and 2.007 seconds. All 6,345 room records matched the normalized corrected reference. The rotated comparison and extra isolated-process repetitions preceded that representation-only cleanup. The extra reference repetition had median 2.064 seconds. All production runs yielded exactly the corrected reference layouts. The measured times remain comfortably within the five-second budget. The two-second target is close and sensitive to machine conditions.

| Seed | Previous (s) | Corrected reference (s) | Production (s) |
| ---: | ---: | ---: | ---: |
| 6 | 12.840 | 2.098 | 1.815 |
| 42 | 14.784 | 2.329 | 2.070 |
| 109 | 13.468 | 1.850 | 1.756 |
| 17 | 13.610 | 2.241 | 2.066 |
| 53 | 14.538 | 2.453 | 2.161 |
| 83 | 16.222 | 2.338 | 2.255 |
| 131 | 15.433 | 2.481 | 2.252 |
| 257 | 15.588 | 2.115 | 1.933 |
| 701 | 13.201 | 2.046 | 2.025 |
| 20261220 | 14.478 | 2.248 | 2.035 |

Stage medians over the matched ten towers (seconds). Independently calculated medians need not sum to the total median.

| Stage | Previous | Reference | Production |
| --- | ---: | ---: | ---: |
| Architecture | .354 | .343 | .348 |
| Floor analysis and preparation | .128 | .124 | .125 |
| Graph exposure | .064 | .061 | .060 |
| H2 allocation | .015 | .014 | .014 |
| Local furnishing and physical records | 13.923 | 1.678 | 1.455 |

| Workload distribution | Previous median / p95 / max | Reference median / p95 / max | Production median / p95 / max |
| --- | --- | --- | --- |
| 100 floors (s) | 1.453 / 2.482 / 3.184 | .202 / .330 / .350 | .179 / .288 / .307 |
| 2,115 rooms (ms) | 16.12 / 292.55 / 1,384.45 | 3.65 / 31.27 / 95.91 | 3.30 / 27.45 / 82.08 |

End-to-end aggregate time per object is 20.18, 3.30 and 3.03 ms respectively; per interior tile it is 1.435, .221 and .203 ms. These include the shared architectural work. The earlier engine generated more objects, which contributes to the difference, but occupied areas are closely matched.

## Physical counts and memory

| Quantity across ten towers | Previous | Corrected reference and production |
| --- | ---: | ---: |
| Rooms | 2,115 | 2,115 |
| Interior tiles | 100,481 | 100,481 |
| Furniture objects | 7,145 | 6,733 |
| Occupied interior tiles | 13,721 | 13,783 |
| Vacant rooms | 710 | 719 |
| Ordinarily reachable bare tiles | 86,352 | 86,698 |
| Inaccessible bare tiles | 408 | 0 |

Aggregate realized capacity by activity, calculated outside the timer.

| Activity | Previous | Corrected reference and production |
| --- | ---: | ---: |
| Cooking | 220 | 233 |
| Eating | 1,847 | 1,629 |
| Reading | 462 | 442 |
| Writing | 313 | 328 |
| Sleeping | 463 | 460 |
| Bathing | 372 | 363 |
| Lounging | 944 | 882 |
| Storage | 1,649 | 1,608 |
| Sum | 6,270 | 5,945 |

In a separate maintained same-process run with ten successive towers, production median tower time was 2.014 s and maximum generation RSS was 45.18 MiB. RSS after warmup was 37.99 MiB. After generation, auditing, fingerprint capture and collection for each tower, observed RSS in MiB was 41.97, 43.51, 43.51, 43.51, 44.67, 44.67, 45.18, 45.18, 45.18, 45.18. This is a process measurement that includes retained benchmark metadata and allocator pages. The final three-repetition sequence began at 38.32 MiB and ended at 45.63, 47.26 and 49.01 MiB for each group of ten. The catalogue has room-local lifetime. The production output retains only physical room records. A further twenty-tower timing-only sequence excluded all independent audits and fingerprint capture. It began at 38.11 MiB after warmup, peaked at 43.50 MiB, and ended at 43.50 MiB. Post-release RSS was 42.72 MiB after tower ten and 43.50 MiB for the final four towers. Median generation was 2.045 s. The timing harness still retains small timing records and Python allocator pages, so this measures process memory without establishing an exact live-object bound.

## Controlled scaling probes

Three unprofiled repetitions of each controlled room, time median. All synthetic rooms share a fixed mixed intensity vector (.5, 1, .5, .5, .5, .3, .5, .3) and seed 128, with actual surveyed architecture and reserved endpoints. The natural dense assembly case uses the default H2 vector and stable room seed for tower 257, floor 2, room 11. That case formerly contained 42 physical objects and took 8.32 s in the initial unoptimized baseline. The new method changes its physical result. Each controlled result passed independent ordinary clear-floor reachability.

| Probe | Interior area | Objects | Occupied tiles | Median (ms) |
| --- | ---: | ---: | ---: | ---: |
| Tiny 3×3 | 9 | 3 | 4 | 2.56 |
| Typical 7×7 | 49 | 18 | 26 | 17.54 |
| Large 11×11 | 121 | 21 | 40 | 41.61 |
| Large 21×21 | 441 | 22 | 47 | 196.12 |
| L-shaped | 85 | 16 | 24 | 13.90 |
| Narrow neck | 71 | 6 | 11 | 5.15 |
| Dense natural assembly | 121 | 33 | 63 | 68.90 |

Catalogue compilation grows with feasible anchors and pose count. These probes also vary actual realizations and stopping behavior, so they are descriptive scaling examples rather than a fitted complexity model.

## Profiling

Separate cProfile runs (instrumented timings, not wall-clock benchmarks) for tower 42: 3.619 s cumulative, 234 rooms, 524 successful acquisitions. For the dense natural room, 0.132 s cumulative, nine acquisitions and 33 physical objects.

| Tower 42 function | Calls | Self (s) | Cumulative (s) |
| --- | ---: | ---: | ---: |
| furnish_room | 234 | .021 | 2.738 |
| acquire | 524 | .011 | 1.849 |
| RoomCatalogue.compile | 563 | .364 | 1.334 |
| rectangular_architecture | 23,938 | .098 | .445 |
| demand_weights | 758 | .081 | .490 |
| RoomCatalogue._influence | 2,428 | .313 | .405 |
| room_affordances | 758 | .015 | .305 |
| RoomCatalogue.commit | 524 | .008 | .286 |
| RoomCatalogue.sample | 615 | .006 | .224 |
| RoomAccess initialization | 737 | .021 | .206 |
| grow_assembly | 76 | .005 | .090 |
| RoomAccess.inspect | 950 | .013 | .051 |
| RoomBits.component | 3,557 | .041 | .041 |

Cumulative times overlap hierarchically. Compilation is the principal remaining cost, including candidate geometry, static architectural factors and index construction. Influence propagation is next, followed by current-room affordance evaluation and weighted sampling. Exact validation and connectivity have become modest costs. The dense room's primary costs are compilation (.045 s cumulative), influence (.035), sampling (.025), access-state initialization (.020) and assemblies (.020). Final physical record construction is small relative to search: total floor furnishing cumulative 2.763 s versus inventory 2.738 s in the tower profile.

The production extraction eliminated experimental counters and reporting, removed a redundant ordinary flood where mechanical and ordinary sets are identical, and reused the now-proven complete bare component when checking provisional seating approaches. The corrected reference's physical decisions remain exact. No new performance heuristic or change to weights was introduced.

If profiling under gameplay later calls for more optimization, the promising areas are shared static footprint/perimeter calculations during compilation and repeated field distance computations. Retain stable candidate enumeration and summation order, and use the corrected fingerprints to protect behavior. The current generation cost supports eager production generation, subject to the eventual cost of world integration, graphics and population.

## Repeat measurements

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  venv/bin/python -B tools/benchmark_furnishing.py --repetitions 3 --output /tmp/furnishing.json
venv/bin/python -B tools/benchmark_furnishing.py --timing-only --repetitions 2 --output /tmp/furnishing-memory.json
venv/bin/python -B tools/benchmark_furnishing.py --scaling --repetitions 3 --output /tmp/furnishing-scaling.json
venv/bin/python -B tools/benchmark_furnishing.py --profile-tower 42 --output /tmp/furnishing-tower.prof
venv/bin/python -B tools/benchmark_furnishing.py --profile-room --output /tmp/furnishing-dense.prof
venv/bin/python -m pstats /tmp/furnishing-tower.prof
venv/bin/python -B tools/verify_furnishing.py --benchmark /tmp/furnishing.json
```

For isolated runs, invoke the benchmark once per seed using --seeds SEED. The default multi-seed run measures successive tower generation in a shared process and captures RSS after each independent audit and collection. The JSON output has per-tower stages, per-floor and per-room times, physical counts, capacity, RSS and canonical fingerprints. The three-way migration comparison used temporary snapshots of the previous production engine and read-only corrected reference, with the same generation timer and warmup. Raw comparisons and profiles remain temporary local artifacts. The [verification report](furnishing-verification.md) describes the permanent reference manifest.

## New-game startup after C2

A follow-up profile of generator revision 5 measured complete production
`new_game` after the expanded household population. All ten floors were
created before the player arrived. The largest cost was furnishing, at
roughly 59–66% of startup across seeds 42, 78, 14 and 6. In seed 42's
original profile, 563 catalogue compilations, 2,428 influence field updates
and 758 acquisition demand calculations dominated room-local generation.
Geometry took approximately 13–18% of unprofiled startup.

The follow-up retains the same geometry, furniture candidate ordering and
weights, random streams and household behavior. It reuses footprint distance
fields across furniture kinds, excludes protected footprints during catalogue
mask erosion, reuses computed pose geometry and caches room-intent demand
contributions. Acquisition demand and household opportunities need only
reachable sites, so they use the existing bit-mask reachability algorithm
without computing circulation conflict witnesses. Detailed furnishing assessments in `furnishing.assessment` compute those
witnesses. Production callers use `room_affordances` with an availability-only
return type. The offset-grid hash uses explicit
64-bit integer wraparound and the tile builder converts the raster to Python
integers once.

Five trials per seed and version alternated between the C2 commit
`e7029d2` and the optimized tree in separate processes with
`PYTHONHASHSEED=0`. The table reports medians in seconds, excluding imports
and rendering.

| Seed | Original startup | Optimized startup | Reduction | Geometry before / after | Furnishing before / after | Environment before / after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 42 | 2.562 | 2.111 | 17.6% | .350 / .179 | 1.669 / 1.435 | .123 / .095 |
| 78 | 1.956 | 1.646 | 15.9% | .351 / .164 | 1.148 / 1.045 | .107 / .086 |
| 14 | 2.023 | 1.656 | 18.1% | .303 / .164 | 1.286 / 1.082 | .103 / .079 |
| 6 | 2.262 | 1.721 | 23.9% | .300 / .145 | 1.491 / 1.191 | .104 / .076 |

Household population planning remained approximately .13–.17 s. Catalogue
compilation still accounts for about half of profiled furnishing time and
would be the main target of any further effort. Much of that work is
constructing footprint and perimeter geometry for candidates. These changes
keep the eager generation lifecycle and leave generator revision 5 intact.

Repeat the new-game timings and a startup-only profile with these commands.

```sh
PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py --active-turns 0 --seeds 42 78 14 6 --trials 5
PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py --active-turns 0 --seeds 42 --profile /tmp/startup.prof
```

The corrected furnishing reference matched all 10 towers, 100 floors and
2,115 rooms. A separate comparison with the C2 tree matched complete physical
world, decoration, household profile, resident state and household environment
fingerprints for 12 ordinary seeds and the seed 42 floor-8 demonstration.
All 180 tests passed, including rendering references and the new availability
and hash boundary checks. Mypy passed on 107 source files.
Fifty ordinary player waits on each benchmark seed also produced identical
resident simulation fingerprints, decision counts, elapsed game time and
player HP in both versions.
