# Furnishing engine optimization

> Historical report for the superseded exhaustive placement engine. The selected catalogue engine and current measurement commands are documented in [furnishing-performance.md](furnishing-performance.md) and [furnishing-verification.md](furnishing-verification.md). Commands and function names below refer to the earlier checkout.

The selected floor allocator, catalogue, local inventory, candidate search,
scoring, random streams and physical requirements remain the production
mechanism described in [furnishing-engine.md](furnishing-engine.md).
The pre-optimization [performance report](furnishing-performance.md) and
[verification report](furnishing-verification.md) retain the original
consolidation results.

## Independent references and measurement method

Before changing the engine, an executable copy of `src/`, the benchmark tools
and tests was saved under `/tmp/furnishing-opt-reference`. Runs against that
copy use an explicitly selected source directory or the copied benchmark
script. Historical H2 verification continues to use the read-only
`../activity-lab-reference` records. Neither reference is regenerated from
optimized output.

The benchmark uses the original ten seeds (6, 42, 109, 17, 53, 83, 131, 257,
701, 20261220), one worker, one numerical thread, ordinary ten-story
architecture, the production demand model and one seed-42 floor-8 warm-up.
Generation timing excludes independent assessment, physical audits and
canonical result hashing, all of which run after timed generation. Three
repetitions of each smaller workload measure the median for the long
assembly-heavy room (257/2/11) and floors 42/8 and 42/1. The room benchmark
uses the production-assigned vector and room seed directly. The floor
benchmarks use the normal floor API. Profiled executions are separate.

The fresh unoptimized median is 37.888 seconds, with a range of 30.692–45.125
seconds. The earlier 39.20-second result is retained for historical context.
The fresh peak resident process size is 52.22 MiB. Peak RSS includes Python,
NumPy, benchmark metadata, assessment, hashing and allocator arenas.

### Differential evidence

`tools/differential_furnishing.py` records ordered, canonical SHA-256 event
fingerprints from the exact original production engine. The trace covers
55 room workloads, including the complete seed-42 floors 1 and 8, the
assembly-heavy room and three additional constrained and irregular room
scenarios. Each trace includes candidate inspection and its diagnostic
rejection witness and reached component, complete space factors including
ordered quality and conflict changes, pose weights, size summaries,
potential seats, actual draw quantiles and selections, and observed
inventory and placement events. Each workload also compares generation
with full observation against ordinary generation, retaining physical
objects, assembly membership, termination reason and independently assessed
activities. The reference contains 91,626 inspections, 20,788 space scores,
7,650 potential-seat results and 221 selections. Floats are represented
exactly by their round-trip Python representation. Mappings and sets are
canonicalized, while ordered sequences remain ordered.

The complete-tower benchmark's optional `--fingerprint` records an
architecture hash for each floor and exact physical and realized-affordance
hashes for each room, including identity, demand, seed, placement order,
assemblies and termination reason. Comparison reports the first differing
floor, room or trace event. Timing and cache implementation details are
excluded from behavioral fingerprints. These compact records and profile
files live outside the repository.

### Reproduction

Use the same Python environment for both sources. Preserve an executable
copy of the unoptimized source and corresponding benchmark before making
changes. The fingerprint-enabled benchmark script can be copied into the
reference's tools directory without changing its engine.

```sh
venv/bin/python tools/differential_furnishing.py --source /tmp/furnishing-opt-reference/src --output /tmp/reference-trace.json
venv/bin/python tools/differential_furnishing.py --output /tmp/current-trace.json
venv/bin/python tools/differential_furnishing.py --compare /tmp/reference-trace.json --output /tmp/current-trace.json
venv/bin/python tools/benchmark_furnishing.py --assess --fingerprint --output /tmp/current-towers.json
venv/bin/python tools/differential_furnishing.py --compare /tmp/reference-towers.json --output /tmp/current-towers.json
venv/bin/python tools/verify_furnishing.py --reference ../activity-lab-reference --output /tmp/optimized-h2.json
venv/bin/python tools/benchmark_furnishing.py --profile-tower 42 --output /tmp/optimized-tower.prof
venv/bin/python tools/benchmark_furnishing.py --profile-room-from /tmp/current-towers.json --output /tmp/optimized-room.prof
```

