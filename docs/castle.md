# From maze to household

This note records the prototype recipe planner and the broader household design. The default game uses the later [activity and placement catalogue engine](furnishing-engine.md), described for gameplay in the [integration report](furnished-game.md). The recipe planner remains available through the prototype preview.

A guest can get from the banquet to the lord's study without passing through
the scullery. A burglar might prefer the scullery.

The generator already produces a connected tower, and the first-floor
prototype can pick a kitchen and an adjacent pantry and fit fixtures against
their walls. The next goal is a furnished tower worth exploring on its own.
Generated openings supply architectural connectivity for planning and
traversal checks. [Interior doors](doors.md) now supply physical state and
actor-local traversal costs in the furnished production tower.

Room function, formality, access and nearby activity guide the seeded
choices. A room recipe specifies what must fit and what can vary. The
realized room plan gives furnishing, loot and later population a common
description of the space.

## Preserve the building

The existing [generator](../src/maze/create.py) starts with the three rooms
of the Lair of Bob. It grows the castle downward, using the upper footprint
to constrain each floor underneath, and reverses the result for play.
[Connections and stairs](../src/maze/connect.py) provide a connected
floor, extra loops, vertically aligned stair sites and a preference for
remote arrivals. Keep that achievement independently reproducible and
inspectable. The original bottom-up design notes are part of its history.

`TowerMap` holds the floors from the ground up and the exterior door's
position. Every floor's `BaseMap.entry` is an interior arrival tile, including
the player's initial position inside the front door. On stairs the lower
floor's exit and upper floor's entry share coordinates.

The new planner takes the completed geometry as input **after** the stairs
and entrance have been chosen. Today's [dungeon builder](../src/procgen.py)
chooses styles and populations largely independently. Give both a shared
room plan. Save the realized plan and any later changes. A revised generator
should affect a new run without rearranging a run in progress.

## Inspect the plan before furnishing

The [floor analysis](../src/floor_analysis.py) measures a `BaseMap` with
its entry and exit. Pass the exterior door when analyzing the ground floor.
The [floor planner](../src/floor_planner.py) combines these facts with the
floor number and seeded room planning stream. Its `FloorPlan` records
function, formality, access, landmarks and routes using the original room
IDs. Once the landmarks and their approaches have been reserved, the planner
assigns uses to the remaining rooms.
The game saves this plan and realizes the prototype furnishings from it.

