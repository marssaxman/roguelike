# Local furnishing and emergent inventory

Each room acquires furnishings from a placement catalogue, stops stochastically and gets one bounded rearrangement pass. The catalogue serves both stages. [Demand exchange](furnishing-engine.md) assigns intentions across the floor.

## Demand and inventory

The eight activities are cooking, eating, reading, writing, sleeping, bathing, lounging and storage. Intensities are independent nonnegative preferences. They do not prescribe object or occupant counts. The following unnormalized activity matrix is implemented in inventory.py. Missing entries are zero.

| Activity | Offering contributions | Effective row total |
| --- | --- | ---: |
| Cooking | Range 5, worktable 4, cupboard 2 | 10 |
| Eating | Dining set 5, cupboard 1 | 8 |
| Reading | Writing station 1, bookcase 4, chair 3 | 7 |
| Writing | Worktable 1, cupboard 1, writing station 5, bookcase 2 | 10 |
| Sleeping | Sleeping group 5, cabinet 2, cupboard 1, chair 1, chest 1 | 10 |
| Bathing | Bathtub 5, washstand 3, cupboard 1, chair 1 | 8 |
| Lounging | Settee 4, armchair 4, worktable 1, bookcase 1 | 8 |
| Storage | Chest 4, cabinet 1, cupboard 3, bookcase 2 | 8 |

Each row is scaled to its effective total before contributing to a lottery. Eating's independent worktable coefficient is zero, while writing deliberately retains one. Four-intensity input is shorthand for a zero suffix. When those trailing values are zero the original offering ordering and summation order apply.

The physical arrangement induces additional needs. Desks induce seating, ranges preparation tables, bookshelves reading seats, and tables dining seats in proportion to usable frontage and eating demand. Existing functional associations satisfy some of this pressure. Gross and unmet induced demand are capped at eight per physical kind. Repetition divides total base and unmet demand by `1 + repetition * acquisitions` (range and bathtub 5, writing station and bed 3, dining set 2.5, settee 2, worktable/cupboard/cabinet/armchair 1.5, chair/chest 1, bookcase .5). Coordinated acquisitions count once for their offering.

Every successful acquisition changes occupied area, accessible space and induced demand. If p is occupied area fraction and u reachable ordinary clear fraction, STOP has weight `spaciousness * (.25 + 18*p + 40*p*p + 2*(1-u))`. Production spaciousness is one. Draw from positive offering weights and STOP. STOP can happen immediately. If an elected offering cannot be acquired, remove that offering for this draw and retry using the unchanged weights of surviving offerings and STOP. An unsuccessful acquisition changes neither physical state nor repetition. Exhaustion terminates as "no feasible demand". The safety bound is 128 successful acquisitions.

## Catalogue and spatial preference

A room owns its temporary catalogue. When an offering is elected, select a supported size before compiling candidate placements. The target footprint is `max(1, min(.22*free_area, 1.5+1.2*demand))`. A size with area A receives weight `1/(1+abs(A-target)/target)**2`. Failed sizes are removed from that attempt. A one-tile object does not gain extra votes merely because it fits many positions.

Each kind/size partition uses padded room bitboards to erode the actual interior mask by all pose offsets, intersecting directional wall backing where required. Intrinsically impossible working faces and protected approaches/landings are excluded. Pose and anchor order are stable. The catalogue stores candidate footprint, center and architectural log weight. Its tile-to-placement index maps a tile to the bitset of candidates occupying it. Commit excludes overlapping candidates and non-chair candidates occupying mandatory working faces. A newly requested partition incorporates all prior occupancies and faces.

The static weight combines architectural preferences (wall runs, bed head support, quiet areas for bookcases/desks, open perimeter and a soft original circulation lane) and dynamic preference at the candidate center. Each physical object contributes a local field within four cardinal steps, attenuated by distance. Large objects repel nearby candidates, shelves tolerate other shelving, and related items attract one another. Chairs strongly prefer positions at table and desk interactions. Cabinets share the shelving preference. A bedside role comes from an explicit sleeping group. The exact coefficients live in catalogue.py. The dynamic contribution is clamped to [-8, 8] in log-weight space. The lottery exponentiates static plus dynamic weight. Lazy fields incorporate previously placed objects in acquisition order and subsequently receive each new object's contribution.

Only elected candidates receive exact legality checks. An illegal candidate is removed for the remainder of the room's generation. Some excluded candidates could have become legal if another object later filled an isolated pocket. This conservative monotonic policy is an accepted feature of the selected algorithm. An assembly failure removes the elected primary only for that attempt. An independent acquisition can still consider it. Acquisition can leave eccentric arrangements and unused space.

The [spatial properties](../src/furnishing/spatial.py) table gives each kind a pressure strength, directional clearance weights, support and balance preferences, movement eligibility and contact classifications. The catalogue uses the same data for openness, shelving and surface attraction. Directed affinity weights belong in the pair table. Either direction exempts the pair from an unrelated-contact penalty.

The [pressure evaluator](../src/furnishing/pressure.py) measures clear layers along each edge. Freestanding pieces use all four edges. A back orients the front and sides, so turning the object turns its preferences. A wall-backed piece favors its front. A bed weights the foot at .4 and each side at .3, and rewards head support. Chairs count as open space for surfaces. Mechanical movement and ordinary floor access keep their own rules.

## Physical constraints and assembly transactions