## Pass 1 — Exact clearance averaging

A clearance slot is worth 0, the actual binary float produced by Python's
`2 / 3`, or 1. A clear withdrawal position implies a clear immediate slot.
Count the latter two cases directly and look up their original
`statistics.mean`, indexed by total, partial and full slot counts. The
first encounter of a count combination still uses the original exact
summation and final rounding. The 20-slot maximum catalogue perimeter
(2×8) gives 1,770 positive-length combinations across sizes. The 2,048-entry
LRU also bounds unexpected inputs. The cache persists across rooms and towers,
contains only small integer keys and floats, and depends on neither
architecture nor demand. Exhaustive tests compare the hexadecimal float
values for every physically possible count combination, including reversed
slot order. This eliminates the repeated allocations and rational summation
without changing any downstream calculation.

The three local workloads improved from 8.011, 1.691 and 5.347 seconds to
7.472, 1.425 and 4.660 seconds respectively. The historical cohort and every
candidate trace event matched exactly.

The full sample passed the physical audit and all 2,115 room fingerprints.
Median tower time was 33.717 seconds (1.124× faster than the fresh baseline).

## Pass 2 — Immutable geometry and seat relationships

The immutable site now computes and retains its absolute footprint, working
interactions, perimeter, ordered slots and withdrawal positions as needed.
Rectangular footprints and perimeters translate the existing pose offsets.
The caches have the lifetime of a candidate or placed site, and are excluded
from dataclass fields, identity and fingerprints. Conversion to final physical
records creates fresh sites. Candidate caches are collected with the search
state.

A room-space snapshot stores the exposed perimeter of each prior placement
and a reverse index from seat position to the ordered surface directions.
The ordering is the original acquisition order followed by the original
sorted interaction and cardinal direction order. A hypothetical desk or
table supplies a separate set of directions following the prefix. The
prefix index is never mutated by a candidate.

This gave an appreciable improvement in the assembly-heavy case
(7.472 → 5.193 seconds), and smaller improvements on 42/8 (1.425 → 1.361)
and 42/1 (4.660 → 4.075). The ten-tower median was 32.637 seconds.
Individual tower timings were noisier during this pass, including a slower seed-42 run.
The cache also increased process RSS. The full historical, candidate and
tower equivalence checks passed. This geometry representation provides the
foundation for the spatial dependency index in the next pass.

## Pass 3 — Incremental space factors

A successful mechanical inspection establishes reachability of every
mechanically traversable tile. A chair does not remove a tile from this
set, while every other furnishing removes precisely its footprint.
For a fixed room prefix the architectural route, landings and prior
physical objects remain unchanged.

Immediate interactions and exposed perimeters lie one cardinal step from
their object. Withdrawal spaces are at most two steps away. A new table
or desk can affect an existing chair's surface association only through
an adjacent working slot. Crowding and aligned-end exemptions depend on
adjacent occupied cells. Thus, when the exact reached-set invariant holds,
an existing object's quality or route conflict can change only if the
candidate's footprint intersects its two-step Manhattan neighborhood.
The dependency index maps these cells to acquisition indices. A sorted
union visits implicated objects in the original order, so changes and
floating-point sums retain their exact ordering. The new candidate itself
is always scored. If the supplied reached set is different from the
expected prefix component after the candidate's occupancy change, the
entire original prefix is evaluated. This also protects arbitrary
diagnostic contexts and provisional assemblies.

