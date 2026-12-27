# Production furnishing engine

The chosen activity planner and room-local furnishing mechanism now live in `src/furnishing/`. They can furnish existing tower geometry independently of the game, renderer and inhabitants. The normal playable generation pipeline uses these components for all ten floors. GameMap stores the compact furnished room records and derives its ordinary movement mask and occupancy index from them. See the [game integration report](furnished-game.md).

## Responsibilities and entry points

| Component | Responsibility |
| --- | --- |
| `floor_analysis.py` | Measure room-owned tiles, openings, routes, landings and wall runs from the architecture |
| `furnishing/planning.py` | Build the attributed room graph, measure architectural exposure, distribute intended activities |
| `furnishing/inventory.py` | Acquire feasible physical offerings, select STOP and coordinate assemblies |
| `furnishing/spatial.py` | Spatial preferences, contact classes and directed affinities |
| `catalogue.py`, `placement.py` | Lazy placement partitions, exclusion indices, spatial influences, weighted size and pose selection |
| `geometry.py`, `connectivity.py`, `circulation.py`, `assemblies.py` | Physical legality, room-local bitboards, movement and assembly transactions |
| `furnishing/pressure.py`, `furnishing/reflow.py` | Rank group moves and preserve capacity, access and protected routes |
| `furnishing/floor.py` | Stable room streams, final physical furniture and per-room assembly membership |
| `furnishing/activities.py`, `use.py` | Measure physically accessible affordances from completed placements |

The floor planner receives areas and connections, arrival and destination room IDs. It never reads candidate furniture positions, room-internal tile paths or realized activities. The local generator receives independently allocated intensities and the room's architectural constraints. It is free to stop early. A later evaluation measures opportunities without reference to intentions or acquisition provenance.

```python
from floor_analysis import analyze_floor
from furnishing import allocate_activities, furnish_floor, occupied_tiles
from generation_seeds import GenerationSeeds, Stream
from furnishing.assessment import assess_room
from maze.create import TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, tower

seeds = GenerationSeeds(42)
architecture = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE,
                     seeds.rng(Stream.GEOMETRY))
level = 8
analysis = analyze_floor(architecture.levels[level - 1])
intentions = allocate_activities(analysis, seeds, level)
furnished = furnish_floor(analysis, seeds, level, assignments=intentions)
room = furnished.rooms[1]
for item in room.placements:
    print(item.offering.id, item.offering.kind, item.site.position,
          occupied_tiles(item.site))
realized = assess_room(furnished, 1)
print(room.intended, realized.capacities)
```

`furnish_floor` computes assignments itself when they are omitted. It accepts a measured `FloorAnalysis` or a prepared `FurnishingFloor`, returning a `FurnishedFloor` containing individual `FurnishedRoom` records. `furnish_assigned_room` is useful when the caller already has a local intention vector and seed. `furnish_room` remains the observable local generator for Tower Lab. It can accept the historical four-intensity tuple, or the unified eight-element vector. For development tools, `furnishing.assessment.assess_activities(floor, room_id, placements)` independently evaluates arbitrary placements.

At ground level pass `exterior_door=architecture.exterior_door` to `analyze_floor`; the interior arrival approach is reserved. The summit has no upward landing. The existing architectural analysis identifies a farthest room as the graph destination. Production preparation preserves arrival and opening approaches, using a soft lane to the nearest reachable tile in that destination room. This preparation was already present in the corrected catalogue reference and is covered by the complete-tower comparison. The eventual game may impose separate requirements on Bob's summit.

## Intended activities across the floor

The selected exposure/adjacency lottery was called H2 in the activity experiments. Human blind review and quantitative evidence supported the inexpensive exposure-weighted and immediate-neighbor variants. The more sophisticated collective optimizers did not establish a consistent perceptual advantage sufficient to justify their complexity. The production decision retains the simple sequential H2 rule. No alternate experimental planner is included.

Each floor receives total intensity `.03 × interior tile count`, in the following stable order. The fractions sum to one; room activity intensities remain independent and need not sum to one.

| Activity | Floor fraction | Exposure preference |
| --- | ---: | ---: |
| Cooking | .15 | 0 |
| Eating | .15 | +.4 |
| Reading | .10 | −.4 |
| Writing | .10 | −.2 |
| Sleeping | .15 | −.7 |
| Bathing | .10 | −1 |
| Lounging | .15 | +.2 |
| Storage | .10 | 0 |

Shortest graph paths count each distinct open connection between rooms once, including doors. Equal shortest paths share probability uniformly. Let `B(r)` be the fraction of shortest paths between uniformly drawn ordered distinct room pairs passing through r as an intermediate vertex, excluding the pair endpoints. Let `S(r)` be the fraction of shortest arrival-to-destination paths containing r, including the endpoints. Exposure `E(r) = (B(r) + S(r))/2` is absolute and does not min/max normalize a floor. For one room, B is zero and S is one. The calculation uses breadth-first path lengths and multiplicities, works one intermediate vertex at a time, and retains no cubic transit array.

Split each activity total into concentrations by uniformly drawing a fraction of remaining demand and then a room-choice quantile. Repeat while the remainder exceeds `.25/2` (at most 127 attempts), assigning any final positive remainder with its own quantile. Shuffle the concentration indices once, using an independent stream. During the lottery for activity a, room r receives weight

```text
area(r) * exp(4 * preference(a) * E(r)) * exp(2 * N(r,a) / (m + N(r,a)))
```

