# Local furnishing and emergent inventory

The `furnishing` package implements the selected room-local generator.
The research concluded with experiment five's
[reviewed spatial configuration](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-5-results.md#final-subjective-review-and-recommendation),
experiment six's
[activity-driven inventory and stopping](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-6-results.md),
and experiment seven's
[assemblies and final matrix refinement](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-7-results.md#final-joint-review-and-matrix-sensitivity).
The archived condition was named **7AB-E0**. The annotated local Git tag
`local-furnishing-research` identifies this completed investigation at
`fe16e1e`, including all historical conditions and replay data.

The subsequent activity-lab investigation expanded the production catalogue and corrected mechanical floor continuity. The [production furnishing engine](furnishing-engine.md) describes the selected floor planner and unified interfaces.

The room decides what to acquire, where to put it and when to stop. The
world's inhabitants will be able to use the opportunities that actually
result. Intentions are preferences. An occasional incomplete or
unexpectedly multipurpose room is desirable.

## 1. Inputs and scope

Start with measured room-owned interior tiles, wall runs, openings,
architectural landing and opening-approach tiles, room degree and the
original shortest architectural route (lane). Supply the room ID and
an intended vector of cooking, eating, reading, writing, sleeping, bathing, lounging and storage intensities, in that order.
Each activity has an independent finite nonnegative intensity. The
floor planner supplies these vectors; tests can supply them manually. A room-local inventory seed
governs all random choices; default spaciousness is 1.

The floor analysis is produced by `floor_analysis.analyze_floor` and
`furnishing.prepare_floor`. The local generator uses the
selected room's tile graph and physical placements only, retaining its
architectural context. It returns separate physical placements and
acquisition/placement observations when requested. The production floor planner supplies intentions. Household capacity targets and game integration remain future development.

## 2. Offering kinds and physical objects

An offering is an inventory acquisition. A physical object is a placement
with a normal kind, identity, dimensions, oriented footprint, and interaction
geometry. A functional assembly is a single acquisition that commits several
ordinary physical objects together. Provenance describes how generation
occurred, while later affordance assessment depends on the resulting physical
placements.

| Offering | Physical objects |
| --- | --- |
| Range | One 1×1 range |
| Worktable | One variable-size table |
| Dining set | One variable-size table and at least one ordinary chair |
| Cupboard | One 1×1 cupboard |
| Writing station | One 1×1 desk and one chair |
| Bookcase | One wall-backed shelf, thickness one and variable length |
| Chair | One 1×1 independent chair |
| Bed | One 1×2 or 2×3 bed with a head orientation |
| Bedside stand | One 1×1 cabinet |
| Bathtub | One 1×2 or 1×3 tub |
| Washstand | One 1×1 wall-backed basin |
| Settee | One 1×2 or 1×3 wall-backed seat |
| Armchair | One 1×1 comfortable seat |
| Chest | One 1×1 or 1×2 chest |

A table and a desk may serve several activities. A chair can serve a table,
desk and reading opportunity at different times. Each distinct physical
chair provides one seat at any one time.

## 3. Activity-derived demand

Use this table of unscaled contributions. Normalize each activity row to
the original experiment-six total, then add the rows weighted by their
intensities.

| Activity | Range | Worktable | Dining set | Cupboard | Writing station | Bookcase | Chair | Row multiplier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cooking | 5 | 4 | 0 | 2 | 0 | 0 | 0 | 10/11 |
| Eating | 0 | 0 | 5 | 1 | 0 | 0 | 0 | 8/6 |
| Reading | 0 | 0 | 0 | 0 | 1 | 4 | 3 | 7/8 |
| Writing | 0 | 1 | 0 | 1 | 5 | 2 | 0 | 10/9 |

For offering j, the initial demand is
`D[j] = sum(activity[i] * row_multiplier[i] * matrix[i,j])`.
Row totals for the four rows above are 10, 8, 7 and 10 respectively. The four additional rows are below; all omitted entries are zero. The eating row directs its
table demand to dining sets. Independent worktables retain cooking
and writing contributions and can acquire seating or serve other
purposes. The historical sensitivity matrices are available at the research tag.

| Activity | Nonzero additional contributions | Normalized total |
| --- | --- | ---: |
| Sleeping | Bed 5, bedside stand 2, cupboard 1, chair 1, chest 1 | 10 |
| Bathing | Bathtub 5, washstand 3, cupboard 1, chair 1 | 8 |
| Lounging | Settee 4, armchair 4, worktable 1, bookcase 1 | 8 |
| Storage | Chest 5, cupboard 3, bookcase 2 | 8 |

Bathing, lounging and storage each have total 10 before normalization (multiplier 8/10). Keep the original acquisition order followed by the seven additional physical kinds. The first four activity inputs, supplied alone or with zero trailing intensities, retain the established lottery order.

## 4. Induced demand, satisfaction and repetition

Re-measure the current room's ordinary affordances between acquisitions.
Induced desire is added to the activity-derived weight, and actual
associated opportunities satisfy the desire.

| Source with ordinary access | Target | Gross induced demand | Residual demand |
| --- | --- | --- | --- |
| Desk with usable working face | Chair | 3 | 3 if no approachable chair serves it, otherwise 0 |
| Table | Chair | 2 × desired seats × pressure | 2 × max(0, desired − actual seats) × pressure |
| Range with reachable standing use | Worktable | 3 | 3 unless a table with standing preparation access is within five ordinary walking steps |
| Bookcase with reachable standing frontage | Chair | 2 × reading/(.5 + reading) | Same unless an approachable seat lies within five ordinary walking steps |

Table desired seats = `min(4, .5 * usable slots) * eating/(.5 + eating)`,
where usable slots include standing and seated interaction positions.
Pressure is 1 for tables acquired as dining sets and .25 for independent
worktables. Existing chairs, including assembly members, satisfy any
actual relationships they serve. Reading proximity uses ordinary reachable
paths to an adjacent approach to the seat. Induced gross and residual
demand are summed and independently capped at 8 per target kind.

Use the effective offering weight
`(initial demand + capped residual demand) / (1 + repetition * acquisitions)`.
The denominator counts acquisitions of that offering kind, so chairs acquired
with a dining set or writing station count towards actual seating but have
no independent chair acquisition count.

| Offering | Repetition coefficient |
| --- | ---: |
| Range | 5 |
| Writing station | 3 |
| Dining set | 2.5 |
| Worktable | 1.5 |
| Cupboard | 1.5 |
| Bookcase | .5 |
| Chair | 1 |
| Bed | 3 |
| Bedside stand | 1.5 |
| Bathtub | 5 |
| Washstand | 3 |
| Settee | 2 |
| Armchair | 1.5 |
| Chest | 1 |

All counts begin at zero for an empty room. The coefficients express
different diminishing returns and permit exceptional abundance. Sizes
within an offering kind share the same acquisition count.

## 5. Offering feasibility and probabilistic choice

For each positive-weight offering, test just enough legal placements to
establish that it is feasible. For a single object use the
`RoomAccess.inspect` legality checks over its size/pose catalog, stopping
at the first feasible pose. For an assembly the primary pose must permit
at least one new ordinary approachable and mechanically legal chair.
For a writing station this is its canonical working position. For a
dining set it is an eligible external table edge.

An offering with no legal placement receives zero selection probability.
Draw the next offering from the remaining effective weights and STOP
(section 9). A kind receives weight once regardless of candidate count.
After the offering is chosen, enumerate sizes and placements, then sample
size and pose in separate lotteries. The generator recomputes demand and
feasibility after every successful acquisition.

## 6. Dimension and spatial placement

Use the following ordered size catalogs with uniform intrinsic priors.

- Tables (independent and dining-set primary): 1×1, 1×2, 1×3, 1×4,
  1×6, 1×8, 2×3, 2×4, 2×6, 2×8.
- Bookcases: 1×1, 1×2, 1×3, 1×4, 1×6, 1×8 with wall-aligned back.
- Beds: 1×2 and 2×3; all cardinal head orientations, access from sides or foot.
- Bathtubs and settees: 1×2 and 1×3; tubs flexible, settees wall-backed.
- Chests: 1×1 and 1×2, flexible orientations.
- Other physical objects are 1×1.

Enumerate nonduplicate flexible rectangle orientations, supported bookcase and settee orientations, and all cardinal bed heads. For each feasible size, take the maximum spatial
quality over orientations at each anchor and average the best three
distinct anchors (or all available anchors if fewer). Spatial quality
is the selected spatial-clearance and circulation product, additionally
multiplied by the assembly capacity factor for dining sets (section 7).
Size weight is

```text
intrinsic prior × (0.05 + 0.95 × mean best-anchor quality)
```

A size with no legal pose has weight zero. Sample over these size weights
and then sample the conditional placement from its pose weights.

### Placement weight

Use architectural factors, coarse directed affinities, fine spatial
affinities, functional clearance and soft circulation, multiplied together.
For assembly primary poses multiply in the seating capacity factor.

Architectural factors include 1 + .25 × (interior neighboring cells − 1)
for one-tile objects except chairs. For rectangular objects use four times
the room-interior perimeter fraction in place of neighbor count. Wall-backed
rectangular objects receive 1 + .25 × min(4, supporting wall-run length − 1). Beds get a factor of 2 when their head is against a supporting wall, otherwise 1.
Bookcases and desks prefer lower room degree (factor
`1/(1+.3*max(0, degree-1))`) and receive .7 if their perimeter/neighbors
touch the original lane. Chairs receive .25 on the original lane or
opening approaches.

Coarse affinities are directional candidate-to-existing physical kinds.
Apply the multiplier raised to a proximity exponent of 1 for cardinal
footprint contact, .6 anywhere else in the same room. For each target
kind use its strongest proximity only.

| Candidate | Preferred existing kinds and multipliers |
| --- | --- |
| Range | Worktable ×4 |
| Worktable | Range ×6 |
| Cupboard | Worktable ×6, range ×3 |
| Bookcase | Desk ×4, bookcase ×1.5, range ×.2 |
| Desk | Bookcase ×4, range ×.2 |
| Chair | Desk ×6, worktable ×6 |
| Bedside stand | Bed ×3 |
| Bed | Bedside stand ×2 |

Fine spatial multipliers use the strongest applicable match per target
kind: chair on a desk's canonical working face ×40, chair on a table
perimeter ×12, worktable within 0–2 actual walking steps of a range's
working face ×8 or within 3–5 ×3, bookcases aligned end-to-end with
the same back normal ×4. Table/range walking distance uses the
mechanical local graph and excludes the candidate footprint.

Functional clearance quality Q rewards reachable interactions, clear
withdrawal space, and lack of crowding. For each interaction slot, immediate
use contributes two thirds and the clear tile behind it one third.
A chair prioritizes withdrawal from its associated desk/table, or the
fraction of clear neighboring tiles for standalone placement. For other
objects Q is .8 times mean slot quality plus .2 times separation
from other nonchair, nonaligned footprints over the room-interior
perimeter. Clearance weight is `4^(Q-1) * 2^(-D)`, where D is the sum
of decreases in earlier objects' qualities capped at 1.

Soft circulation uses the original architectural lane plus endpoints.
Conflict C is the fraction of reachable interactions on that route
(for chairs, the indicator that their anchor lies on it).
The multiplier is `4^(-C) * 2^(-I-L)`, where I is the sum of increases
in prior-object conflict capped at 1 and L is the fraction of the
one-tile route shoulders occupied by the candidate. Original lane
reference remains enabled, adaptive ordinary circulation legality
is required, in-use interference weighting and 3×3 openness weighting
are disabled.

These are the reviewed experiment-five settings. The implementation
retains detailed weighting formulas in `rectangular_architecture`,
`rectangular_matches`, `rectangular_score`, `RoomSpace.score`,
`size_summary` and `size_weights`.

## 7. Functional assembly construction

A writing station uses one desk and one new chair on its canonical
working face. A dining set uses a table and an ordinary seating population
sampled with its dimensions and intended eating intensity.
For perimeter P = 2(width+height) and deterministic quantile q:

```text
requested = min(10, max(1, ceil(P * (.35 + .2*eating/(.5+eating) + .2*q))))
```

For each primary pose, compute potential seats individually in the ordinary
clear network after placing the primary footprint. Candidate positions
must be empty, reached by the ordinary flood, outside architectural
endpoints, and preserve endpoint connectivity when occupied. This proves
an approachable first chair. Existing usable seats can serve the new
surface, while the assembly minimum requires one new chair.

Capacity factor = `min(1, potential/requested)^2`. Apply it both to
the size-suitability calculation and the table's pose weight. A legal
desk/chair pair has factor 1. The preferred population may be smaller
than the perimeter, and the factor saturates when enough individually
feasible positions exist.

Construct on a provisional copy of the room. Sample each new chair from
eligible positions at the primary surface using the usual spatial scoring.
Each must preserve mechanical access and ordinary endpoint continuity, have
an ordinary clear approach, and retain that approach for earlier new
chairs in the same assembly. Refresh the networks between chairs.
A writing station must have exactly one usable chair. A dining set must
have at least one. Continue toward the requested population until it is
reached or no further legal eligible chair is available. Record requested,
potential and achieved seats, rejected candidates and shortfalls. Commit
the complete valid assembly atomically, charge the full footprint
including chairs, and increment only the chosen offering's count.

## 8. Adaptive circulation and interaction accessibility

Footprints lie wholly within the attributed room, never overlap physical
objects or cover architectural endpoints. Ranges, cupboards and washstands require wall support and a working face. Shelves and settees require an uninterrupted supporting wall run and every front cell reachable. Desks, bedside stands and armchairs have one canonical working face and need no wall support. Tables, tubs and chests have flexible perimeters. Beds exclude the head edge from their flexible access. All flexible objects retain at least one mechanically reachable nonlanding interaction position. Choose a canonical face deterministically when needed.

Mechanical reachability uses the room tiles minus all nonchair occupied
tiles. Every remaining mechanically walkable room tile must stay reachable, including pockets away from ordinary endpoints. Preserve architectural endpoints and required working faces of fixed objects, every required wall-backed frontage tile, and at least one reachable interaction position for every flexible object. Chairs remain passable for this mechanical graph but occupy physical tiles. The all-interior-tile continuity correction was selected in activity experiment two.

Ordinary circulation uses the room tiles minus **all** occupied tiles,
including chairs. Every architectural endpoint (approach or landing in
the room) must remain clear and cardinally connected to the others.
Adaptive legality permits covering the original lane away from endpoints
if connectivity survives. The lane still contributes soft scoring.
`RoomCirculation` uses a witness connecting endpoints for fast exclusion
and an exact flood when the witness could be obstructed. An ordinary
seat is approachable when at least one cardinally adjacent tile is in
the reached clear network. Ordinary standing uses are clear reachable
interaction positions. Individual later approach loss and withdrawal
space are measured diagnostics. Assemblies validate their own new seats
on commitment; subsequent placements may change existing opportunities.

## 9. Probabilistic stopping

At each acquisition boundary calculate p, occupied footprint proportion
including chairs, and u, ordinary reachable clear proportion, both of
room-owned interior area. STOP competes with feasible offering weights
using

```text
STOP weight = spaciousness * (0.25 + 18*p + 40*p*p + 2*(1-u))
```

Default spaciousness is 1. Normalize STOP and feasible offering weights
together. The initial activity and induced demand influence termination
through their competing weights. A zero-vector empty room or an entirely
infeasible demand state terminates directly. Stop after at most 128
successful acquisition decisions as a safety bound. Named room recipes,
fixed tile budgets and mandatory activity scores play no role in this
working mechanism. A low-intensity room can finish sparsely, and a room
can stop before fulfilling an intention.

## 10. Independent realized activities

Re-measure the completed physical arrangement with
`furnishing.assess_activities`, using the ordinary clear network,
actual reachable positions and seat-surface associations. This routine
receives no intended vector, assembly labels or acquisition provenance.
Its evidence includes per-object clear standing and approachable seated
positions, shared seats, preparation and nearby reading associations,
and access limitations. Re-run it after a later physical change.

- Cooking capacity is the count of accessible ranges that have a table
  with reachable standing preparation edge within five ordinary walking
  steps. Give partial score support to accessible standalone ranges.
- Eating capacity is the number of distinct approachable chairs serving
  tables; also record largest group at one table.
- Reading capacity is the number of distinct approachable chairs within
  five ordinary walking steps of reachable bookcase frontage. Give
  partial score support to accessible shelves.
- Writing capacity is the number of distinct approachable chairs on
  desks' working faces. Give partial score support to accessible desks.

For comparison scores use saturation `x/(1+x)` with x equal to cooking
paired ranges + .25 accessible ranges, distinct dining seats, distinct
reading seats + .25 accessible bookcases, and distinct writing seats +
.25 accessible desks. Preserve the actual measured capacities and positions.
Sleeping, bathing, lounging and storage are evaluated independently from actual accessible furniture as described in the [production reference](furnishing-engine.md). The scalar scores are descriptive and have different units from intended
intensity. A shared chair counts once within each capacity and may appear
in several kinds of opportunity; simultaneous allocation is a separate
future concern.

## 11. Determinism and entry points

For the full production floor interface and stream derivation see [Production furnishing engine](furnishing-engine.md).

The public interface accepts a `FloorAnalysis` from the architectural
generator, via `prepare_floor`. This derives the ordinary opening and
landing constraints and original lane once per floor. A caller can supply
an explicitly measured lane in the resulting `FurnishingFloor`, as
Tower Lab does for the two narrow-room scenarios.

```python
from floor_analysis import analyze_floor
from furnishing import InventorySettings, assess_activities, furnish_room, prepare_floor

floor = prepare_floor(analyze_floor(base_map, exterior_door=exterior_door))
settings = InventorySettings(activities=(0.4, 0.9, 0.2, 0.0), seed=29)
layout, terminal = furnish_room(floor, room_id, settings)
realized = assess_activities(floor, room_id, layout.placements)
```

Here `base_map` is an architectural `BaseMap` and `room_id` identifies
a room in the measured floor. Set `exterior_door` to its position on the
ground floor or `None` on an upper floor. The selected generator
uses an upward destination on ordinary floors. At the summit, the lane targets the nearest reachable tile in the measured farthest room, without reserving an invented upward landing.

The returned `Layout` contains individual physical placements in order,
including each assembly member, and their physical placement decisions.
The terminal `InventoryDecision` describes STOP or infeasible demand.
`initial` can supply existing physical placements. Only those belonging
to the chosen room are included, and they count as individual acquisitions.
Stable IDs are room-local. When combining placements across rooms, use
the room ID together with the local furnishing ID.

Optional `observer` receives each acquisition's ordered demands,
probabilities, quantile, assembly member list and seating result, where
applicable, plus the termination decision. `placement_observer` receives
the primary placement decision, weighted legal poses, and per-pose
rejections. Candidate records for other sizes can be recomputed from the
pre-placement history using the same scorer. `checkpoint` is called
during feasibility and placement work and may raise to cancel. Observation
does not affect the random streams or results. Rejection grids and viewer
snapshots are only collected for observers.

Random quantiles are keyed by inventory seed, acquisition index and stream:
1 for kind/STOP, 2 for size, 3 for primary pose, 4 for requested seating,
5 plus member index for chair positions. Stable candidate ordering
and explicit quantiles permit observed/unobserved equivalence; geometry or
prior decisions can cause the sequence to diverge naturally.

| Implementation | Responsibility |
| --- | --- |
| [model.py](../src/furnishing/model.py) | Physical records, decision evidence and preparation of measured floor constraints |
| [inventory.py](../src/furnishing/inventory.py) | Offering matrix, demand, feasibility, repetition, STOP and acquisition |
| [assemblies.py](../src/furnishing/assemblies.py) | Primary assembly feasibility, scoring and provisional chair construction |
| [geometry.py](../src/furnishing/geometry.py) | Physical size, orientation, footprint and mechanical legality |
| [circulation.py](../src/furnishing/circulation.py), [use.py](../src/furnishing/use.py) | Ordinary connectivity and accessible use |
| [placement.py](../src/furnishing/placement.py), [space.py](../src/furnishing/space.py) | Placement, affinity, clearance and size scoring |
| [activities.py](../src/furnishing/activities.py) | Independent measurement |
| [tower_lab_model.py](../src/tower_lab_model.py), [tower_lab.py](../tower_lab.py) | Development tool, incremental observation and replay |

Inspect the selected outcomes in [Tower Lab](tower-lab.md) with these commands.

```sh
venv/bin/python tower_lab.py --scenario narrow --inventory-seed 29 --activities 0 1 0 0
venv/bin/python tower_lab.py --scenario l-shaped --inventory-seed 29 --activities 0 0 1 .8
```

These reproduce the selected narrow dining room and reference-table
library. Historical case IDs belong to the archived checkout.
Tower Lab displays the acquisition, normalized weights, rejection
diagnostics, proposed sizes and poses, assembly membership, and
replayable physical observations.

## 12. Limitations and deferred work

The sensitivity check left writing's table preference deliberately
nonzero to preserve plausible reference-table libraries. A solitary
oversized independent table under pure writing demand remains possible.
Independent tables still have the geometry-sensitive size prior floor;
count saturation treats small and large instances alike. Greedy seating
potential counts individually legal seats, so potential can exceed achievable
simultaneous seats. Later furniture can reduce ordinary use of earlier
stations. Intended support can remain incomplete, and the normalized
scores assume available books and surfaces, without simulating food,
inhabitant schedules, competition or shared resource occupancy.

Observed generation for the selected matrix in the final 30-input
sensitivity cohort has median .38 seconds and maximum 34.19 seconds for
a spacious hall with multiple variable-size sweeps (three workers).
In the archived measurements, the maximum numeric observed snapshot is 162,008 bytes, separate from
process memory; the largest serialized inventory trace is 19,316 bytes.
Feasibility probes normally terminate early, but scoring all poses and
sizes for large rooms and testing primary assembly seat potentials
consume most of the cost. Production adaptation should measure these
costs on representative level-scale input before adding abstractions
or performance changes.

The final study confirmed local mechanical reachability and ordinary
endpoint connectivity on every measured room across the variants.
[Final experimental evidence](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-7-results.md#final-joint-review-and-matrix-sensitivity)
documents the intended/realized tradeoffs and preserved surprises.
Level activity allocation, new furnishing catalog entries, resource
availability, inhabitant navigation and behavior, movable furniture,
production integration and decoration remain separate work.

## 13. Consolidation verification

The extraction compared all 30 E7-Mxxx-E0 sensitivity cases with fresh
runs of the archived implementation in the same Python environment.
Seven additional targeted inputs covered zero and infeasible demand,
irregular rooms, three endpoints, nonempty initial placements in the same
and another room, and generated floors. Two repeated cases confirmed
determinism. All 39 comparisons passed. The comparison matched the
ordered acquisition trace, demand and STOP lotteries, physical placements,
assembly membership, size and pose choices, legal primary pose weights
and rejections, ordinary networks and independently evaluated affordances.
Discrete outcomes and numerical values agreed exactly. Historical
comparison-only spatial mass summaries and disabled-rule fields were
omitted; the active candidate fields and selected scores were compared.
The regular tests retain the narrow four-seat dining set and the library
with two incidental dining seats, alongside geometry, demand, circulation,
room independence and replay tests.