Across the 55-room candidate comparison, the 20,788 scored candidates
would originally reconsider 97,343 prior objects. The index recomputes
15,728 of them (83.84% reduction). 12,960 candidates require zero prior
recomputations, 4,247 require one, 1,860 require two, and 1,721 require three
or more (maximum 18). Every complete space factor and ordered change
record matches, including fallback and the candidate-specific surface
index. The historical cohort and the ten-tower fingerprints also match.

The initial full-tower median was 33.014 seconds versus 32.637 after
pass 2. The smaller benchmark medians were 5.335, 1.409 and 4.192
seconds. This pass's wall-clock effect is sensitive to environmental
noise, so direct scoring-cost measurements are used to assess its value.

A subsequent interleaved pass-2/pass-3/pass-3/pass-2 run instrumented just
the score and context-construction methods, with identical score counts.
Combined median score/context times fell from 0.657 to 0.488 seconds for
the assembly-heavy room, 0.344 to 0.336 for 42/8, and 0.912 to 0.839
for 42/1. Total local wall times in those runs were approximately
5.203 → 5.049, 1.357 → 1.371 and 4.053 → 4.016 seconds. This directly
measures the additional index construction cost and confirms savings for
crowded prefixes, supporting retention of the conservative index.

## Pass 4 — Integer mechanical connectivity

`RoomBits` maps interior tiles into a rectangular integer grid with a
one-bit zero padding column after each row. Holes and exterior tiles are
excluded from the allowed mask. Horizontal shifts by one bit and vertical
shifts by the stride, intersected with the allowed mask, describe precisely
the cardinal graph without row wraparound. A flood returns the component
of its supplied root, including empty or disconnected subsets.

Mechanical candidate validation uses this representation. Each fixed
room-access prefix builds the mapping and free mask, and candidates
subtract their footprint. If the entire remaining mask is reached, the
already available coordinate set is the exact reached set. Otherwise it is
decoded and the same ordered legality tests identify missing required
faces, endpoints and isolated floor, preserving diagnostic witnesses.
The ordinary circulation witness BFS and actual route calculations are
still coordinate traversals. Chairs remain in the mechanically free
mask. The ordinary network excludes chairs.

Exhaustive 3×3 subset and root tests and deterministic irregular masks
compare exact reached components against the coordinate traversal, including
absent roots and disconnected regions. The candidate trace and all 425
historical rooms match the original.

After pass 4 the full-tower median was 21.995 seconds, a 1.501×
incremental speedup. All ten towers and their 2,115 rooms matched.
The dedicated small workload medians were 4.183, 0.912 and 2.773 seconds.
The seed-42 profile dropped from the original 134,512 coordinate floods
to 54,178, with 80,334 candidate component calculations replacing them.
These bitboard floods consumed 0.904 seconds of profiled self time.
The remaining coordinate floods consumed 8.534 seconds of self time.
The profile of the assembly-heavy room still attributed 4.694 seconds
cumulatively to 18,046 coordinate floods, 3.208 seconds cumulatively to
ordinary criticality tests alone. This motivates specializing the
ordinary endpoint and assembly queries.

## Pass 5 — Ordinary circulation and assembly seating

The ordinary graph excludes every furnishing, including mechanically
passable chairs. Its endpoint requirement is weaker than complete
ordinary connectivity. An ordinary network still computes the original
BFS witness, including the original predecessor and route order, when
preparing the fixed prefix. Critical-point removal and subsequent
endpoint queries use exact masks and can terminate when every required
endpoint is reached. If one or more endpoints are unreachable, the flood
runs to completion and decodes the actual missing set.

Potential assembly seats need the component of the first required endpoint
after removing the primary footprint. The prior ordinary clear mask, room
mapping, root and endpoint masks are shared across primary candidates.
Seats in that component outside required endpoints have an ordinary
approach via their predecessor. Endpoint preservation is checked by
removing each seat and running the specialized flood. In the disconnected
prefix case the original criticality semantics are preserved. The actual
member-placement check likewise obtains the exact component after removing
the prospective chair, without building unneeded predecessors. The
space and circulation contexts are shared across sizes of the same
assembly. The next seat or acquisition creates a fresh prefix.

