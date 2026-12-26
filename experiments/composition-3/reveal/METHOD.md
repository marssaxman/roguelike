# Composition 3 · Method

[Report](REPORT.md) · [Tables](measurements.md) · [Anonymous key](mapping.json) · [Lock](lock.json)

## Matched inputs

[experiment.py](../experiment.py) uses the production geometry stream, measured floors (including the exterior doorway), H2 allocations and independent room seeds. Generator revision 10, furnishing revision 2, ten 49×49 stories, box size 8. Each room keeps its vector in cooking, eating, reading, writing, sleeping, bathing, lounging and storage order. The policy and input hashes were frozen before evaluation. The lock nests both earlier locks and verifies the generation sources on every run.

| Set | Seeds | Floors and variants |
| --- | --- | --- |
| Development | 73, 211 | 1, 5, 8 then 2, 4, 7, 9 |
| Primary | 6, 42, 109, 17, 53, 83, 131, 257, 701, 20261220 | All ten, variant 0 |
| Fresh | 3037, 9001, 20270117 | All ten, variant 0 |
| Redraw | 42, 109 | 1, 5, 8 with furnishing variants 1, 2, 3 |

The original 20 [challenges](../../composition-1/cases.py) and three [additions](../../composition-2/study.py) include narrow passages, clustered openings, an elbow, alcove, pillar, neck, bedrooms, worktables, mixed activities, dense dining and a sparse hall. Three prescribed inventories start with a cold catalogue. The remaining challenges use ordinary acquisition. The seven earlier diagnostic triples are in the lock. They were reserved for interpretation.

A calls the production room function and is checked against production floor generation. Ordinary D calls the original [pressure and relaxation code](../../composition-1/layout.py). Its pressure changes placement probabilities during acquisition, potentially altering demand, retries, STOP and future offerings. Fixed D starts on the stored A room and uses the same final relaxation. E calls the [previous selective pass](../../composition-2/selective.py) unchanged. It diagnoses again after each visit, takes at most three flagged groups, tries six poses each and accepts the first valid gain of at least 0.65. See the [original method](../../composition-1/reveal/METHOD.md) and [selective method](../../composition-2/reveal/METHOD.md).

E, F and F+ separately run production acquisition. In the single-thread worker a scoped factory captures the room's actual catalogue and returns the original class. The scope ends before reflow. The pass uses no draws, adds no offerings and keeps the ordered identities, assemblies, intent, seed and termination. The full pre-pass item sequence is compared with A. Only D needs an additional run for the fixed comparison. Each room releases its catalogue after furnishing.

## General pass

[general.py](../general.py) makes a single ordered pass. It groups an assembly by its primary and ordered members, with singletons for independent pieces. A stand adjacent to the head row of exactly one bed freezes that pair. The test also protects the pairing against a third object's move. Existing supported bed heads must stay supported. This is an initial relationship check, with no acquisition recipe. Lone chairs are excluded. Empty rooms return immediately.

