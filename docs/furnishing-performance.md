# Production furnishing performance baseline

This is a pre-optimization baseline for the selected production engine. The full historical H2 cohort reproduced exactly before timing. The ordinary game pipeline has not been switched over.

## Method

The reusable headless tool `tools/benchmark_furnishing.py` uses the ordinary 50×50, box-size 8, ten-story tower generator, the production geometry stream, full floor analysis with exterior approach and summit support, the production activity lottery, independent local furnishing streams, and compact final room records. It furnishes all rooms on every floor, including the summit. No renderer, simulation, gameplay entities, cached results, parallel execution or historical allocation override enters the timed path.

The environment was Linux x86-64 (kernel 5.15.0-208, glibc 2.35), Intel Core i7-8550U, approximately 38 GiB RAM, Python 3.10.12 and NumPy 2.1.0. BLAS/OMP/MKL threads are restricted to one before NumPy import. The process warmed up by furnishing seed 42 floor 8, discarded that output, then generated ten distinct complete towers sequentially: master seeds 6, 42, 109, 17, 53, 83, 131, 257, 701 and 20261220. Each was measured once at fixed settings; this measures variation between towers rather than repeated clock precision for one seed. No competing long-running furnishing jobs were scheduled during the baseline. Occasional lightweight editing and static checks occurred in the same environment.

Wall-clock `perf_counter` measures stages. The local stage includes the original inventory and placement calculations and required per-acquisition affordance measurements. Final record construction is measured separately. Independently evaluate every room once after the timed generation, then audit each furnished floor's physical legality and mechanical and ordinary connectivity. Counts, optional evaluation and validation are outside the generation timer. The one-line per-floor progress messages and small measurement overhead remain in the tower elapsed time. Memory is Linux `ru_maxrss`, the process lifetime peak resident size, not a per-room allocator measurement.

```sh
venv/bin/python tools/benchmark_furnishing.py --assess --output /tmp/furnishing-benchmark.json
venv/bin/python tools/benchmark_furnishing.py --profile-tower 42 --output /tmp/furnishing-tower42.prof
venv/bin/python tools/benchmark_furnishing.py --profile-room-from /tmp/furnishing-benchmark.json --output /tmp/furnishing-expensive-room.prof
venv/bin/python tools/benchmark_furnishing.py --count-floods-from /tmp/furnishing-benchmark.json --output /tmp/furnishing-flood-inputs.json
venv/bin/python -m pstats /tmp/furnishing-tower42.prof
```

The JSON includes the precise per-floor and per-room times, count summaries, seeds and local activity vectors for reproducing an expensive room. The profile files and large per-room dump remain temporary development artifacts. Use `sort cumulative`, `sort time`, `stats 30` and `callers` in pstats to inspect the measured call graph. Profile timings include instrumentation overhead and are distinct from the baseline wall times.

## Complete tower timings

| Master seed | Rooms | Interior tiles | Objects | Occupied tiles | Empty rooms | Generation seconds |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 171 | 8,675 | 623 | 1,200 | 48 | 31.60 |
| 42 | 234 | 10,965 | 770 | 1,540 | 82 | 38.70 |
| 109 | 190 | 9,260 | 655 | 1,226 | 57 | 36.97 |
| 17 | 196 | 9,520 | 642 | 1,266 | 65 | 38.23 |
| 53 | 238 | 11,402 | 773 | 1,524 | 74 | 39.70 |
| 83 | 191 | 9,381 | 752 | 1,396 | 58 | 45.55 |
| 131 | 245 | 11,361 | 788 | 1,506 | 87 | 41.86 |
| 257 | 234 | 10,377 | 795 | 1,471 | 86 | 46.45 |
| 701 | 191 | 8,909 | 635 | 1,199 | 59 | 33.81 |
| 20261220 | 225 | 10,631 | 712 | 1,393 | 94 | 41.22 |
| **Total** | **2,115** | **100,481** | **7,145** | **13,721** | **710** | **394.09** |

All 100 floors passed the independent physical audit, including 2,115 rooms. Typical complete tower time is **39.20 seconds** (median), range 31.60–46.45 seconds, interpolated p95 46.04 seconds. Peak observed process RSS was 51.29 MiB, with sampled lifetime peaks 47.55–51.29 MiB. The memory measure includes Python, NumPy, architecture, current records, allocator arenas and accumulated lightweight benchmark metadata.

### Per-stage time, seconds per complete tower