The per-point criticality and component tests were checked against
coordinate BFS on exhaustive 3×3 subsets and endpoint pairs, and the
potential-seat result against the original algorithm on constrained
layouts. The 7,650 traced potential-seat results and all candidate and
final physical comparisons agree exactly.

The resulting tower median was 16.903 seconds (1.301× incremental).
The assembly-heavy room fell from 4.183 to 1.494 seconds. The complete
tower profile's coordinate flood count fell from 54,178 to 5,336, with
self time falling from 8.534 to 0.790 seconds. Potential-seat cumulative
time fell from 8.060 to 1.652 seconds. The expensive-room profile alone
fell from 18,046 to 170 coordinate floods, with 42,367 bitboard calls
performing the mechanical and ordinary queries. The new potential-seat
cumulative time was 0.569 seconds (previously 4.508). A collective
low-link articulation-point implementation was considered, but the simple
endpoint floods are fast and the remaining cost does not justify the
additional graph machinery. No approximate local connectivity shortcut
was introduced.

## Pass 6 — Remaining candidate construction

The profile after pass 5 identified candidate-space scoring (9.809 s
cumulative in the profiled seed-42 tower), candidate inspection (6.027 s),
and recurring construction of interaction and withdrawal geometry.
The next changes keep ordered relative slot offsets on the immutable
pose. Translating these offsets preserves the exact original slot order.
A successful inspection primes the immutable rectangular site's footprint
and interaction caches with values already calculated by inspection.
Cache entries are derived from immutable geometry and do not enter
physical or diagnostic dataclass fields.

Candidate surface-to-seat contributions need to be constructed only if an
affected prior object is a chair. The candidate scoring callback immediately
constructs the weighted candidate in enumeration order, eliminating the
intermediate site-keyed map, repeated hashes and replacement of each
weighted dataclass. The pure spatial weight of an immutable weighted site
is cached on that object. The original floating-point expression and
summation order are preserved, including the assembly seating multiplier.

All candidate events, historical results and ten towers match. The three
local medians were 1.380, 0.649 and 1.979 seconds. Median complete-tower
time fell to 14.782 seconds. The separate profile's space-scoring cumulative
time fell from 9.809 to 6.597 seconds, and total profiled self time from
27.279 to 23.122 seconds.

### Attempted bitboard clearance counting

A separate temporary implementation counted the immediate and withdrawal
slots of rectangular candidates by deriving directional edge masks from
their footprints. It retained the exact slot denominator, chair and
landing semantics and numerical lookup. Deterministic checks of slot
counts across catalogue poses and irregular masks passed, as did all
three small workload fingerprints. However, its three repeated workload
medians were 1.597, 0.772 and 1.946 seconds, versus 1.380, 0.649 and 1.979
before the attempt. The extra mask construction and dispatch eliminated
the benefit on two of the three workloads. It was discarded before the
expensive full-cohort run, and neither its code nor its specialized tests
enter the retained engine.

### Further exact prefix reuse and bounded distances

Remaining profiled calls included 3,007 room-access constructions and
8,200 bounded coordinate distance searches for range-to-table affinity
(1.065 seconds cumulative). The final refinement reuses the complete
room-access prefix, including static wall support and its ordinary
witness, between size alternatives. The state belongs to one acquisition,
and its candidate component is reset at every inspection. Prefix
legality booleans are calculated once. A new prefix uses a bitboard for
its mechanical component when no predecessors or distances are requested.

