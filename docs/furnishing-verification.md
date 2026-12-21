# Production furnishing consolidation verification

The reference is the read-only sibling `../activity-lab-reference/`, whose experiment-four records contain the selected H2 control. The production extraction uses the existing `furnishing` package and the exact completed activity-lab vocabulary, mechanical continuity correction, exposure/adjacency rule and physical evaluator. No laboratory allocator selection, collective search, expected household traffic, galleries, experimental reporting or historical record files have entered the production package. The current game generator and revision remain unchanged.

## Historical equivalence

Compare all 20 primary H2 floors (tower/floor 42/8, 42/7, 6/6 and 109/3 crossed with allocation seeds 20261220–24) plus the four independent furnishing-seed replications (42/8 and 109/3, first two allocation seeds, furnishing variant 1). The production tool reconstructs actual tower geometry from the original master seed, uses the original explicit allocation seed for the fraction/choice and permutation streams, and derives each local seed from floor, master seed, room ID and optional furnishing variant. Then generate every room from scratch and independently evaluate the final physical objects.

| Evidence | Result |
| --- | --- |
| Architectural floor fingerprint, room identities/areas and adjacency, arrival/destination | Exact on all 24 floors |
| Background, journey and combined exposure | Exact floating-point equality in this cohort (maximum absolute error 0) |
| Original concentration quantities, activities, quantiles, processing permutation and assigned room IDs | Exact |
| Intended room vectors and local furnishing seeds | Exact on all 425 rooms |
| Ordered identities, kinds, catalogue sizes, origins, poses, working faces and occupied cells | Exact on all 425 rooms |
| Terminal STOP or other termination reason | Exact |
| All eight activity scores and capacities, four original opportunity associations and additional accessible physical opportunities | Exact |
| Independent physical legality and local/floor reachability | Passed; complete-floor mechanical and ordinary reached tile counts matched |
| Actual archived acquisition membership | All 425 rooms replayed in the reference source and 152 assemblies matched exactly by kind and ordered member IDs |

The comparison deliberately omits decision-time candidate availability sets and size-draw quantiles in final physical records, which are no longer needed after placement. Physical geometry and working faces remain identical. No tolerance is applied to concentrations, intentions, realized scores, placements or seed identities. The exposure checker permits at most 1e−15 absolute error because the production calculation no longer retains the historical cubic through-traffic array; ordered reduction gave exact equality in every observed case. Demand conservation uses 1e−12 absolute/relative tolerance as in the reference implementation. Discrete comparisons have no tolerance. The historical records omit assembly provenance, so a separate cold reference-source replay observes the actual acquisitions, verifies its complete old placement records against experiment four, and compares every assembly's ordered IDs to the production membership record. The reference is never edited and bytecode writing is disabled in the replay.

## Permanent tests and scope differences

The normal suite includes a compact SHA256 physical/intention/capacity fixture derived directly from experiment-four 42/8 at the first allocation seed, without requiring the reference tree. It also checks assembly IDs, an exact synthetic adjacency-lottery draw sequence from the reference, analytic exposure on chain/diamond/single-room graphs, conservation, decoration/room/floor-stream stability, reversed room generation order, ground entrance and summit, zero demand and planned Tower Lab reproduction. The corrected local continuity regressions and the expanded kind/pose/working-face and physical assessment tests are retained. Standard SDL/software-renderer tests exercise Tower Lab and the playable game, including the existing game generation, seed, savegame and interaction tests.

The earlier library fixture E7-M037-E0 had been generated before activity experiment two corrected isolated mechanical floor pockets. The reference corrected implementation moves two later shelves from (1,5) and (7,12) to (1,4) and (8,12). The same original table, acquired sequence and original four activity scores remain. The regression expectation follows the documented correction already present in the reference. The independent evaluator now also reports physically available storage, and the older four-intensity shorthand is handled with the established offering and summation order. Pad with four zeros for equivalent demand. No new kind is acquired just because a four-intensity vector was padded.

The activity-lab trial excluded the special summit. Production `prepare_floor` now handles the no-upward-stair architecture by retaining the actual arrival landing and soft route to the measured graph destination room. There is no invented physical landing at the summit. This is independently tested and all ten summit floors in the benchmark pass the physical audit. Gameplay has no connection to these new floor records yet.

- Standard tests: 98 passed.
- Static analysis: 90 Python source files in the project's standard check passed; the three production benchmark/verification/check tools passed an additional explicit mypy check.
- Complete tower sample: 10 towers / 100 floors / 2,115 rooms audited successfully, with final independent assessment requested separately from generation.
- No unresolved historical H2 differences. No substantial performance restructuring was performed.

## Repeating the checks

From the repository root using the ordinary environment:

```sh
./test.sh
./check.sh
venv/bin/python -m mypy tools/benchmark_furnishing.py tools/furnishing_checks.py tools/verify_furnishing.py
OPENBLAS_NUM_THREADS=1 venv/bin/python -B tools/verify_furnishing.py \
  --reference ../activity-lab-reference --output /tmp/production-equivalence.json
OPENBLAS_NUM_THREADS=1 venv/bin/python -B tools/verify_reference_assemblies.py \
  --reference ../activity-lab-reference --production /tmp/production-equivalence.json
```

The first explicit comparison uses only recorded data and production imports; the second uses the reference's own source in a separate process. No historical data is required by the normal test suite. The output JSON is a temporary compact digest/membership record. See [production furnishing architecture](furnishing-engine.md) and the [performance baseline and profiling report](furnishing-performance.md). No Git operations were performed.