Build a [terminal demo](../.tickets/rog-atpg.md) that uses the same tower
parameters, planner and seed as the game. Start with room IDs on a floor
map and a report of doorways, distances and key connections. Add role labels
and route overlays as those stages land. For a selected room, show which
facts and rules influenced the choice and whether it required a fallback.
Use this view to tune the floor plan before building its furnishings.
[Run the room analysis demo](development.md#reproduce-and-inspect-a-castle).

## Two axes and an access pattern

Use function and formality to suggest candidates. The table is a vocabulary
to sample from. Several recipes may fit one cell, one recipe may span ranks,
and some combinations can carry zero weight.

| Function | Service | Household | Distinguished | Royal |
| --- | --- | --- | --- | --- |
| Food | Scullery | Kitchen, mess | Dining room | Banquet hall |
| Storage | Storeroom | Pantry, larder | Wine cellar | Treasury |
| Sleeping | Dormitory | Bedroom | Guest suite | Royal bedchamber |
| Security | Watch station | Guardroom | Officers' quarters | Honor guard hall |
| Administration | Supply office | Counting room | Study | Council chamber |
| Recreation | Break room | Common room | Parlor | Grand salon |
| Circulation | Service passage | Hallway | Gallery | Processional hall |
| Magic | Reagent closet | Workshop | Laboratory | Ritual chamber |
| Hygiene | Laundry | Washroom | Bath | Royal baths |

Infer **privacy** from how people move. A lord's bedchamber and an audience
hall can be equally splendid. A through route belongs in the audience hall.
Apply a separate access rule for private destinations, public circulation,
servants' work and restricted areas. A modest room can still be public.

The initial [room recipes](../src/room_recipes.py) describe the kitchen,
pantry, mess, banquet hall and a plain hall using these three dimensions.
Their minimum room and furnishing sizes are early feasibility estimates.
The planner uses these estimates with context to sample landmarks, then
weighted affinities to fill the surrounding rooms. Furnishing and
resident choices are semantic descriptions for realization. The room
inspection demo shows the assigned use and candidates that pass the basic
size check.

## Planning a floor

1. **Measure each room.** Keep its ID, tiles, bounds, usable wall runs,
   exterior exposure, openings and their orientation. Record distance in
   actual connections from both landings, degree, dead ends, rooms whose
   removal cuts a route, and likely through traffic. On floor one use the
   interior start tile. On ten use the terminal treasure room. Floor and
   room ID together identify a room.
2. **Choose landmarks.** Use the generated entrance and stairs and preserve
   the summit's three story roles. Sample other landmarks with weights for
   the [story](design.md#shape-of-a-run), room size and traffic. Favor broad,
   accessible rooms for gathering and quieter ends for offices. Weight
   receiving functions near the entrance. A cramped vestibule can lead to
   a grand hall. Let a small floor combine functions.
3. **Trace likely journeys.** Connect the receiving rooms, public landmarks
   and important stairs with plausible circulation. For a private destination,
   include the threshold leading into its suite. Keep extra routes available
   for service traffic and exploration. Identify alternate paths that rejoin
   this route a few rooms later. Plan with both the ascent to the treasure
   and the return to the front door in mind. Give unavoidable connectors
   enough clearance in either direction, and give optional branches a reason
   to explore. A ceremonial approach and a back way can coexist on the same
   floor without sharing the same level of formality.
4. **Grow neighborhoods.** Visit constrained rooms first, then expand
   outward from assigned anchors. Discard recipes that violate a reserved
   role, required footprint or protected access. Weight the survivors using
   the factors below and draw from the result. Sort ties by stable ID before
   sampling. Retain an explanation for the preview.
5. **Repair the result.** Check complete journeys, including the tests below.
   Try a local swap or a new assignment on the offending path. Limit retries.
   A simple compatible hall or vestibule makes a useful fallback. Report any
   unmet preference with the seed, floor and room.
6. **Realize the plan.** Sample furnishing arrangements and materials from
   the room's eligible choices. Add useful fixtures and a few finds to test
   whether the spaces encourage exploration. Check movement after furnishing.
   Keep room planning, decoration and future population draws separate so a
   new tapestry leaves the layout, stairs and occupants where they were.

The first landmark pass chooses a reception room within three connections
of a cramped entrance when suitable space exists. It samples gathering
centers by area, openings, spacing and floor context, with fewer centers on
small floors. Public routes prefer short approaches and open passages.
Their rooms carry a compatible public use. The remaining rooms grow into
neighborhoods, including kitchens and pantries where their fixtures fit.
The summit keeps its restricted story approach. The demo highlights these reserved connections
and reports unavailable reception space and room assignment fallbacks.

### Local choices

[Room.neighbors and Room.connections](../src/maze/basemap.py) answer
different questions. A pantry sharing a wall with the kitchen is nearby.
A pantry with a direct kitchen door is useful. A gallery continuing through
an open arch is likely to share floor material and rank.

For the first implementation, give eligible recipes a base frequency and
multiply by small configurable preferences. Expose the individual factors in
the preview so a surprising choice can be understood and retuned.

| Factor | Example |
| --- | --- |
| Story and local purpose | Favor a study near a library, a mess near barracks |
| Access and traffic | Strongly prefer a gallery over a bedroom at a busy junction |
| Shape | A 3×11 space can display paintings or a counter and leave room to pass |
| Connected neighbors | A kitchen favors a pantry, scullery and dining room |
| Shared wall | Give a smaller bonus for proximity without a direct entrance |
| Formality change | Keep a suite cohesive, allow a sharp change at a serving door |
| Variety | Reduce the chance of a fourth consecutive bedroom outside a dormitory |

Keep hard constraints few and use a search to check reachability. Sample
from all eligible choices with positive weights, including when one choice
is favored. Track fallback frequency and which arrangements recur across
seeds. Frequent fallbacks can reveal gaps in the room vocabulary. Tune the
rules and weights when the results converge too often.

The neighborhood pass visits rooms connected to assigned uses, prioritizing
rooms with fewer eligible recipes, then rooms with more assigned connections
and stable room IDs. It samples a recipe and a concrete formality from that
recipe's range. The base frequency is divided across the allowed ranks.
Connected affinities contribute their full multiplier. Shared walls
contribute its fourth root, as does the best opportunity to fit a related
recipe in an unassigned connected room. When a candidate has no explicit
affinity for its neighbor, the planner uses the neighbor's preference.
Open passages favor closer formality, while a door can make a serving
entrance plausible. The demo records all the
candidate weights and the factors that affected each choice. A kitchen
or pantry is eligible only where its current wall fixtures fit. A plain hall
remains the fallback for rooms that cannot support other uses.

### Route checks

- Search the connection graph with staff-only workrooms removed. Guests
  should reach the designated public destinations and the lord should reach
  the relevant private suite from its receiving rooms. Restrict this test
  to journeys that should exist on this floor.
- Look for a bedroom, privy or closet that has become obligatory through
  traffic. Try changing its assignment or promoting a nearby loop to a
  public route. Keep useful shortcuts that a guest would never take.
- Check required destinations with each optional secret closed. If a lock
  is introduced, prove a way to obtain its key before crossing it.
- Check the final terrain at tile scale too. Include actual diagonal rules,
  the space needed to approach ordinary doorways, and the free tile from
  which a player can use a stair, container or outside door. Recheck those
  journeys under the live door rules when they land.

## A real floor with proposed room names

Seed 42, floor nine, default 50×50 footprint, box size 8, ten stories,
revision `d921538`. The room IDs, sizes and edges are the generated geometry.
The names are one possible interpretation. Solid links are open passages
and dotted links are doors.

```mermaid
graph TD
    R1["1 · Lord's study · 7×11"] --- R3["3 · Portrait gallery · 11×3"]
    R3 --- R2["2 · Parlor · 7×7"]
    R2 -.- R4["4 · Honor guard post · 3×7"]
    R3 -.- R4
    R3 -.- R5["5 · Banquet hall · 11×11 · down"]
    R5 --- R6["6 · Kitchen · 7×7"]
    R6 -.- R4
    R4 --- R7["7 · Stair to Bob · 3×3"]
```

The public approach is 5 → 3 → 4 → 7. The service approach is 5 → 6 → 4 → 7.
The study is a tempting dead end off the gallery. Rooms 1 and 2 share a
wall, yet a resident going between them must use the gallery. Room 4 is
narrow, busy and unavoidable. Give its occupants space to move. On this
floor the kitchen opens directly into the banquet hall. A serving counter
at the transition could make that change of status legible.

## Furnishing a space

Use a common recipe describing permitted roles and ranks, space needs,
neighbor preferences, style families, essential functions and weighted
choices for furnishings, clutter, resident jobs and useful loot. Make the
defining feature easy to see from a doorway.

| Kitchen recipe | First interpretation |
| --- | --- |
| Role and formality | Food preparation, service through household |
| Site | Space for a cooking fixture and access to a work surface |
| Nearby | Strongly favor a pantry and dining access, allow a service route |
| Style | Worn stone, brick, warm hearth, repeat the wing's detailing |
| Essential functions | Heat for cooking and a reachable preparation surface |
| Furnishing choices | Weight hearths, ovens, counters and worktables by fit. Sample shelves, a sink or drain, pots and scraps where space allows |
| Population | Weight cooks, assistants, rats or an empty room by local activity |
| Decision | Eat the food, leave bait or risk being seen taking the good wine |
| Fallback | Try a smaller arrangement, then a food store if preparation cannot fit |

Three kinds of objects cover most rooms. A carpet is decoration. A table
can obstruct movement and offer partial cover. A larder cupboard is a
fixture with a mechanism and persistent contents. Set footprint, sight,
sound, action and interaction squares explicitly. An image's dimensions
carry no rules about collision.

Build furniture groups from placement rules such as shelves along a wall,
chairs around a table, beds in rows, or a pair of furnishings facing an
entrance. A rug can mark the area around a desk or a central group. Sample
the group's position, orientation, spacing and optional pieces from what
the room can fit. Place the identifying group first and remove optional
pieces before giving up. Reserve thresholds, stair approaches and a
circulation path. Check all declared working faces after placing a group
and roll back the whole group if the check fails.

Nearly half the measured rooms were three or four cells across. Treat a
3×3 space as a closet, landing or single-purpose station. Put a shallow
wall run in a 3×7 or 3×11 space. Try a central group in a 7×7 room and
several coordinated groups in larger rooms. These are starting preferences.
Use actual free tiles and doors to decide what fits.

## The first playable neighborhood

Start by generating kitchen neighborhoods with nearby food storage and
dining. Favor a public approach and a back way wherever the graph permits.
Use a seed with a stocked cupboard to see whether it draws you off the main
route. Revisit the emptied cupboard after changing floors. Across seeds, look
for different room relationships and furnishing layouts while the kitchen
remains recognizable.

Build out these twelve recognizable spaces in stages.

| Space | Readable cue | Reason to enter or avoid |
| --- | --- | --- |
| Scullery | Sink, drain and buckets | Follow a rat or slip out of sight |
| Pantry | Shelves and a closed cupboard | Food for healing or bait |
| Kitchen | Hearth and work surface | Supplies under the cook's eye |
| Mess hall | Rows of benches | Learn the guard routine |
| Banquet hall | Long table and high seat | Risk being seen taking fine wine |
| Guardroom | Small table at a junction | Read the patrol or seek equipment |
| Barracks | Ordered beds and lockers | Supplies near resting guards |
| Bedroom | Bed and bureau | Search a quiet side room |
| Study | Desk and shelves | Find a clue to a private route |
| Parlor | Chairs facing each other | Overhear a guest |
| Gallery | Art and a clear central path | Cross quickly in plain sight |
| Storeroom | Crates around a lane | Find cover or a hidden door |

[Walk twenty layouts](../.tickets/rog-y6q8.md) before expanding the catalogue.
Apply the same recipes with [overlapping floor themes](../.tickets/rog-givv.md),
from the gatehouse through the garrison and private wings to Bob's lair.
[Audit 100 furnished towers](../.tickets/rog-elgk.md) for reachability from the
entrance to the treasure and back. Review outliers for repeated arrangements,
unclear room roles, and detours that lead nowhere interesting. Keep memorable
seeds as well as failures.

Once the furnished tower has passed that review and [interior doors](../.tickets/rog-mbih.md)
work, use the room plans and thresholds to [budget encounters](../.tickets/rog-9ja7.md)
and [try the same kitchen three ways](../.tickets/rog-i4ka.md).