Range affinity needs distances only to the range working faces, within
five cardinal steps of the usable table perimeter. A room-local
multi-source bitboard expansion obtains the exact distance at which
each requested face first enters the reached set. The walkable mask
matches the original query, including passable chairs, and the
candidate footprint is removed before expansion. Direct callers without
a shared mask can still use the coordinate search. The original order of
range influences and their exact distance-dependent weights is preserved.
The test compares the bounded distances on randomized irregular masks
against the original multi-source BFS.

The final refinement passed the full historical, candidate and tower comparisons. Its ten-tower median was 12.983 seconds. The smaller workloads were noisier. The first three-repetition probe gave 1.278, 0.650 and 1.858 seconds, and the retained-pass repeat gave 1.412, 0.667 and 2.053 seconds. The matched complete-tower reduction supports retention.

## Complete matched performance results

| Pass | Median tower (s) | Incremental speedup | Cumulative speedup | Peak RSS (MiB) | Equivalence |
| --- | ---: | ---: | ---: | ---: | --- |
| Unoptimized | 37.888 | 1.000× | 1.000× | 52.22 | Reference |
| 1 — Clearance mean | 33.717 | 1.124× | 1.124× | 52.44 | Exact |
| 2 — Site and seat geometry | 32.637 | 1.033× | 1.161× | 57.61 | Exact |
| 3 — Incremental space factors | 33.014 | 0.989× | 1.148× | 57.79 | Exact |
| 4 — Mechanical bitboards | 21.995 | 1.501× | 1.723× | 57.41 | Exact |
| 5 — Ordinary/assembly bitboards | 16.903 | 1.301× | 2.241× | 57.63 | Exact |
| 6 — Candidate construction | 14.782 | 1.144× | 2.563× | 56.14 | Exact |
| 6 continued — Prefix/distance reuse | 12.983 | 1.139× | 2.918× | 55.18 | Exact |

Each retained pass ran the same ten complete towers, 24 historical H2 floors and full candidate trace, plus focused unit/regression tests. All 100 floors and 2,115 rooms of each complete sample passed the independent audit, and each sample has the same 7,145 objects and total occupied area. The assembly-heavy room and both floor benchmark workloads ran three times. The initial pass-3 full median is within the observed timing variation of pass 2. Interleaved method measurements isolate its actual scoring benefit. Peak memory increased by 2.96 MiB (about 5.7%) overall, with the largest intermediate peak 57.79 MiB. Only the bounded exact mean cache is global. Immutable site and pose values, per-acquisition spatial indices, and ordinary/seat masks live with their owning objects or search context. Final physical records omit candidate evidence.

| Pass | 257/2/11 (s) | 42/8 (s) | 42/1 (s) | Tower 42 (s) | Tower range (s) |
| --- | ---: | ---: | ---: | ---: | --- |
| Unoptimized | 8.011 | 1.691 | 5.347 | 38.251 | 30.692–45.125 |
| 1 — Clearance mean | 7.472 | 1.425 | 4.660 | 33.627 | 27.320–40.431 |
| 2 — Site and seat geometry | 5.193 | 1.361 | 4.075 | 38.386 | 25.181–39.701 |
| 3 — Incremental space factors | 5.335 | 1.409 | 4.192 | 31.699 | 26.636–36.881 |
| 4 — Mechanical bitboards | 4.183 | 0.912 | 2.773 | 20.905 | 17.596–26.332 |
| 5 — Ordinary/assembly bitboards | 1.494 | 0.784 | 2.204 | 17.039 | 13.635–18.130 |
| 6 — Candidate construction | 1.380 | 0.649 | 1.979 | 15.032 | 11.505–17.615 |
| 6 continued — Prefix/distance reuse | 1.412 | 0.667 | 2.053 | 14.549 | 11.210–14.549 |

For the following distributions, p95 is inclusive linearly interpolated. There are 100 floors and 2,115 rooms for each row. Floor time includes local architecture preparation and allocation. Room time covers local search. Architecture, independent assessment and audit are outside room timing.