| Stage | Median | Minimum | p95 | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Tower architecture | .325 | .282 | .437 | .438 |
| Floor analysis and preparation (10 floors) | .115 | .094 | .130 | .131 |
| Graph exposure | .0568 | .0398 | .0696 | .0716 |
| Activity allocation | .0128 | .0116 | .0136 | .0139 |
| Local furnishing | 38.620 | 31.157 | 45.466 | 45.910 |
| Final physical record construction | .00454 | .00396 | .00518 | .00519 |
| Optional final realized assessment | .0763 | .0652 | .0949 | .0999 |
| Independent final audit | .0637 | .0556 | .0895 | .0971 |

The local stage consumed 388.65 of 394.09 elapsed generation seconds, or 98.6%. The graph and assignment stages together consumed about 0.69 seconds across all ten towers. The final record construction stage is small. Optional final assessment also contributes little relative to local search. It remains independently callable rather than required during floor construction. These results suggest focusing performance research on the selected local algorithm.

### Distribution across floors and rooms

| Observation | n | Median (s) | Minimum | p95 | p99 | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full tower generation | 10 | 39.20 | 31.60 | 46.04 | 46.37 | 46.45 |
| Floor generation including preparation | 100 | 4.048 | .119 | 7.178 | 10.148 | 13.291 |
| Room-local generation | 2,115 | .0252 | .00022 | .8557 | 2.227 | 8.320 |
| Nonempty room-local generation | 1,405 | .0914 | .00191 | 1.194 | 2.479 | 8.320 |
| Physical room record construction | 2,115 | .00002 | <.00001 | .00006 | .00009 | .00020 |

Percentiles use inclusive linear interpolation. Ten complete towers are a small sample, so the high tower percentiles are descriptive rather than stable estimates of a tail probability. The large difference between the typical room and expensive rooms reflects variable room size, activity mixture and number of acquisitions. The slowest measured room was tower 257 floor 2 room 11, 121 interior tiles, 42 physical objects, 8.32 seconds; the exact room seed was 2219868480. This room is the dedicated expensive-room profile. Its intended eating intensity is substantial, with smaller reading and lounging demand. A complete tower profile uses seed 42, close to the median baseline with 234 rooms.

Elapsed generation by floor (seconds). These timings exclude the shared tower architecture pass and final audit/assessment.

| Seed | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 4.45 | 4.17 | 4.80 | 4.33 | 3.59 | 3.92 | 1.95 | 2.27 | 0.77 | 1.06 |
| 42 | 5.54 | 3.86 | 5.42 | 4.43 | 5.20 | 2.61 | 4.49 | 1.67 | 4.22 | 0.91 |
| 109 | 4.17 | 4.54 | 2.42 | 4.66 | 3.25 | 3.05 | 3.66 | 5.46 | 4.69 | 0.78 |
| 17 | 3.18 | 5.44 | 7.14 | 5.54 | 5.87 | 1.80 | 6.45 | 1.45 | 0.80 | 0.12 |
| 53 | 5.65 | 6.73 | 5.76 | 5.20 | 2.62 | 1.93 | 5.10 | 2.16 | 1.99 | 2.21 |
| 83 | 8.13 | 5.44 | 5.14 | 8.64 | 5.34 | 5.18 | 3.01 | 3.26 | 0.52 | 0.46 |
| 131 | 5.19 | 4.10 | 4.83 | 2.73 | 5.31 | 3.90 | 10.12 | 2.65 | 2.58 | 0.15 |
| 257 | 4.45 | 13.29 | 6.03 | 4.65 | 4.47 | 5.01 | 4.14 | 2.04 | 1.32 | 0.73 |
| 701 | 7.82 | 3.86 | 2.70 | 2.05 | 3.69 | 4.51 | 2.87 | 3.18 | 1.60 | 1.21 |
| 20261220 | 3.64 | 5.03 | 6.18 | 4.84 | 4.74 | 2.67 | 4.00 | 3.50 | 4.17 | 2.14 |

## Profiling findings

Two independent `cProfile` runs used the same production path, without optional final assessment or validation. The complete seed-42 tower recorded 67,995,062 calls (67,856,255 primitive) and 66.45 seconds of summed profiled self time. The longest baseline room recorded 11,127,158 calls (11,119,000 primitive) and 13.45 seconds of summed profiled self time. The root cumulative times were 67.64 and 13.53 seconds respectively. Instrumented times are substantially above the uninstrumented 38.70 and 8.32 second baselines, and should be read as cost attribution. Cumulative times include descendants and overlap other rows. Self time counts the function body only.

