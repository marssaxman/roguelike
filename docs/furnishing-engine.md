# Production furnishing engine

The chosen activity planner and room-local furnishing mechanism now live in `src/furnishing/`. They can furnish existing tower geometry independently of the game, renderer and inhabitants. The active playable generation pipeline still uses its existing room planner. The next integration milestone will connect physical furnishings to gameplay.

## Responsibilities and entry points

| Component | Responsibility |
| --- | --- |
| `floor_analysis.py` | Measure room-owned tiles, openings, routes, landings and wall runs from the architecture |
| `furnishing/planning.py` | Build the attributed room graph, measure architectural exposure, distribute intended activities |
| `furnishing/inventory.py` | Acquire feasible physical offerings, select STOP and coordinate assemblies |
| `geometry.py`, `circulation.py`, `placement.py`, `space.py`, `assemblies.py` | Physical legality, connected routes, size and pose preferences, assembly construction |
| `furnishing/floor.py` | Stable room streams, final physical furniture and per-room assembly membership |
| `furnishing/activities.py`, `use.py` | Measure physically accessible affordances from completed placements |

The floor planner receives areas and connections, arrival and destination room IDs. It never reads candidate furniture positions, room-internal tile paths or realized activities. The local generator receives independently allocated intensities and the room's architectural constraints. It is free to stop early. A later evaluation measures opportunities without reference to intentions or acquisition provenance.

```python
from floor_analysis import analyze_floor
from furnishing import allocate_activities, furnish_floor, occupied_tiles
from generation_seeds import GenerationSeeds, Stream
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
realized = furnished.assess_room(1)
print(room.intended, realized.capacities)
```

`furnish_floor` computes assignments itself when they are omitted. It accepts a measured `FloorAnalysis` or a prepared `FurnishingFloor`, returning a `FurnishedFloor` containing individual `FurnishedRoom` records. `furnish_assigned_room` is useful when the caller already has a local intention vector and seed. `furnish_room` remains the observable local generator for Tower Lab. It can accept the historical four-intensity tuple, or the unified eight-element vector. Given a room record, `assess_activities(floor, room_id, placements)` independently evaluates arbitrary placements.

At ground level pass `exterior_door=architecture.exterior_door` to `analyze_floor`; the interior arrival approach is reserved. The summit has no upward landing. The existing architectural analysis identifies a farthest room as the graph destination. Production preparation preserves arrival and opening approaches, using a soft lane to the nearest reachable tile in that destination room. The earlier furnishing experiment excluded the summit, so this is a small documented extension of preparation, not a changed ordinary-floor rule. The eventual game may impose separate requirements on Bob's summit.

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

The unified catalogue includes range, worktable, cupboard, bookcase, desk, chair, bed, bedside stand, bathtub, washstand, settee, armchair and chest. The [local furnishing reference](local-furnishing.md) describes the acquisition matrix, sizes, legality, seating and STOP. A room selects offerings before selecting size and pose. `SizedOffering` identifies the physical object and catalogue size; `Site` or `RectSite` records origin and working face, with the rectangular pose and its footprint. Treat `(floor identity, room ID, furnishing ID)` as the physical identity, even for objects spanning multiple tiles. `FurnitureAssembly` stores the acquisition kind and ordered member IDs for generation provenance. Physical evaluation depends only on placed objects. A chair belonging to an assembly can serve another table later.

Final room records retain the exact physical placements, assembly membership, initial intent, room seed and termination reason. They discard candidate-time availability sets, size-draw quantiles and accumulated placement-decision histories. The search still calculates all required candidates and weights; the production path avoids storing history after each committed acquisition. `interaction_tiles` derives interaction positions from the saved physical pose and working face. `assess_activities` measures ordinary accessible standing/approachable seated positions, associated preparation tables, reading seats, dining seats and writing seats, plus typed opportunities for the four additional activities. It also gives usable capacities and descriptive saturation scores. Normal generation does not perform a final affordance assessment automatically. The inventory continues to measure the current room between draws as required by induced demand and STOP.

A bed offers up to its width in accessible sleeping places, capped by accessible standing positions. Each usable bathtub or washstand counts one bathing facility (scores count washstands at half strength). Each accessible settee frontage tile offers a comfortable seat; an accessible armchair offers one. Each usable chest, cupboard and bookcase offers one storage facility. Exclude landings from new opportunities. Actual capacities and positions are stored separately from intended intensities, and opportunities can overlap in their use of the same furniture.

After each placement, all bare floor tiles in a room must form one cardinally connected component containing every opening approach and landing. Every furniture footprint, including a chair, blocks ordinary movement. The separate mechanical check permits chairs for seated interactions and retains the earlier experiment-two protection against isolated mechanical floor. The earlier endpoint-only ordinary check allowed pockets reachable only by crossing chairs. Historical layouts may therefore change even with the same seeds.

## Deterministic streams and observation

The existing `GenerationSeeds` stream IDs 1–5 and gameplay generator revision 1 remain unchanged. Geometry uses 1, legacy room planning 2, entity population 3, decoration 4 and simulation 5. New production concentrations use stream 7, room furnishing 8 and assignment permutation 310. Floor-wide streams use SeedSequence `[stream, floor, master_seed]`; a room seed is a uint64 draw in `[0, 2**32)` from `[8, floor, master_seed, room_id]`. Independent floors and rooms may be generated in any order. Decoration variants do not affect these streams. Each local draw retains its original `[room_seed, acquisition_index, stream]` key.

An explicit `allocation_seed` appends a seed word to both allocation streams, allowing historical reproduction. A nonzero `furnishing_variant` appends a word to the room-seed sequence. Neither is part of the ordinary default. Experiment-four cases used allocation seeds 20261220–24 and variants 0 and 1. The graph observer receives each concentration, original index and assigned room in processing order. The local inventory observer and placement observer retain their existing detailed diagnostic interface; `retain_decisions=False` avoids accumulating local decision histories. No UI or activity-lab dependency enters the production package.

Use [Tower Lab](tower-lab.md) with `--planned` to inspect an actual room's production allocation and seed. See the [equivalence report](furnishing-verification.md) and [performance report](furnishing-performance.md) for the extraction checks and next optimization decisions.