| Pass | Floor median / p95 / max (s) | Room median / p95 / max (s) |
| --- | --- | --- |
| Unoptimized | 3.850 / 6.871 / 12.681 | 0.025 / 0.799 / 7.847 |
| 1 — Clearance mean | 3.450 / 6.321 / 11.643 | 0.022 / 0.685 / 7.482 |
| 2 — Site and seat geometry | 3.364 / 6.178 / 10.971 | 0.024 / 0.698 / 6.563 |
| 3 — Incremental space factors | 3.424 / 5.890 / 9.324 | 0.025 / 0.711 / 5.199 |
| 4 — Mechanical bitboards | 2.146 / 4.250 / 6.576 | 0.018 / 0.474 / 4.188 |
| 5 — Ordinary/assembly bitboards | 1.731 / 2.639 / 3.982 | 0.017 / 0.340 / 1.555 |
| 6 — Candidate construction | 1.488 / 2.457 / 3.364 | 0.016 / 0.298 / 1.370 |
| 6 continued — Prefix/distance reuse | 1.301 / 2.193 / 2.880 | 0.014 / 0.252 / 1.386 |

### Final times by master seed

| Seed | Fresh baseline (s) | Final (s) | Speedup |
| ---: | ---: | ---: | ---: |
| 6 | 30.692 | 11.894 | 2.58× |
| 42 | 38.251 | 14.549 | 2.63× |
| 109 | 36.432 | 12.962 | 2.81× |
| 17 | 36.522 | 12.649 | 2.89× |
| 53 | 37.525 | 13.812 | 2.72× |
| 83 | 41.464 | 13.553 | 3.06× |
| 131 | 38.794 | 13.004 | 2.98× |
| 257 | 45.125 | 13.477 | 3.35× |
| 701 | 33.416 | 11.210 | 2.98× |
| 20261220 | 40.248 | 12.796 | 3.15× |

### Median stages per complete tower

| Stage | Baseline (s) | Final (s) |
| --- | ---: | ---: |
| Tower architecture | 0.3081 | 0.3578 |
| Floor architectural analysis | 0.1134 | 0.1150 |
| Graph exposure | 0.0558 | 0.0597 |
| Activity allocation | 0.0127 | 0.0132 |
| Local furnishing | 37.3502 | 12.3912 |
| Final record construction | 0.0043 | 0.0046 |
| Optional realized assessment | 0.0746 | 0.0610 |
| Independent audit | 0.0614 | 0.0649 |

The final median is 2.918× faster than the unoptimized production reference, and the maximum tower time in this sample is 14.549 seconds. The dominant stage is still room-local search. The timing targets under ten seconds and under five seconds have not been achieved. Eager generation is substantially more practical than before, but startup would still take long enough to be noticeable. These measurements support further targeted work before relying on eager whole-castle generation for ordinary gameplay.

## Final profiling

The final seed-42 tower profile recorded 20,753,995 calls and 20.890
seconds of summed profiled self time (root cumulative 21.608 seconds).
The original consolidation profile recorded 67,995,062 calls and 66.445
seconds of profiled self time. These are instrumented cost attributions.
The unprofiled timings above are the wall-clock comparisons.