1. Use E's diagnosis once to put serious conflicts first. Ties favor larger total group footprint, then acquisition order. Unflagged groups are eligible, including wall pieces and settees that E normally leaves fixed. The first four eligible groups get one visit each. The order can become stale after a repair. All candidate geometry and scores use the current arrangement.
2. Build production room access for the other pieces. A removal that leaves disconnected ordinary floor or an invalid mechanical state stops that visit. Reuse the primary's kind and size partition. Start from every static candidate and subtract reverse masks for current footprints and compulsory faces. Acquisition exclusions are discarded. Only a missing partition needs compilation.
3. Intersect shifted free, unprotected masks for the member offsets once per pose. Reject unsupported heads and new primary contact with substantial neighbors. A primary with no unrelated contact may not acquire one. The existing affinity relation, chairs and shelving pairs are exempt from the unrelated test. This screen can exchange individual contacts when there was already an unrelated neighbor.
4. Rebuild the production influence field from remaining pieces. Add its clipped contribution (±8) to static log weight and D's directional pressure. Deduct 2.2 for covering another chair's last bare approach. Pressure averages four outward layers weighted 1, .65, .4 and .25. Clearance weighs 2.4, imbalance −1.1, solid contact −.85 and head support .8. Beds emphasize the foot and sides. Wall pieces emphasize frontage. Tables and beds use full strength, stands and chests .22, other pieces .55. The optimized evaluator unrolls the same four bit counts.
5. Keep five alternatives by primary score, excluding the current pose. Skip a seat with no bare exit. Compute the change from the current primary score plus .7 times the change in summed directional pressure on other pieces. Sort the shortlist by this combined gain, preserving ties. Inspect in descending order down to .25 inclusive. The first valid result has the best qualifying score **within this shortlist**. A lower primary rank outside the list might have a better neighbor term. D takes eight including the original, skips primary scores at least .5 below the original and validates record improvements while scanning.
6. Apply the existing trial to the primary and rigid chair offsets. A transposed rectangle turns the offsets clockwise by a quarter turn. The production checks cover legal pose, support, interaction, ordinary clearance and mechanical access. Each chair must fit on an interaction tile and preserve the bare floor flood and a cardinal approach. The same transform serves dining and writing. New nonchair member types would need offset and validation rules.
7. Use production assessment lazily. Compare every capacity component and each usable assembly seat against the preceding accepted state. Reject losses. Maintain the prior state on failure. F commits here. F+ additionally tests protected routes. At most 20 physical trials per room.

## Circulation

For F+ only, after the other tests, measure shortest cardinal distances between all unordered pairs of room-owned approaches and landings. Fewer than two endpoints bypass the check. Bitboard floods stop when every remaining target is reached. Cache original and current distances, updating the latter only on commit. For each pair and either reference length *r*, veto a new length *n* if

> n − r ≥ 8, or n − r ≥ 4 and n ≥ 1.5 × r.

The original comparison catches accumulated changes. The current comparison protects a shortcut established by a previous move. A veto continues within the same shortlist. This rule leaves ordinary bends, alternative paths and bottlenecks to the general search. It neither optimizes length nor measures chokepoint width.

## Calibration and freeze

