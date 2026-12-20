# Local furnishing and emergent inventory

**Selected working configuration.** The local furnishing experiments are
complete. Carry forward experiment five's [reviewed spatial
configuration](furnishing-experiment-5-results.md#final-subjective-review-and-recommendation)
and experiment seven's combined mechanism, with the final
[activity matrix refinement](furnishing-experiment-7-results.md#final-joint-review-and-matrix-sensitivity).
In Tower Lab and the experimental implementation this is **7AB-E0**.
The original 7AB matrix and all other experimental conditions remain
independently reproducible.

The room decides what to acquire, where to put it and when to stop. The
world's inhabitants will be able to use the opportunities that actually
result. Intentions are preferences. An occasional incomplete or
unexpectedly multipurpose room is desirable.

## 1. Inputs and scope

Start with measured room-owned interior tiles, wall runs, openings,
architectural landing and opening-approach tiles, room degree and the
original shortest architectural route (lane). Supply the room ID and
an intended vector of cooking, eating, reading and writing intensities.
Each activity has an independent finite nonnegative intensity. The
current tests supply these vectors manually. A room-local inventory seed
governs all random choices; default spaciousness is 1.

The floor analysis is produced by `floor_analysis.analyze_floor` and
`furnishing_experiment.prepare_floor`. The local generator uses the
selected room's tile graph and physical placements only, retaining its
architectural context. It returns separate physical placements and
acquisition/placement observations. Level-scale distribution of
intentions, household capacity targets and production game integration
are future development.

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
Row totals are 10, 8, 7 and 10 respectively. The eating row directs its
table demand to dining sets. Independent worktables retain cooking
and writing contributions and can acquire seating or serve other
purposes. The original 7AB eating entry of 1 is still available for
historical replay and catalog comparison.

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

All counts begin at zero for an empty room. The coefficients express
different diminishing returns and permit exceptional abundance. Sizes
within an offering kind share the same acquisition count.

## 5. Offering feasibility and probabilistic choice

For each positive-weight offering, test just enough legal placements to
establish that it is feasible. For a single object use the existing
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
- Other physical objects are 1×1.

Enumerate nonduplicate horizontal/vertical table orientations and supported
bookcase orientations. For each feasible size, take the maximum spatial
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
objects receive 1 + .25 × min(4, supporting wall-run length − 1).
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
objects or cover architectural endpoints. Ranges and cupboards require
wall support and a working face; a shelf requires an uninterrupted
supporting wall run and every front cell reachable. Desks have one
canonical working face and need no wall support. Tables have flexible
perimeters with at least one mechanically reachable nonlanding position
at all times. Choose a canonical face deterministically when needed.

Mechanical reachability uses the room tiles minus all nonchair occupied
tiles. Preserve architectural endpoints and required working faces of
ranges, cupboards, desks, chairs and bookcase frontage, plus at least
one reachable perimeter position per table. Chairs remain passable
for this mechanical graph but occupy physical tiles.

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
`furnishing_activities.assess_activities`, using the ordinary clear network,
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
The scalar scores are descriptive and have different units from intended
intensity. A shared chair counts once within each capacity and may appear
in several kinds of opportunity; simultaneous allocation is a separate
future concern.

## 11. Determinism and entry points

Pass the chosen room ID and `InventorySettings(activities=..., seed=...,
condition="7AB-E0", spaciousness=1.)` to
`furnishing_inventory.generate_inventory` with a prepared experiment floor.
It returns a `Layout` of physical placements and decisions and the terminal
inventory decision. Acquisitions and assembly members receive stable IDs.
The generator filters initial placements and walkable tiles to the chosen
room. In the current architecture the caller supplies each room's local
stream seed independently of other room inventories.

Random quantiles are keyed by inventory seed, acquisition index and stream:
1 for kind/STOP, 2 for size, 3 for primary pose, 4 for requested seating,
5 plus member index for chair positions. Stable candidate ordering
and explicit quantiles permit observed/unobserved equivalence; geometry or
prior decisions can cause the sequence to diverge naturally.

| Implementation | Responsibility |
| --- | --- |
| [furnishing_inventory.py](../src/furnishing_inventory.py) | Offering matrix, demand, feasibility, repetition, STOP, acquisition |
| [furnishing_assemblies.py](../src/furnishing_assemblies.py) | Primary assembly feasibility and scoring, provisional chair construction |
| [furnishing_geometry.py](../src/furnishing_geometry.py) | Physical size, orientation, footprint and mechanical legality |
| [furnishing_circulation.py](../src/furnishing_circulation.py), [furnishing_use.py](../src/furnishing_use.py) | Ordinary connectivity and accessible use |
| [furnishing_rectangles.py](../src/furnishing_rectangles.py), [furnishing_space.py](../src/furnishing_space.py) | Placement, affinity, clearance and size scoring |
| [furnishing_activities.py](../src/furnishing_activities.py) | Independent measurement |
| [tower_lab_model.py](../src/tower_lab_model.py), [tower_lab.py](../tower_lab.py) | Opt-in lab, incremental observation and replay |

Example selected mechanism in Tower Lab:

```sh
venv/bin/python tower_lab.py --mode inventory --scenario narrow --inventory-condition 7AB-E0 --inventory-seed 29 --activities 0 1 0 0
```

The historical 6A/6B fixed-budget conditions, 6C dynamic control, 7A,
7B, original 7AB, and other matrix variants are experimental alternatives.
Tower Lab exposes the selected acquisition, normalized weights, rejection
diagnostics, proposed sizes/poses, assembly membership and replayable
physical observations. The lab's default experimental mode and production
game defaults retain their historical behavior.

## 12. Limitations and deferred work

The sensitivity check leaves writing's table preference deliberately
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
The maximum numeric observed snapshot is 162,008 bytes, separate from
process memory; the largest serialized inventory trace is 19,316 bytes.
Feasibility probes normally terminate early, but scoring all poses and
sizes for large rooms and testing primary assembly seat potentials
consume most of the cost. Production adaptation should measure these
costs on representative level-scale input before adding abstractions
or performance changes.

The final study confirms local mechanical reachability and ordinary
endpoint connectivity on every measured room across the variants.
[Final experimental evidence](furnishing-experiment-7-results.md#final-joint-review-and-matrix-sensitivity)
documents the intended/realized tradeoffs and preserved surprises.
Level activity allocation, new furnishing catalog entries, resource
availability, inhabitant navigation and behavior, movable furniture,
production integration and decoration remain separate work.