| Function | Original calls | Original self / cumulative (s) | Final calls | Final self / cumulative (s) |
| --- | ---: | ---: | ---: | ---: |
| `placement.evaluate_poses` | 1,992 | .034 / 52.891 | 1,992 | .009 / 15.193 |
| `geometry.legal_rectangular_sites` | 1,992 | .664 / 49.167 | 1,992 | .565 / 15.140 |
| `geometry.RoomAccess.inspect` | 194,287 | 2.307 / 21.143 | 194,287 | 1.641 / 5.499 |
| `space.RoomSpace.score` | 75,817 | .960 / 27.382 | 75,817 | 1.041 / 6.511 |
| `space.clearance_quality` | 284,400 | 2.827 / 24.264 | 117,377 | 1.085 / 3.859 |
| `model._walk` | 134,512 | 22.047 / 23.904 | 2,329 | .358 / .387 |
| `connectivity.RoomBits.component` | — | — | 206,370 | 2.247 / 2.247 |
| `assemblies.build_assembly` | 80 | .056 / 23.731 | 80 | .048 / 6.419 |
| `assemblies.potential_seats` | 18,897 | .202 / 7.799 | 18,897 | .014 / 1.616 |
| `circulation.ordinary_network` | 22,961 | .220 / 4.285 | 2,309 | .025 / .381 |
| `circulation.OrdinaryNetwork.critical` | 126,820 | .189 / 3.890 | 4,403 | .007 / .053 |
| `statistics.mean` | 219,268 | .539 / 8.313 | 2,137 | .008 / .122 |
| `geometry.RoomAccess.__init__` | 3,007 | .069 / 1.085 | 1,545 | .040 / .612 |
| `geometry.nearby_steps` | 8,200 | .889 / .979 | 334 | .022 / .024 |
| `connectivity.RoomBits.distances_to` | — | — | 7,866 | .061 / .079 |
| `inventory.decision_weights` | 764 | .137 / 2.601 | 764 | .134 / 1.609 |
| `inventory.feasible` | 3,992 | .040 / 1.061 | 3,992 | .038 / .425 |
| `activities.room_affordances` | 764 | .015 / .388 | 764 | .015 / .295 |

Cumulative time includes descendants and cannot be added across nested rows.
The identical candidate enumeration, inspection, scoring, assembly and
inventory counts provide an additional check that the optimization
preserves the full search. The increased number of bitboard floods reflects
cheap exact component and endpoint tests, including potential seats for
which the old network used a witness to avoid a coordinate flood.

The final assembly-heavy room profile performed 1,580,119 calls in 1.956
seconds of profiled self time, versus the original 11,127,158 calls and
13.454 seconds. It performed all 14,555 inspections and 4,480 candidate
scores, and all 4,026 potential-seat queries. The 22,577 original coordinate
floods fell to 63 coordinate floods plus 42,420 bitboard component calls.
Its remaining cumulative costs include 0.576 seconds in potential seating,
0.549 in space scoring, and 0.409 in inspection. The original and final
profiled root cumulative times are 13.527 and 1.999 seconds.

Earlier-pass profiles of this same room isolate the numerical and geometry
effects. After the exact mean lookup, the standard library mean calls fell
from 17,792 (0.729 s cumulative) to 333 (0.022 s). A warmed synthetic loop
over all 1,770 count combinations, repeated 50 times, measured 2.159 s for
88,500 original means and 0.032 s for the same number of lookups. There
were 88,500 hits and 1,770 initial misses. This microbenchmark isolates
the lookup cost and does not represent a complete clearance calculation.
The pass-2 profile reduced `space.slots` from 165,630 calls and 3.284 s
cumulative after pass 1 to 4,257 calls and 0.168 s. The original repeated
seat-direction scan had 3.626 s cumulative cost after pass 1, while the
pass-2 reverse index had 0.228 s cumulative cost. Overall room-space
scoring fell from 4.931 to 1.119 s in those profiles. The total geometry
cache footprint is represented by process RSS in the pass table, as
individual Python allocator measurements would alter the timing path.

### Next optimization decisions

1. Candidate legality and clearance scoring remain the largest local
   furnishing costs. Investigate sharing additional invariant footprint,
   interaction and wall geometry over an entire room's generation, with
   measured bounds on peak memory. The present scope is predominantly
   pose, site or acquisition lifetime. The unchanged candidate count
   implies even small per-candidate savings accumulate across the tower.
2. Profile the allocation of temporary occupied-cell mappings, spatial
   factors and candidate records more closely. Incremental scoring already
   avoids over 83% of prior-object recomputations in the trace sample.
   Further elimination of data copying or repeated immutable geometric
   transformations is a better first investigation than the discarded
   bitboard slot counting approach. Retain exact coordinate and numeric
   fallbacks for unusual diagnostic contexts.