Here `m` is total concentration mass / room count, and `N` is intensity already allocated to all directly adjacent rooms for activities related to a. Relationships are undirected cooking/eating, sleeping/bathing, reading/writing and storage/cooking. The same room does not contribute. The saturating function keeps the boost bounded, and every room has positive weight. A concentration is irrevocably assigned by its stored quantile; final accumulation uses the original concentration order. The planner never seeks population targets or feeds physical shortcomings back into the allocation. Stable ordering and floating-point operation order reproduce the selected draws exactly.

## Physical objects and affordances

The unified catalogue includes range, worktable, cupboard, bookcase, desk, chair, bed, cabinet, bathtub, washstand, settee, armchair and chest. The [local furnishing reference](local-furnishing.md) describes the acquisition matrix, sizes, legality, seating and STOP. A room selects offerings before selecting size and pose. `SizedOffering` identifies the physical object and catalogue size; `Site` or `RectSite` records origin and working face, with the rectangular pose and its footprint. Treat `(floor identity, room ID, furnishing ID)` as the physical identity, even for objects spanning multiple tiles. `FurnitureAssembly` stores the acquisition kind and ordered member IDs for generation provenance. Dining and writing groups carry their chairs. A sleeping group carries one or two cabinets beside the head of a bed. Independent cabinets and attached cabinets both provide storage through their working face. Physical evaluation depends only on placed objects. A chair belonging to an assembly can serve another table later.

The room owns one catalogue from the first draw to the last move. Once acquisition stops, [bounded reflow](local-furnishing.md#finishing-the-room) reuses the compiled partitions with live occupancy and preserves the complete inventory. Each accepted move retains usable assembly seats and all eight realized capacities. A protected-route check limits severe detours. The pass takes no random draws.

Final room records retain the exact physical placements, assembly membership, initial intent, room seed and termination reason. Candidate-time availability sets and size-draw quantile fields have been removed from the physical types. Final records discard acquisition histories. The placement catalogue compiles only selected kind/size partitions, uses tile-to-placement bitsets to exclude conflicts, and validates elected placements. Its indices, influence fields and rejected-placement masks are room-scoped and discarded once generation ends. The production path avoids storing acquisition history. `interaction_tiles` derives interaction positions from the saved physical pose and working face. `assess_activities` measures ordinary accessible standing/approachable seated positions, associated preparation tables, reading seats, dining seats and writing seats, plus typed opportunities for the four additional activities. It also gives usable capacities and descriptive saturation scores. The diagnostic assessment belongs to `furnishing.assessment`. The inventory and household AI use `furnishing.activities.room_affordances` for reachable interactions and activity associations. Its result contains availability data. The inventory measures the current room between draws as required by induced demand and STOP.

A bed offers up to its width in accessible sleeping places, capped by accessible standing positions. Each usable bathtub or washstand counts one bathing facility (scores count washstands at half strength). Each accessible settee frontage tile offers a comfortable seat; an accessible armchair offers one. Each usable chest, cupboard and bookcase offers one storage facility. Exclude landings from new opportunities. Actual capacities and positions are stored separately from intended intensities, and opportunities can overlap in their use of the same furniture.

Mechanical passability permits chairs but blocks other furniture; every remaining mechanical floor tile must be reachable. Ordinary circulation excludes all furniture, including chairs. Every bare room tile must remain in the cardinally connected component containing all required approaches and landings, after each accepted primary and provisional chair placement. Mechanical access through chairs remains distinct and supports seated interactions. The all-bare-floor rule corrects chair-isolated pockets exposed during the placement catalogue review.

## Deterministic streams and observation

The existing `GenerationSeeds` stream IDs 1–5 remain stable. The gameplay generator revision is 12. Geometry uses 1, legacy room planning 2, entity population 3, decoration 4 and simulation 5. New production concentrations use stream 7, room furnishing 8 and assignment permutation 310. Floor-wide streams use SeedSequence `[stream, floor, master_seed]`; a room seed is a uint64 draw in `[0, 2**32)` from `[8, floor, master_seed, room_id]`. Independent floors and rooms may be generated in any order. Decoration variants do not affect these streams. Room planning stream 2 remains reserved for prototype tools and older generation history. The catalogue room uses one Python `Random((room_seed << 32) | 0x504C4142)` stream, matching the selected experimental implementation. Each retry consumes a fresh draw; other rooms remain independent. Optional cabinet draws use a separate stream keyed by room seed and bed ID. Furnishing revision 3 added the finishing pass. Revision 4 added sleeping groups and cabinets. Revision 5 exempts internal contacts from group priority and protects cabinet working faces during relocation. The save format independently has version 6.

An explicit `allocation_seed` appends a seed word to both allocation streams, allowing historical reproduction. A nonzero `furnishing_variant` appends a word to the room-seed sequence. Neither is part of the ordinary default. Experiment-four cases used allocation seeds 20261220–24 and variants 0 and 1. The graph observer receives each concentration, original index and assigned room in processing order. The optional local observer receives acquisition events containing initial offering probabilities, failed offerings, the selected offering and its committed members, and finally the termination reason. `retain_decisions=False` avoids accumulating local acquisition records. Tower Lab reconstructs the acquisition prefix, probes fresh catalogue candidates and displays the finished room as a separate final step. No UI or activity-lab dependency enters the production package.

Use [Tower Lab](tower-lab.md) with `--planned` to inspect an actual room's production allocation and seed. See the [equivalence report](furnishing-verification.md) and [performance report](furnishing-performance.md) for the current fingerprints and earlier catalogue timings.