[pilot.py](../pilot.py) compares a small set of policies on the same production rooms. The [calibration tables](measurements.md#calibration) and [other development floors](measurements.md#other-development-floors) include pass-only clocks. The D-budget control uses six visits, eight alternatives, area priority and no extra association or contact protection. It approximates D with reused partitions, mask screens and combined ordering. Its [149 identical layouts](equivalence.json.gz) are an empirical check on those inputs. Differences in screening, shortlist membership and ties preclude general equivalence.

The [initial profile](before-optimization.txt) found 10,130 pressure calls taking .315 s cumulative. [Unrolling the four layers](profile.txt) reduced that to .187 s on the same development floors. These are instrumented clocks. The [preliminary totals](before-optimization.json.gz) preserve the earlier implementation. The production catalogue and the earlier experiments remain read-only.

Two visits cut the number of repairs substantially. Six visits and eight alternatives gave six more commits than four and five on 149 rooms, with the same usable table edge. Three alternatives lost a position. Area priority and an estimate based on square root of area times remaining pressure headroom offered little reason to replace the existing defect priority. The defect-only variant tests eligibility separately from ordering. First adequate in primary rank and combined-best had similar aggregate results. On the other floors combined-best retained two more table positions, with four more cuts. The combined order was cheap once the neighbor term was available. Four visits, five alternatives, combined-best and the existing .25 gain floor were frozen.

The looser veto used ten extra steps or six and twice the old length. On the other development floors it left two severe rooms under the common evaluation threshold. The chosen rule left none with the same total usable edge and cuts. The threshold was selected before the primary, fresh or gallery cases were examined. Human preferences from the earlier work motivated the question only.

## Independent evaluation

The [coordinate evaluator](../../composition-1/metrics.py) measures physical records independently of scoring. Large contact counts cardinally touching pairs of tables, beds, tubs and settees of at least three tiles each. The placement screen uses the production substantial kinds at all sizes. Unrelated contact excludes chairs, assembly partners and either direction of affinity. Table edge includes usable seats and standing positions. Bed edge covers sides and foot. Depth and imbalance use full rays. Comfortable standing has multiple exits outside protected and critical cells.

The corrected crowding flag requires at least 49 tiles, a busiest eligible 5×5 window over mean coverage by more than 30 percentage points, and at least 30% of the room remote from furniture. Remote cells lack adjacent furniture. Offset measures centroid distance normalized by room diagonal. Internal offset uses tables, desks and armchairs. Wide and remote patch sizes count connected tiles. The [first method](../../composition-1/reveal/METHOD.md#evaluation) defines the geometric proxies.

New cuts separate protected positions when removed from the furnished graph but not the bare graph. Extra steps sum shortest-path increases from bare geometry. The severe-pair comparison uses A as the reference for all fixed policies. Cycle rank measures alternative routes in the ordinary graph. All furniture obstructs ordinary walking. The game probe uses actual doors, furniture and opportunities with a door-capable actor at arrival before population. It tests reachability, with reserved landings recorded separately. It excludes motivation, congestion and tactical behavior.

Retention is (candidate − A) / (D − A), with both differences from the same comparison. Ratios above 100% exceed D's gain. Suppress descriptive ratios, D losses and small denominators. Minimum differences are two large pairs, affected rooms, parallel contacts, seats or associations, three near pairs, spanning risks or realized uses, five unrelated contacts or positions, ten steps or cuts, .25 percentage points of edge, .05 tiles of depth or imbalance and .01 for normalized distribution. The tables give raw outcomes alongside. Room-level gains in positions are counts, with the inventory fixed.

Motifs include room dimensions and sorted relative kind, pose, position and backing. Symmetry checks occupancy reflection about either axis. Exact centering counts tables of at least three tiles. Redraw signatures include kind and catalogue dimensions, with orientation, location and face for the layout signature. The same-inventory pair comparison excludes empty rooms.

## Timing

Each tower and arm runs separately with fixed hash seed and single-thread numerical settings. Warm up on seed 73 floor 8. Rotate the five orders and reverse them for the second five towers. Start before geometry and stop after the last furnished floor. Floor clocks include measurement, allocation and furnishing. Room clocks include acquisition and reflow. Pass counters include lightweight clocks and event records. Audits, route probes, rendering, serialization, detailed profiles and independent reconstruction are outside the primary clock. Fixed D pass time excludes the cost of loading the original record. Process RSS includes imports and warmup. Separate tracemalloc runs cover two 11×11 inventories. Controlled size and load probes use three repeats. Tower p95 is the upper empirical observation, equal to the maximum for ten seeds.

## Galleries

[galleries.py](../galleries.py) uses the [production compositor](../../composition-1/gallery.py) and [fixture pass](../../composition-2/review.py). The game draws matching terrain, doors, stairs, furniture and assembly chair poses. Each card independently shuffles alternatives with gallery-specific seeds. The key records the numbered order, crop, source and selection. The files contain only the anonymous IDs, images, geometry for overlays and furniture descriptions.

Ordinary rooms use eight dominant activities plus three coverage quantiles in each of four area bands. Composition uses eight control coverage quantiles each for large pairs, assemblies and mixed uses, excluding ordinary picks. The eight floor keys were specified directly. Opportunities exclude those room samples and require E unchanged, fixed D materially different (a pose change or at least two tiles of displacement) and an independent gain. Four area quantiles each span frontage, beds, capacity, routes, distribution and contact or comfort. Safeguard cases require a recorded veto and a material difference, stratified by tradeoffs, alternatives and detour severity. Regressions mix prior examples and selected changes in cuts, contacts, bedside relations and distribution. These are review prompts, with no estimate of population preference.

The route viewer uses a separate cardinal breadth-first search over each rendered crop, with common endpoints and tie order. The display can include clear floor outside the selected room. The guard and all reported distances use only the room interior.

## Reproduction

Run from the repository root with the project virtual environment, game assets, Pillow, DejaVu Sans, SDL software rendering and local Firefox. The benchmark used Python 3.10.12 and NumPy 2.1.0 on an Intel Core i7-8550U. Keep other workloads idle. The scripts read both preceding experiments, including the second experiment's saved reference records. These commands regenerate the outputs in place. Preserve the supplied run separately if comparing clocks.

~~~sh
export PYTHONPATH=src:tools:tests:experiments/composition-3:experiments/composition-2:experiments/composition-1
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
venv/bin/python -B -m unittest -v test_general
MYPYPATH=tools:tests:experiments/composition-1:experiments/composition-2 ./check.sh experiments/composition-3/*.py
venv/bin/python -B experiments/composition-3/pilot.py
venv/bin/python -B experiments/composition-3/experiment.py all
venv/bin/python -B experiments/composition-3/galleries.py
venv/bin/python -B experiments/composition-3/validate.py
venv/bin/python -B experiments/composition-3/summarize.py
venv/bin/python -B experiments/composition-3/illustrate.py
venv/bin/python -B experiments/composition-3/verify_views.py /tmp/bob-composition-3
~~~

The supplied lock is required. For a new run with no lock, use the `lock` stage after calibration and before generation. The pilot regenerates final calibration and its profile. The preliminary profile and totals are historical snapshots from development. Use `all --resume` to skip existing tower files after interruption. It repeats the small controlled probes. Keep the verification process separate from the browser capture session. Timings and compressed hashes can vary across runs. Compare physical room records for reproducibility.

- `data/{stage}-{seed}-{mode}[-{variant}].json.gz` stores the worker environment, stage and floor clocks, game probes and room records. Floor and room keys are decimal strings. Each room has a packed physical record, metrics, work counts, and where applicable prior items, visit order, gains, ranks and rejection events. The three probe files contain matched challenges, scaling and allocations. See the [packing code](../../composition-1/layout.py) for field order.
- `traces/{seed}.json.gz` indexes primary data by floor/room. Each route entry contains endpoints, original length and final length. The fixed key means D on A. Reconstructed F and F+ commits contain independent measures. Rejected proposals include before and proposed measures, affected pairs and whether a later alternative committed. Pair entries give endpoints, original, current and proposed distances.
- [Room index](room-index.json.gz) lists seed, floor and room triples for improvements, losses and misses by metric. [Measurements](measurements.md) are derived from the raw records. [Verification](verification.json) includes input hashes, replay counts and missed household opportunities. [Browser checks](gallery-checks.json) record the offline image count and test status.

## Verification

Nine focused tests passed and the project type check passed for nine Python sources. The [validator](../validate.py) audited 840 furnished floors and compared all 2,098 primary room records per reference arm with composition 2, including fixed D. It verified exact A starts for E, F and F+, and reconstructed 2,619 F and 2,588 F+ commits across ordinary towers and redraws. It checked 192 vetoes against coordinate floods. The separate 855 replays cover reversed room and floor order on the six selected floors and all 23 challenges across five arms. Comparisons include assembly offsets, capacity at each commit, usable seats, head support and bedside protection. The first validation process ended during primary checks. A subsequent complete run passed.

The [viewer verifier](../verify_views.py) checked every card against the source room, ordered mapping, hover information, protected cells and ordinary floor masks. All 318 PNGs decoded at the expected dimensions with empty metadata. The compositor checks pixel identity of matched backgrounds and exact occupied-cell coverage. Local Firefox exercised all six files, including navigation, shared scale, pan, switching, overlays, hover, notes, export and endpoint selection. Visual inspection covered room comparisons, a complete floor and the two-way route overlay.