3. The long assembly-room tail still spends a substantial proportion of
   its local time examining ordinary seat options, but the absolute cost
   of the simple bitboard method is much smaller now. Measure repeated
   ordinary mask queries within one acquisition before deciding whether
   more sophisticated endpoint-separating articulation calculations offer
   a worthwhile gain.
4. Architectural planning, activity allocation, independent affordance
   evaluation and final physical record construction account for small
   absolute times. Continue to prioritize candidate search.

## Final verification

- The complete standard suite passed all 108 tests, including the Tower
  Lab worker, UI navigation, replay/cancellation and existing gameplay
  tests. Mypy passed the standard 92 source files and both benchmark
  and differential tools.
- Every retained pass reproduced all 20 historical H2 primary floors and
  four independent furnishing-seed replications (425 rooms). The
  final working-tree rerun also passed. The historical comparator permits
  the existing exposure tolerance of 1e-15, with an actual maximum
  exposure error of zero. All other compared fields matched exactly.
- The separate archived-engine assembly replay independently checked
  the original physical placements, terminal decisions and membership of
  152 coordinated assemblies across 425 rooms. All matched.
- All 55 differential workloads and 91,626 candidate inspection events,
  including rejection witnesses and reachable components, matched.
  All 20,788 full space scores, 7,650 potential-seat sets, candidate
  weight sequences, inventory events and selections matched. Each
  workload also checked physical equality between observed and
  unobserved generation. No numerical tolerance was used for these
  differential comparisons.
- The complete ten-tower sample, 100 floors and 2,115 rooms, matched the
  unoptimized reference exactly after each retained pass. Independently
  measured physical and circulation invariants passed. A final generation
  of all ten towers with both floor and room order reversed also audited
  successfully and matched the unoptimized forward-order architecture,
  physical, assembly, intention, seed and realized-affordance hashes.
- Tower Lab's headless SDL software rendering generated a screenshot of a
  narrow furnished room and its inventory replay and inspector. The
  image was visually inspected. The normal UI tests exercised
  navigation, worker restart and cancellation. An interactive desktop
  session was unnecessary for this check.
- The source-tree comparison against the preserved unoptimized copy
  shows changes limited to the furnishing package. The active gameplay
  generation code, architecture, allocator, furniture vocabulary and
  random streams retain their existing implementations.

### Additional verification commands

```sh
bash test.sh
./check.sh
./check.sh tools/benchmark_furnishing.py tools/differential_furnishing.py
venv/bin/python -B tools/verify_reference_assemblies.py --reference ../activity-lab-reference --production /tmp/optimized-h2.json
venv/bin/python tools/benchmark_furnishing.py --assess --fingerprint --reverse-order --output /tmp/reversed-towers.json
venv/bin/python tools/differential_furnishing.py --compare /tmp/reference-towers.json --output /tmp/reversed-towers.json
SDL_VIDEO_DRIVER=dummy SDL_VIDEODRIVER=dummy PYTHONPATH=src venv/bin/python tower_lab.py --scenario narrow --activities 0 1 0 0 --inventory-seed 29 --decision 2 --screenshot /tmp/tower-lab.png
```

The execution records, isolated executable unoptimized reference,
individual pass checkpoints, canonical traces and profile files are
available in the temporary workspace directories
`/tmp/furnishing-opt-reference`, `/tmp/furnishing-opt-pass1` through
`/tmp/furnishing-opt-pass7`, and `/tmp/furnishing-opt-results`.
The unsuccessful slot-mask candidate is separately preserved at
`/tmp/furnishing-opt-discarded-clearance`. These temporary results
are useful for further local investigation. The production implementation
and tests are independent of these directories and the historical
reference.
