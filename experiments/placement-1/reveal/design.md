# Locked placement experiment

The primary cohort is exactly A (unchanged optimized production) and B
(lazy room-local placement catalogues), with H2 and production dimensions
fixed. Master seeds 6, 42, 109, 17, 53, 83, 131, 257, 701 and 20261220 use
ordinary allocation and furnishing generation streams. Replicate 42/8,
6/6, 109/3 and 83/1 using room furnishing variant 1, leaving H2 unchanged.
The predetermined selection in selection.json uses only architecture and
intended activity vectors. It includes the strongest demand for each
activity, area extremes, degree, proportions, endpoints, dead ends,
irregularity, total and mixed demand, vacancy by intention, dining scale,
and additional rooms on the selected review floors. All selected results
remain in the galleries. The dedicated assembly-heavy room is included in
the diagnostic workload. Presentation uses independent opaque identifiers
and independently randomized pair ordering.

Calibration used four separate artificial architectures and seeds 314159,
271828 and 161803 with fixed total intensity 3. The raw calibration records
are separate from the primary cases. The settings below were frozen before
primary generation. Calibration checked successful acquisition and physical
audit without aesthetic selection. No primary outcomes informed the rules.

## B implementation

A room bitboard uses the production padded coordinate convention. A
partition is compiled only for an elected physical kind/size. Erosion of
the interior mask by each footprint offset yields geometrically contained
anchors. Wall-backed poses additionally erode directional support.
Architectural endpoints and landings are excluded, required wall-backed
fronts must lie inside the room, and an unbacked object must have at least
one geometrically possible interaction. The elected candidate uses the
production exact inspector. The bitset inverse index maps each tile to all
candidate IDs whose footprint occupies it. Commit excludes footprint
collisions and intersections with mandatory prior working faces (chairs
may traverse working faces). A late partition applies existing occupancy
and mandatory faces and replays influences from all committed objects.

Static log weight is the log of production architectural factors, plus
0.8 times the exposed perimeter fraction for large pieces (0.2 otherwise),
minus 0.7 times the architectural lane footprint fraction. A local
cardinal influence field for each considered kind accumulates contributions
within four steps of each committed footprint. Generic repulsion is 0.9
for large objects, 0.35 for other objects, reduced for chairs and adjacent
shelving. Declared pair-specific attraction amplitudes are in
catalogue.AFFINITY. Attraction decays linearly as 1−d/5, repulsion as
max(0,1−d/4). Chairs get +2.8 at surface interaction cells, bedside stands
+1.3 near the bed head. The field is evaluated at the candidate's central
tile and bounded to [−8,8] before exponentiation. This gives positive
probabilities. No hypothetical whole-room scores are computed.

The copied inventory arithmetic uses the production matrix, induced
demand, repetition and STOP formulas. Only feasibility scheduling differs.
A draw from the current weights and STOP occurs first. Remove an
infeasible offering and draw again without committing anything. For fixed
weights this is weighted sampling without replacement until the first
feasible entry or STOP. Relative probabilities of surviving entries
remain unchanged, so conditioning on feasibility yields the original
lottery among feasible offerings and STOP. Retries use fresh draws in
a stable independent Python Random stream keyed by the supplied local
seed and a fixed domain constant. Each acquisition is bounded by finite
offering, size and candidate lists and the incumbent 128-acquisition bound.
Size weights are 1/(1+abs(area−target)/target)^2, where target is
max(1,min(.22×free area,1.5+1.2×activity contribution plus induced demand)).
The number of anchors does not affect the size lottery.

An elected candidate is validated with production RoomAccess. Illegal
candidates are removed monotonically, including currently isolated floor
pockets that might theoretically be filled later. Successful candidates
are committed only after all checks. A dining set or writing station first
elects its primary, then shuffles existing reachable adjacent seat
positions and grows a provisional unit using exact chair validation and
ordinary approach tests for every member. The incumbent requested-seat
formula is retained. If no seat is possible, only the current assembly
attempt rejects that primary. The ordinary primary remains available for
independent acquisition, and no provisional state is committed. Later
acquisitions obey the same physical constraints as the incumbent.

## Measurement boundaries and fixture correction

The main sample uses a fresh process for each tower/condition, alternating
order, one numerical thread, and no parallel generation. B's lightweight
phase clocks and counters are included in its measured local generation
cost. Timed tower generation ends before independent audits and
serialization. Detailed operation counters, cProfile and tracemalloc
probes are separate executions. Profile summaries are retained and raw
profiles are temporary. The controlled multi-opening fixture was corrected
after its initial Builder doorway assertion, by giving each opening a
distinct neighboring room. Only the affected diagnostic pair was
generated subsequently. No primary algorithm or input changed.
