# Selective reflow · Method

[Report](REPORT.md) · [Measurements](measurements.md) · [Anonymous key](mapping.json) · [Lock](lock.json) · [Verification](verification.json) · [Composition 1 method](../../composition-1/reveal/METHOD.md)

## Design and pairing

The earlier blind review favored the full reflow policy, especially in challenges. This experiment tests whether a few targeted repairs can deliver similar spatial benefits at a practical generation cost. The production game and the earlier experiment remain intact. The second experiment imports the previous code through the local module search path.

[study.py](../study.py) checks both the original source lock and the second experiment's lock. The generation revision is 10 and the furnishing revision is 2. Each tower has ten 49×49 stories and box size 8. Each worker generates architecture from the production geometry stream, prepares the measured floor with the ground-floor exterior door, runs H2, and obtains independent room streams. The activity vector contains cooking, eating, reading, writing, sleeping, bathing, lounging and storage in that order. No parameters of planning, acquisition, geometry, recipes or gameplay changed.

| Stage | Inputs | Purpose |
| --- | --- | --- |
| Calibration | Seeds 73 and 211, levels 1, 5, 8 | Choose E on 149 rooms |
| Primary | 6, 42, 109, 17, 53, 83, 131, 257, 701, 20261220 | Complete towers, ordinary acquisition |
| Fixed | Same ten towers | Compare both passes on A's exact possessions |
| Fresh | 314, 918, 1415 | Additional end-to-end check on independent architecture |
| Redraws | 42 and 109, levels 1, 5, 8, variants 1–3 | Independent furnishing with H2 and architecture held constant |
| Stress | 20 original cases and three additions | Controlled shape, activity and group challenges |

Default room variant is zero. Each layout is paired by seed, floor, room and variant. The primary runs regenerate all three policies. The fixed comparison reuses primary A and E records and runs D directly on the stored A rooms. This follows the original fixed protocol. E already starts on those exact rooms, so a second E run would repeat the same work. Reusing its acquisition catalogue is part of the experimental design. A prebuilt fixture has no such catalogue, so E lazily compiles just the requested partitions for those three stress cases.

**A** calls the production `furnish_assigned_room`. The floor output is also compared with `furnish_floor`. **D** directly calls the previous [layout.py](../../composition-1/layout.py) with mode D, including its directional placement preference and final six-group pass. The fixed D branch supplies A's record to that same function. The separation is important because regular D can alter demand, retry history, furniture sizes and subsequent draws through its placement choices.

**E** calls the same production function as A. The single-thread experiment worker temporarily instruments the inventory module's catalogue factory to capture the actual production `RoomCatalogue` instance. The factory returns the original class with its methods intact. The scoped patch ends when acquisition returns. E uses the finished physical room and that room's compiled catalogue, spends no draws and never runs the acquisition loop again. Its original room record, including the ordered placements, membership, intent, seed and termination, matches A. There is no retained decision log in the standard gameplay record. E leaves the actual acquisition process intact and stores the pre-pass items. Keeping the catalogue for just one room bounds retention.

## Selective pass

The implementation is in [selective.py](../selective.py). The algorithm uses the production group structure. Dining sets and writing stations preserve the primary and ordered chairs. Unattached items are singleton groups. Work starts with a coordinate lookup of the occupied cells and a set of bare cells. An empty room returns immediately.

### Diagnosis

One pass over the groups computes a severity sum. The first threshold is 0.9. A wall-backed item, settee, lone chair or protected bedside partner remains in place. An assembly whose primary is movable can move its chairs with it.

- Each cardinal contact between substantial kinds contributes 4. The production substantial set is worktable, bed, bathtub and settee, including their small sizes. The independent large-pair measure has a three-tile minimum.
- An unrelated contact contributes 1.65 when it involves a substantial kind or a desk, otherwise 0.85. Chairs, mutually related items in the production affinity table and pairs from the shelving family are exempt. A single minor contact falls below the threshold. Two can justify intervention.
- For a substantial piece or desk, compute the missing fraction of the interaction edge. A surface can count an approachable adjacent chair. A loss of at least one quarter contributes four times that fraction. A bed's head is outside its working perimeter.
- Rectangular substantial pieces of at least three tiles compare two-cell strips in opposite directions. An average-depth difference of at least 1.75 contributes 0.95 per axis. A bed compares only its sides. This is a quick screen for strong asymmetry. The independent evaluator uses full rays.
- An attached seat without a bare cardinal approach contributes 2.5. A single approach contributes 0.55. Multiple constrained seats can trigger a visit together.