| Function, complete tower | Calls | Self s | Cumulative s |
| --- | ---: | ---: | ---: |
| `inventory.furnish_room` | 234 | .168 | 66.886 |
| `placement.evaluate_poses` | 1,992 | .034 | 52.891 |
| `geometry.legal_rectangular_sites` | 1,992 | .664 | 49.167 |
| `placement.place_offering` | 450 | .015 | 40.356 |
| `space.RoomSpace.score` | 75,817 | .960 | 27.382 |
| `space.clearance_quality` | 284,400 | 2.827 | 24.264 |
| `model._walk` | 134,512 | 22.047 | 23.904 |
| `assemblies.build_assembly` | 80 | .056 | 23.731 |
| `geometry.RoomAccess.inspect` | 194,287 | 2.307 | 21.143 |
| `statistics.mean` | 219,268 | .539 | 8.313 |
| `assemblies.potential_seats` | 18,897 | .202 | 7.799 |
| `space.slots` | 359,312 | 1.127 | 6.884 |
| `circulation.ordinary_network` | 22,961 | .220 | 4.285 |
| `circulation.critical` | 126,820 | .189 | 3.890 |
| `space.seat_directions` | 66,689 | .084 | 3.526 |
| `inventory.decision_weights` | 764 | .137 | 2.601 |
| `inventory.feasible` | 3,992 | .040 | 1.061 |
| `geometry.nearby_steps` | 8,200 | .889 | .979 |
| `activities.room_affordances` | 764 | .015 | .388 |
| `floor.physical_placement` | 770 | .003 | .007 |

The principal costs are full candidate legality and clearance scoring, together with the repeated flood fills they entail. `evaluate_poses` includes candidate callbacks, so its 52.89 seconds should not be added to the nested clearance or geometry times. Initial feasibility checks, despite being repeated per acquisition, are relatively inexpensive because they stop at the first legal candidate. Actual independent affordance measurement between acquisitions likewise contributes relatively little compared with evaluating every pose.

### Flood fills and circulation

`_walk` alone accounts for 22.05 seconds of self time, approximately 33% of the complete-tower profile, plus 1.86 seconds in its callees. Its 134,512 calls perform approximately 9.47 million deque pops. The calls arise principally from candidate inspection (80,334), ordinary network construction (22,961), ordinary critical-point queries (22,821), post-candidate endpoint checks (5,369), room access initialization (3,007) and floor preparation (20). Each flood traverses a cardinal graph of remaining tiles, building a distance dictionary and a predecessor dictionary. Many callers only need membership in the reachable component. Per-candidate cost grows with reachable room area; enumeration also grows with area, pose count and number of acquisitions.

Maintain the exact distinction between mechanical flood (chairs passable) and ordinary endpoint connectivity (chairs block). Preserve the deterministic witness path wherever its predecessor relation matters, especially ordinary bottleneck detection. A specialized reachability-only traversal for callers that ignore path/distance is a promising first change. Reusing graph results with an exact room-prefix/footprint key may help further. A separate diagnostic replay of the long-tail room counted 22,577 flood calls (17,939 ordinary, 4,638 mechanical), of which 4,735 (21.0%) repeated an exact `(start, traversable tile set)` already evaluated in that room. There were 17,842 distinct inputs. The count uses a set of exact keys, with no cached result substitution, and is outside the timed baseline. Duplicate calls are evidence for a bounded cache or shared workspace, rather than a projected 21% speedup, since costs per call vary and retention/lookup have their own costs.

### Clearance scoring and geometry

`RoomSpace.score` evaluates a candidate's own clearance and changes to clearance and circulation for every existing object. It accounts for 27.38 cumulative seconds; `clearance_quality` contributes 24.26 cumulative seconds, with 8.31 seconds accumulated in `statistics.mean` across the tower, 6.88 seconds in `slots`, and substantial slot/perimeter coordinate generation. There are 359,312 calls generating interaction slots and 217,711 calls generating perimeters. `occupied_tiles` and `interaction_tiles` are called 713,363 and 602,399 times; these have comparatively small self time but contribute to repeated geometry reconstruction. The inner generator expression in `slots` accounts for 4.17 seconds of self time alone. The standard library `statistics.mean` uses exact rational summation; calls to `fractions.Fraction` constructors, addition and division appear prominently in self-time statistics. The particular float rounding behavior is part of the weighted-selection oracle.

Geometry such as a placed object's footprint, perimeter, interaction slots and chair-to-surface normals depends on immutable object placement (and the current proposed item), rather than on every other candidate. Precomputing these within the current room prefix can avoid repeated coordinate generation without eliminating any candidate. A directly indexed seat-direction map per prefix should avoid repeatedly scanning every table and desk for every chair. For later optimization, investigate incremental quality evaluation only where a site's actual occupancy or reachable positions change. Exact clearance weights, even for unselected candidates, affect subsequent stochastic decisions. Replacing `statistics.mean` with ordinary summation/division could change floating-point rounding; measure and verify any specialized exact arithmetic before adopting it.