RoomAccess tests footprint containment, overlap, reserved positions, wall backing, mandatory faces, flexible table access and circulation. All unoccupied interior floor must be in one cardinal component containing every required approach and landing. Every physical object, including a chair, obstructs ordinary movement. Mechanical access treats chairs as passable to preserve seated interaction semantics. Existing mandatory faces and required usable positions must remain reachable mechanically. The ordinary constraint also applies to each chair in a provisional assembly. The original through route is a preference, and valid rerouting remains possible.

A dining set elects a worktable, a writing station elects a desk. A provisional set grows by sampling its interaction positions for valid chairs, maintaining approachable seats. For rectangular tables, requested seats are `ceil(perimeter * (.35 + .2*eating/(.5+eating) + .2*quantile))` clamped to 1–10. A desk requests one. Failure to add the first chair abandons the entire provisional unit. Additional chairs may fail without abandoning a valid smaller set. Only successful assemblies commit members and update fields and repetition. Every member retains a separate physical ID, and ordered IDs record assembly membership.

A sleeping offering elects a bed by the usual size and pose lottery. A separate draw requests zero, one or two cabinets with probabilities .30, .40 and .30. Try the two lateral neighbors of the head in random order. A cabinet needs a clear ordinary working face outside landings, and must preserve sleeping capacity and all bare-floor connectivity. A failed attachment keeps the bed and any successful cabinet. A lone bed is a singleton. A group with cabinets records the bed first, then the attached IDs. An independent cabinet counts as storage too. It can be acquired for sleeping or storage demand.

[Assemblies](../src/furnishing/assemblies.py) use ordered member IDs with the primary first. They translate the member offsets, rotate surface seats with the primary and map bedside cabinets to the corresponding side of the new head. Member masks screen possible anchors. A move then checks the primary and each member as a transaction. The chair fast path uses the same protected ordinary faces as acquisition, including cabinet fronts, and checks connectivity with bitboards. A failed member rejects the whole move.

## Finishing the room

After STOP, the room revisits up to four groups in initial defect order, then footprint area and acquisition order. Even a group with no defect is eligible. Lone chairs stay put. For each visit, remove the group provisionally and rebuild the mask from the compiled partition and the other pieces' current footprints and required faces. This restores candidates previously excluded during acquisition. Contact penalties consider only neighbors outside the group. A cabinet beside a bed is internal only when the assembly lists both IDs. All members still occupy floor, affect usable frontage and contribute to their neighbors’ pressure. Use live influence and directional clearance over four cells, with opposing-side balance, wall support and working frontage. Chairs count as usable space around a surface.

Take the five strongest alternatives by primary score, add 0.7 times the change in neighbors' summed pressure and test the best combined gains first. The minimum gain is 0.25. Preserve supported bed heads, transform chairs with the surface and rotate each cabinet to its corresponding side at the new head. Commit only a complete legal layout that retains every usable assembly seat and at least the current capacity in each of the eight activities.

Check ordinary shortest distances between protected approaches and landings only after those tests. Compare with both the acquired room and the most recent accepted state. Reject a length increase of eight steps, or four steps with a length at least 1.5 times the reference. A rejection leaves the prior arrangement intact and the next shortlisted pose can still qualify. The room releases the catalogue when furnishing ends.

## Physical representation and independent evaluation

A sized offering carries kind, catalogue dimensions and stable identity. Its site carries room ID, anchor and working face. Rectangular sites add oriented pose. Footprints, supported dimensions, interactions and wall backing rules are defined in geometry.py. The independent assessor derives opportunities from actual physical objects and access, without consulting acquisition or intended demand. It distinguishes available standing positions, approachable seats and shared surfaces, and reports usable positions, capacities and descriptive saturation scores. A seat can have several plausible uses but cannot accommodate multiple people at once. See the [production engine](furnishing-engine.md) for public records and capacity definitions.

## Reproduction and observation

`furnish_floor` or `furnish_assigned_room` returns compact physical results without diagnostic history. `furnish_room` accepts explicit InventorySettings, optional initial placements, an observer and a cancellation checkpoint. Its acquisition events contain actual members, initial lottery weights and failed offerings. Its terminal event records STOP or exhaustion. The random stream is `Random((room_seed << 32) | 0x504C4142)` and the floor/room seed derivation is described in the production engine reference. Each bed uses a separate stream keyed by room seed and physical ID for cabinet count and side order. The finishing pass consumes no random draws. Furnishing revision 5 corrects internal contact priority and protects ordinary working faces during relocation.

| Module | Role |
| --- | --- |
| model.py, geometry.py | Physical types, catalogue sizes and poses, exact legality |
| connectivity.py, circulation.py, use.py | Bitboard reachability, independent ordinary route and interaction analysis |
| spatial.py | Kind preferences, contact classifications and pairwise affinities |
| catalogue.py | Lazy partitions, geometric erosion, placement exclusion and influence |
| placement.py, assemblies.py | Hierarchical lottery, deferred validation and provisional assembly |
| inventory.py | Demand, induced needs, repetition, STOP and acquisition events |
| pressure.py, reflow.py | Directional space, bounded relocation and circulation checks |
| activities.py, assessment.py | Accessible affordances and realized activity capacity |
| planning.py, floor.py | Demand exchange, independent local seeds and final physical records |

[Tower Lab](tower-lab.md) is the interactive inspector. The [verification report](furnishing-verification.md) documents corrected catalogue equivalence and accessibility regressions. The [performance report](furnishing-performance.md) records the earlier catalogue benchmark. Historical furnishing-lab and placement-lab records retain the earlier mechanisms and blind reviews.