A stand beside the head end of exactly one bed protects both objects from movement. The rule uses cardinal contact at the head row and applies to the actual physical records. It creates no permanent group. An existing supported bed head also stays supported if the bed is reconsidered. A movable group may still gain an incidental association. No new bedroom recipe is involved.

### Search and acceptance

Take the highest severity unvisited group, breaking ties by acquisition order. Repeat for at most three groups. Recompute defects after each accepted move and remove groups already visited. A second participant in a resolved contact need not move.

Build a production `RoomAccess` for all other objects. If removing the group would expose disconnected floor or leave an invalid mechanical prefix, keep the group. Use the captured catalogue partition for its kind and dimensions. Construct an all-candidate mask and subtract the reverse indices for every other occupied cell and compulsory face. The acquisition mask encodes irreversible earlier exclusions, so it is discarded for the visit. This also makes the current pose available for comparison.

Extract candidate edge bits and shift masks for neighboring furniture. For each presentation of an assembly, intersect the translated seat offsets with the unprotected, available room mask. This cheaply rejects many placements before full scoring. Exclude new contact with substantial neighbors, and exclude unrelated contact for a primary that had none. Penalize remaining unrelated contact by 0.85 and substantial contact by 1.6. Suppress candidates that would leave an attached chair without a cardinal approach. A 2.2 penalty discourages consuming another chair's last approach. The full physical checks remain authoritative.

For retained anchors, use the production architectural log weight, recomputed local influence clipped to ±8, and D's exact four-layer directional pressure function. That function rewards clear edges, penalizes imbalance and solid contact, and favors head support for beds. It treats seats as part of the usable space around a table. The field is recomputed from the other groups with the existing local influence function. Earlier occupied positions do not survive in the field. Only static geometry and distance information are reused.

Take the six highest-ranked alternatives. The first legal proposal that clears the gain threshold and functional checks wins. At most 18 proposals per room enter physical inspection. A proposal must beat the existing score by at least 0.65 after adding 0.7 times the change in other objects' summed pressure. There is no convergence loop, repeated acquisition or global repacking.

Use `RoomAccess.inspect` for the primary. Translate chair offsets with the primary, applying a clockwise quarter turn when rectangular dimensions transpose. The chair must occupy an interaction tile, remain on free unprotected floor and have a cardinal approach. Each prefix must preserve all bare-floor connectivity using the existing room bitboard. These chair additions only remove ordinary clear cells. They do not add mechanical blockers. For the current assembly vocabulary, the same rigid transform serves a dining set and a writing station. A future assembly with nonchair members would require its own legal offset and inspection semantics.

Only a promising proposal invokes production `assess_activities`. Compute the initial capacity vector lazily, then retain the previous accepted assessment. Each proposed state must preserve every currently usable assembly seat and each of the eight capacity components. The prior state remains intact on rejection. Rebuild the physical record with original item order and assembly membership. Diagnostics can observe commits without changing placement. Frozen relationships apply to the initial state and new unambiguous pairs established before subsequent visits.

## Calibration and freeze