### Assemblies and the expensive room

| Function, seed 257 floor 2 room 11 | Calls | Self s | Cumulative s |
| --- | ---: | ---: | ---: |
| `assemblies.build_assembly` | 6 | .010 | 13.221 |
| `assemblies.evaluate_assembly_poses` | 60 | .032 | 12.229 |
| `placement.evaluate_poses` | 63 | .002 | 7.672 |
| `model._walk` | 22,577 | 5.743 | 6.196 |
| `space.RoomSpace.score` | 4,480 | .063 | 5.812 |
| `space.clearance_quality` | 54,829 | .353 | 5.693 |
| `assemblies.potential_seats` | 4,026 | .059 | 4.677 |
| `space.seat_directions` | 37,094 | .046 | 3.717 |
| `space.slots` | 165,630 | .512 | 3.357 |
| `circulation.critical` | 31,861 | .074 | 3.326 |
| `geometry.RoomAccess.inspect` | 14,555 | .174 | 2.200 |
| `inventory.decision_weights` | 10 | .002 | .119 |

This room commits nine offerings before STOP, including six assemblies, with 42 resulting objects. The expensive assembly evaluator visits all legal primary sizes and poses, checks reachable seats and their ordinary criticality, and then scores actual new chairs. It repeatedly builds an ordinary network for a candidate's primary footprint even when that physical footprint and existing prefix are unchanged across questions. The room's many chairs also make repeated `seat_directions` queries costly. Of the room's 22,577 floods, 11,805 arose within `critical` and 4,373 within `ordinary_network`. Preserve each distinct table pose's potential-seat eligibility and seat order while sharing exact results for identical occupancies and endpoints. The expensive tail is explained by the interactions of room area, geometry and many coordinated seating acquisitions rather than by floor-level planning.

### Other measured work

Architectural/spatial match and placement scoring (`rectangular_matches` and `rectangular_score`) contribute 1.14 and 1.74 cumulative seconds in the complete tower, while size summaries contribute 1.25 seconds. Nearby-step graph traversals contribute .98 seconds. The optional rejection grids and viewer snapshots are already disabled on the production path. Some `SpaceFactors` change tuples, `WeightedSite` objects, and `Decision` objects are still constructed during search. Tuple allocation and `dataclasses.replace` (86,860 calls, .687 cumulative seconds) contribute, but the profiles do not support treating retained diagnostic history as the primary cost. The extraction stops accumulating placement decisions and strips incidental search records from final physical furniture. Separating numerical execution from detailed observer evidence may be useful once the dominant graph and clearance costs have been measured again. Avoid discarding evidence actually required by scoring or STOP.

## Recommended next optimization sequence

1. **Reduce work per flood.** Implement an exact reach-only traversal for callers whose results depend only on reachable membership. Retain witness-specific traversals when paths are required. Benchmark full towers and compare every selected historical acquisition/physical outcome. Measure self time and call counts again.
2. **Precompute immutable geometry and index surface-seat relationships.** Store each fixed placement's slots, perimeter and seat directions once per acquisition prefix. Preserve ordering and float operations. This addresses the high clearance cost, especially in large dining assemblies. Consider optimized exact averages only after measurement and numerical equivalence testing.
3. **Share exact circulation and feasibility evidence within one room state.** Reuse mechanical/ordinary reachable results, ordinary network and criticality for identical occupancy and endpoint inputs. Bound lifetime to the relevant prefix where practical, measure hit rate and memory, and preserve the distinction between occupancy, passability and required faces. Reuse feasibility probes only when inputs match exactly; still enumerate and weight every legal candidate as today.
4. **Investigate incremental clearance for affected objects.** If scoring remains costly after geometry reuse, measure which existing objects actually change and test a precise incremental update against full evaluation for every candidate. Keep the same numeric operation order and weighted-selection quantiles.
5. **Reprofile and then consider lighter observation records.** Avoid spending time on the tiny floor planner, final record construction or optional final evaluator unless new evidence warrants it. Separate observer-specific fields only where they are unused for choice. Do not change the search space or stopping behavior.

For every step, use the independent historical comparison, the compact fixture, circulation and assembly tests, observed/unobserved equivalence and complete tower audit. Retain exact discrete selections and physical identities, positions, orientations, working faces and realized capacities. Compare floating weights and quantiles before accepting an arithmetic change. Benchmark repeated representative and long-tail rooms as well as the full ten-tower sample. These are optimization hypotheses supported by profiling, not measured speedups; no substantial optimization was performed during consolidation.