A preliminary run used two visits, four shortlisted poses and a threshold of 1.5. The first profile identified ranking and pressure as the major expenses. The implementation moved seat-fit tests into pose-specific bit masks and replaced repeatedly constructed contact perimeters with shifted edge masks. The final calibration compared the selective policy with a broader threshold of 0.9 and a deeper budget of three visits and six poses, keeping the gain floor at 0.65. All three policies replayed the same production rooms. The [calibration table](measurements.md#calibration-reflow-only) and [raw totals](calibration.json.gz) cover these final implementations.

The deeper policy repaired three of four large contacts, compared with two for the smaller budgets. It recovered 29 of the 32 table-edge positions recovered by fixed D, matched D's cut count and used 85 physical trials against D's 1,535. The broader threshold alone produced little additional contact improvement. The deeper search required only three additional visits over the broader policy. We chose it for the combined contact, edge and circulation results. The small calibration sample limits confidence in the exact coefficients. The acquisition and evaluation sources, policy, seed sets, order and cases were locked before primary generation. No evaluation result or gallery was used to tune the policy.

## Evaluation and measurement

The [original coordinate evaluator](../../composition-1/metrics.py) and the production assessment are used on physical output, independent of candidate scores. The [first method](../../composition-1/reveal/METHOD.md#evaluation) defines the shared measures. The second runner computes the corrected crowding flag from the stored fields before serialization. A room of at least 49 tiles qualifies if the busiest eligible 5×5 window exceeds mean occupancy by more than 30 percentage points and at least 30% of interior cells are remote from furniture. A remote cell has no adjacent furniture. The extra 20-point column is descriptive.

Large contacts count cardinally touching pairs of worktables, beds, bathtubs and settees of at least three tiles. Unrelated contacts exclude chairs, assemblies and either direction of the affinity table. The diagnosis additionally exempts shelving pairs. The two definitions serve different purposes. Usable table edge counts available standing and seated positions over geometric perimeter. Beds use the two sides and foot. Continuous clearance and imbalance use uncapped rays. Offset is the distance between occupied and room centroids divided by the bounding diagonal. Internal offset uses tables, desks and armchairs. These spatial statistics describe organization and do not make uniform placement a requirement.

A new cut is an interior bare tile whose removal separates protected positions after furnishing but did not do so in the empty geometry. Extra steps sum cardinal shortest-path increases over protected pairs. Loop count is the ordinary graph's cycle rank. Comfortable standing requires at least two exits, outside protected cells and critical paths. All furniture obstructs ordinary movement. The independent tool audit also checks the separate mechanical network, working faces, footprints, supports and assemblies.

The route probe uses the real GameMap, door fixtures, furniture maps, household opportunities and route planner with a door-capable actor at arrival and no other inhabitants. It records all furnishing-backed opportunities and flags failures. The verifier replays any failures with the location, exit and available step sources recorded. This diagnostic keeps the existing reserved-landing rules. It does not simulate long-term occupancy or motivation.

Retention is the difference from A for E divided by the corresponding difference for D. The sign cancels for lower-is-better measures. Values over 100% mean E exceeded the improvement on that measure. The [fixed table](measurements.md#retention-with-identical-possessions) isolates arrangement. The [ordinary table](measurements.md#retention-with-ordinary-acquisition) includes acquisition effects. The report suppresses ratios for descriptive metrics, losses by D and small denominators. Reporting thresholds are two large contacts or lost seats, three spanning or separated parallel pairs, five unrelated contacts or useful positions, ten steps or cuts, and 0.25 percentage points of edge. Depth and imbalance use 0.05 tiles, offsets and excess use 0.01, and realized requests use three room-uses. Raw values are retained.

Motifs are room-relative sorted lists of kind, position, oriented size and backing, indexed by room size. Symmetry measures the occupied mask reflected across either central axis. Centering counts precise geometric centers of substantial tables with at least three tiles. The redraw comparison counts distinct inventories and arrangements on identical architecture, including empty draws. A no-advantage screen for fixed D counts trials that fail to exceed E on any of eight listed outcomes. This is a restricted descriptive comparison.

## Timing and resources

Each primary worker runs alone in a fresh process. The single-thread numerical settings and fixed hash seed are applied by the runner. Six orders cycle across seeds. Each worker warms up on level 8 of seed 73. The control, D and E clocks start before geometry and end after the final furnished floor. The room timer includes acquisition and the final pass. The floor timer includes analysis, allocation and room stream preparation. Serialization, comparison, independent audits, route probes, rendering and profiling take place outside these timers. Fixed D separately times the pass on A records. That is a reflow cost, not a new tower startup time.

The environment was Python 3.10.12 and NumPy 2.1.0 on an Intel Core i7-8550U. The saved workers record runtime details. RSS is process high water including imports and warmup. Primary timing is one observation per seed and policy. The upper observed p95 for ten towers equals the maximum. The controlled size and load probes repeat three times per case. Tracemalloc measures live and peak allocations in separate 11×11 rooms. [profile_lab.py](../profile_lab.py) traces production compilation, inspection, pressure and assessment calls separately. The cost of trace hooks makes those clocks unsuitable for comparison with the ordinary timer.

E's work counters record diagnosis, ranking including neighbor pressure, legality and assessment time. Its candidate count is the number remaining after removing other footprints and faces, before the additional masks. D's candidate count is the number compiled. The counters refer to different stages. E reports direct partition retrievals as hits, with no acquisition build counters on its pass. Total pass time includes small bookkeeping costs. Compile time overlaps ranking if a fixture needs a new partition. Primary E has no such rebuild.

## Galleries and verification

[review.py](../review.py) uses the first experiment's compositor, guide and viewer template. The game draws the actual furniture poses and assembly-derived chair directions over its styled DawnLike terrain and doors. The second experiment also spawns the appropriate stairs or exterior entrance on real floors for the normal fixture pass. Synthetic rooms have doors where specified and no invented stairs. Matched backgrounds are compared pixel for pixel. A separate footprint check verifies that every occupied cell changes and that no furniture pixels spill beyond those cells.

The ordinary sample starts with the highest-intensity multi-object example of each dominant activity, then takes five control coverage quantiles in each of four area bands. The eight floor inputs were fixed in advance. For fixed inventories, ten rooms have multiple substantial objects and an assembly, six have multiple assemblies, and eight more have at least three objects. These selections use only control inputs. The stress set includes the original twenty cases, a pair of touching dining assemblies, a mixed writing and sleeping room and a sparse hall.

The intervention set deliberately uses outcomes. It contains six contact improvements, five frontage improvements, five possible regressions, four flagged but unrepaired examples and four missed opportunities. A room can meet multiple criteria and is assigned to the first applicable category. The first three categories require three distinct layouts. The last two contain a retained arrangement and a different full-pass alternative. The 24 examples were shuffled together. Each gallery uses an independent presentation stream and each case independently shuffles its three views. The mapping records the order corresponding to buttons 1–3. Only the reveal lists the selection reason.

[check_lab.py](../check_lab.py) verifies 544 whole floor outputs and 513 reverse-order or stress replays. All 2,098 A rooms, 2,098 D rooms and 2,098 fixed D rooms match the corresponding physical archive records. E preserves A's inventory and ordered membership in all primary, fresh and replicated rooms. The original control is compared to the production floor entry point after each timed run.

Both passes visit each group at most once. The verifier reconstructs each commit by applying the final position of one group at a time to the prior state. It uses E's logged visits or D's stable area ordering. The independent physical audit checks each intermediate room, including geometry, working faces, ordinary and mechanical access, and assembly membership. The verifier checks rigid chair offsets, all eight capacities and previously usable assembly seats against the immediately preceding state. For E it also checks the protected bed relationships at completion. The verification record counts 2,698 D, 1,991 fixed D and 681 E commits across the tower records. The stress replays also check intermediate states. Prescribed stress inventories can build partitions on demand because they have no acquisition catalogue.

Eight focused tests passed and the project type checker passed for ten Python files. The [verification record](verification.json) includes file hashes and the detailed route exceptions. The browser checks exercised arrows, selector, zoom, pan, view switching, overlays, tooltip, guide, notes and export initiation in Firefox from local files. Screenshots were inspected. All 321 gallery images passed dimension, metadata and asset checks. For each case the verifier also checks the crop, protected cells, walkable cells and furniture labels against the physical records in the order specified by the anonymous key. These checks cover generation and static interaction opportunities before household population.

## Data

The [room index](room-index.json.gz) lists primary room keys as `[seed, floor, room]` for the fixed comparison. For each measure, `missed` lists rooms where D improved on A and E did not. The `worse` list records regressions from A under E. The `no_advantage` list identifies rooms where D attempted a move and did no better than E on that measure. The `introduced` lists identify previously unaffected rooms where a defect appeared. The index is derived by [analysis2.py](../analysis2.py) alongside the aggregate tables.

The [data directory](data/) contains compressed JSON files named by stage, seed and mode, with a variant suffix for redraws. Fixed A and E reuse their primary records. Each tower contains one-based floors and room IDs, raw timing fields in nanoseconds, peak and initial RSS in KiB, game probe counts and physical records. The shared item format is `[id, kind, catalogue_w, catalogue_h, x, y, face_x, face_y, back, oriented_w, oriented_h]`. Groups contain the assembly kind followed by the primary and attached identities. The `prior` field stores the before-state items and independent metrics. E's `detail` contains initial flags, visit order and veto counts. Its accepted trajectory is reconstructed for the selected illustrations and for verification. The stress and scaling files contain matched case arrays. The calibration and traced profile are stored separately.

## Reproduction

Use the repository root, the project virtual environment and the unchanged composition-1 source and archive. The lock checks the generation inputs before execution. For a fresh reproduction use a separate copy of the experiment, omit `--resume` and preserve the published results. The resume option reuses completed towers and repeats the controlled probes. The calibration and profile are separate runs. The written interpretation refers to the archived timings.

~~~sh
export PYTHONPATH=src:tools:tests:experiments/composition-2:experiments/composition-1
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
venv/bin/python -B experiments/composition-2/calibrate.py
venv/bin/python -B experiments/composition-2/study.py all --resume
venv/bin/python -B experiments/composition-2/review.py
venv/bin/python -B experiments/composition-2/check_lab.py
venv/bin/python -B experiments/composition-2/profile_lab.py
venv/bin/python -B experiments/composition-2/analysis2.py
venv/bin/python -B experiments/composition-2/illustrate.py
venv/bin/python -B -m unittest -v test_selective
MYPYPATH=tools:tests:experiments/composition-1 ./check.sh experiments/composition-2/*.py
venv/bin/python -B experiments/composition-2/check_viewer.py /tmp/bob-composition-2
~~~

The viewer test requires local Firefox. The charts and illustrated sequences use DejaVu Sans. The supplied offline pages need only a browser.
