# Interior doors

Ordinary doors in the Tower of Bob are physical fixtures. The burglar can
close a bedroom door, wait inside, and watch an inhabitant open it during an
ordinary household journey. Doors participate in the integer game clock,
perception, navigation and local Witness warnings.

## Physical state and generation

A `Fixture` owns a `DoorMechanism` with a persistent `is_open` flag. Its identity,
position and orientation are stable. A closed door blocks movement and sight.
An open door admits both and can share its tile with a creature or items.
`GameMap.door_at` indexes the mechanisms by their architectural positions,
independent of occupancy. The fixture's movement blocking and the map's
transparency derive from its mechanism.

The base map keeps the original `Tile.DOOR` thresholds throughout the game.
The architectural `terrain_walkable` and furniture-free `walkable` masks
retain their original meaning for generation, room connectivity, affordances
and cached furniture approaches. The entity collision check supplies current
physical blocking. Door operations leave the static household environment
available for reuse.

Generator revision 7 installs ordinary fixtures at the existing interior door
tiles after ordinary furnishings, stations, loot and monster placement.
Household population excludes architectural openings and their approaches.
The exterior exit, stairs and permanent open passages keep their existing
behavior. All generated ordinary doors start closed. Installation uses
deterministic geometry and consumes no random numbers. The floor-8 Witness
demonstration opens its dining-side door as part of its initial setup.

The complete geometry, furnishings, other entity placement, decoration and
simulation RNG fingerprints for seeds 42, 78 and 14 matched main after
excluding the newly installed door fixtures.

## Controls and costs

All existing direction keys work with the three movement intentions. The
attack-targeting interface (A) can also select a reachable unoccupied door,
with an Open door or Close door preview. The player's deliberate operation
spends time and leaves the player in place.

| Operation | Base ticks | Result |
| --- | ---: | --- |
| Ordinary floor step | 100 | Move |
| Ordinary bump into closed door | 100 | Open, stay in place |
| Ordinary enter open door | 100 | Move onto threshold |
| Ordinary leave doorway | 100 | Move, leave door open |
| Ctrl-direction or A at unoccupied door | 100 | Toggle state |
| Careful floor step | 150 | Move |
| Careful enter open door | 150 | Move onto threshold |
| Careful open and enter | 200 | Open and move |
| Careful exit and close | 200 | Move and close behind |
| Careful move between two doorways, opening one and closing the other | 250 | Both operations and one move |
| Household ordinary exit and deliberate close | 200 | Move and close behind |

The parameters are in `actions.py`, `doors.py` and
`furniture_movement.py`. A careful compound operation adds 50 ticks for each
door state change to its physical step cost. A resident's ordinary preferred
closing adds 100 ticks. Furniture retains its destination-based clamber cost
and the 150-tick dismount cost, plus the applicable door operation. For
example, a table-to-closed-door careful entry costs 200 ticks and a careful
door-to-table exit with closure costs 300. Actor-specific duration adjustment
applies to the complete action.

The ordinary initially closed traversal costs 300 ticks over three actions
and leaves the door open. The careful traversal costs 400 ticks over two
actions and leaves it closed. Both effects of a compound action occur
before recovery begins. The scheduler then advances all ready actors in
the normal way.

A deliberate attack on an occupied open threshold attacks its occupant and
can provoke or create a Witness incident. An ordinary bump attacks a hostile
occupant or exchanges with a peaceful resident, using the existing contact
and movement rules. The exchanged resident keeps the threshold open.
The door itself is never a combat victim. A failed step leaves both door
states intact. A wait, attack, potion or inventory action while standing in
an open door leaves its state intact. Contact uses the existing neighboring
floor diagonals and the cardinal, accessible edges of furniture. A threshold occupied by a creature or blocking object cannot close; loose
items can share the doorway. The two-way careful doorway transition opens the
destination, moves the actor, then closes the vacated source.

## Inhabitants and navigation

`Actor.can_operate_doors` applies to opening and closing across all
controllers. The player, household humanoids, orcs, soldiers, archers,
trolls, giants, wizards and helper have it. Domestic cats, ordinary rats and
armored rats lack it.

Two of the six existing seeded humanoid personality profiles (Ada and Felix)
prefer to close doors behind themselves during ordinary household travel.
The preference is sampled with their existing individual profile and
requires no new random draw. Alarmed residents, combatants, investigators
and assistance-seekers leave doors open during urgent travel. A closing
resident pays the extra action cost. A failed movement or an exchange cannot
close the doorway on a resident.

The shared route costs use current observed door state. Humanoids plan with
ordinary floor cost 1, observed open door cost 1 and observed closed door
cost 2. The household planner scales those by ordinary action ticks. The
existing cardinal/diagonal weights in the combat pathfinder and furniture
approach search remain in place. Animals evaluate observed closed doors as
unavailable. Furniture, permanent passages and architectural connectivity
retain their previous navigation semantics.

A fresh route plans optimistically through an unobserved doorway. Actors
already travelling keep their route when someone operates a distant door.
A capable actor who encounters a closed door opens it and continues toward
the same pending destination on its next opportunity. An incapable actor
records the obstruction and reconsiders. At planning time, the actor's own
on-demand symmetric-shadowcast field updates local observations. An animal
remembers observed closed doors for up to 3,000 elapsed floor ticks, refreshes
the observation while it can see the door, and forgets it when it observes
the door open. Expiry allows a later optimistic attempt if the animal has
moved out of sight. A physically confined animal may idle or choose local
activities until an opening becomes available. There is no global route
invalidation when a door changes state.

`NavigationAction` is a `MovementAction` that owns a reference to the
controller's pending route. Combat selection, household travel and the
friendly follower choose the next waypoint without removing it. The action
consumes that waypoint only after reaching it. Opening spends time without
consuming a walking step or giving household exercise relief. A blocked
step releases the failed path for replanning. A stale non-adjacent waypoint
clears the route, and already-reached leading waypoints can be removed.
The household's existing travel deadline includes additional allowance
for operations on optimistic routes. An expired goal or investigation
can still end normally.

## Vision, sound and rendering

Door state immediately changes the live transparency cell. NPC door
operations refresh the player's full symmetric-shadowcast FOV on the active
floor before the next scheduled actor acts. Player operations use the
engine's post-action FOV refresh before any NPC turn. Multi-door compound
actions refresh once after completion. The player field continues to supply
reciprocal NPC/player perception. A newly revealed threat interrupts safe
rest, including when it appears partway through the enemy batch. Non-player
witnesses and combatants use the same live transparency. Hostility and
already-recorded alarm or last-seen information persist through sight loss.

The wall-face lighting adjustment still uses permanent architectural
walkability, so a visible closed door is not darkened as a lower-edge wall.
Exploration accumulates as before. The remembered appearance of a doorway
records whether it was open when last visible. Rendering an unseen explored
door uses that remembered state. Legacy explored doors initially remember
the historical closed-door artwork.

The existing on-demand bounded cardinal hearing search uses integer weights
and a priority queue. A sound enters ordinary floor, furniture or open
doorway cells for one unit, closed doorway cells for four units, and cannot
enter a solid wall. The hearing budget remains eight. Cheaper alternative
routes can carry a warning around a closed door. Both warning selection and
delivery call the same search. Alarm expiration, deduplication, report
identity and scheduler behavior are preserved. Footsteps, attacks and door
operations currently generate no separate sound events.

DawnLike's `Objects/Door0.png` supplies the closed horizontal and vertical
sprites (cells 0 and 1) and the grey-trimmed open frame (cell 40). SDL rotates
the open frame 90 degrees for a vertical wall. The map painter
retains the original split threshold materials and wall geometry. SDL draws
the selected door artwork over the threshold each frame, beneath furnishing
and entity layers. Door state changes leave the cached painted floor
intact. Look and mouse picking identify a visible Open door or Closed door;
an actor on the tile remains identifiable.

![Closed and open horizontal and vertical doors on seed 42](screenshots/doors.png)

The screenshot uses a software SDL renderer at 48 pixels per cell and exposes
the surrounding rooms for visual comparison. The upper row shows a horizontal
door and the lower row a vertical door.

## Saves and suspended floors

Save version 4 persists the mechanisms, exploration memory, creature
capability, actor-local observations and existing pending routes. Fixture
blocking, transparency and the door lookup are reconstructed from state
on load. The ordinary floor lifecycle freezes door state and actor recovery.
No inhabitants operate doors on suspended floors.

Versions 1–3 and compatible unversioned games migrate in place. Install
doors on legacy architectural `Tile.DOOR` cells, excluding special fixtures
and landings. A legacy occupied threshold starts open so its occupant can
continue the journey. Other thresholds start closed. The older architecture,
furniture, cast, generation metadata, RNG, clock and existing alarms are
retained. Older actors receive appropriate capabilities from their saved
creature classification. Pre-classification actors use the humanoid default. Old household profiles without a closing preference
default to leaving doors open.

## Playtest

For a fresh ordinary game run `./run.sh --seed 42`, press N, then Enter.

1. At the ground-floor arrival (43, 1), press Page Down twice to reach
   (45, 3), next to the bedroom door at (46, 4).
2. Press Shift-Page Down to open and enter the threshold. Press Shift-End
   to step into the bedroom at (45, 5) and close the door behind you. The
   clock is now 600 ticks. Wait eleven times with the period key. On the
   observed run a resident reopened the door by tick 1700, in the ordinary
   course of walking through the house. The player retained 30 HP.
3. On a fresh run repeat the Page Down approach. Try ordinary Page Down
   three times (open, enter, continue) or Ctrl-Page Down twice (open, close).
   Use A and move the cursor to the door to preview its operation.

For pursuit use `./run.sh --seed 42 --hostility-demo 8`. Follow the lunch and
provocation instructions in [Hostility](hostility.md), then use careful
movement to cross and close the door at (28, 14). The archer loses its
engagement while maintaining hostility and can subsequently reacquire the
player. F9 shows the combat target, last-seen position and ordinary state.

For alarms use `./run.sh --seed 42 --witness-demo 8`. Wait twice, Ctrl-Up to
attack the Valet, and observe the House guest running to warn the guard.
The dining-side door starts open. Following the retreat procedure in
[The Witness](witness.md) closes the side-room door at (26, 20) and allows
the guard to investigate the original incident without seeing the burglar
during the investigation. F9 shows report delivery and expiry.

For a controlled comparison on the same ordinary seed-42 bedroom used
above, run `venv/bin/python tools/analyze_doors.py --hearing-comparison`.
This places the speaker at (44, 3), the listener at (43, 2) and the burglar
at (45, 6), and issues an actual useful warning through the ordinary
warning action in each of two initial door states. The listener learns
the report in both runs. Only the open-door run prints a warning to the
player's message log.

For animal behavior use `./run.sh --seed 78 --household-debug`. This natural
ground floor has three cats, initially at (6, 10), (12, 35) and (37, 35).
Use F9 to inspect their available activities. Cats can choose local journeys
while a closed threshold limits travel, and may follow a route through a
door someone else opens. The seed-42 eighth-floor household demonstration
also includes a cat starting at (25, 30), with only two ordinary doors on
the floor. Its closed-door neighborhood can be compared with the reopened
threshold after household circulation.

The deterministic focused test
`test_burglar_in_bedroom_resident_opens_door_in_ordinary_play` reproduces the
first scenario with the production scheduler and generated actors.

## Behavioral observations

The diagnostic `venv/bin/python tools/analyze_doors.py` observes seeds 42,
78 and 14 on floors 1 and 8 for 300 ordinary waits (30,000 ticks each).
Unrelated monsters are held as stationary obstructions for this measurement;
resident and guard activities use the production scheduler and chooser.
Visits are distinct resident/room pairs, including the starting room.
Abandonments count interrupted goals, excluding completed activities.
Average closed is sampled at player decision boundaries.

| Seed / floor | Doors | Open / close operations | Average closed | Closed at end | Visits main / doors | Failed steps main / doors | Abandoned goals main / doors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42 / 1 | 42 | 52 / 29 | 61% | 19 | 159 / 146 | 10 / 18 | 10 / 18 |
| 42 / 8 | 2 | 5 / 4 | 40% | 1 | 29 / 26 | 3 / 2 | 4 / 2 |
| 78 / 1 | 29 | 30 / 9 | 47% | 8 | 195 / 186 | 15 / 16 | 19 / 27 |
| 78 / 8 | 2 | 3 / 1 | 6% | 0 | 10 / 10 | 0 / 0 | 0 / 0 |
| 14 / 1 | 22 | 25 / 8 | 44% | 5 | 96 / 97 | 6 / 12 | 7 / 13 |
| 14 / 8 | 4 | 5 / 2 | 42% | 1 | 16 / 16 | 1 / 2 | 1 / 2 |

All three ground-floor cats on seed 78 had some architectural regions
unavailable at the end of observation. They collectively attempted one
unavailable door over the full interval. All six runs completed 30,000
ticks at full player HP. The additional failed journeys on busy ground
floors warrant further tuning. Ordinary activity selection and room
visitation continued, including through numerous newly opened doors.

Door counts in floor order for the three generated towers were

| Seed | Floors 1–10 | Total |
| --- | --- | ---: |
| 42 | 42, 29, 30, 26, 13, 13, 11, 2, 2, 2 | 170 |
| 78 | 29, 25, 30, 18, 9, 10, 3, 2, 2, 2 | 130 |
| 14 | 22, 27, 23, 15, 12, 13, 2, 4, 4, 2 | 124 |

The Witness diagnostic over 10,000 ticks gave the following provoked cases
(one trial each). Main's earlier Witness observations are included for
comparison in the original design document.

| Seed / floor | Warnings | Subsequently informed | Investigating guards | Final warning after attack | Alarm expiry |
| --- | ---: | ---: | ---: | ---: | ---: |
| 42 / 8 demo | 1 | 1 | 1 | 2,550 | 6,000 |
| 42 / 1 | 7 | 7 | 5 | 2,100 | 6,000 |
| 78 / 1 | 5 | 5 | 3 | 4,000 | 6,000 |

Each quiet comparison issued zero warnings. The isolated guard could
investigate the original report with doors present. The longer diagnostic
run eventually suffered a four-HP hit after the guard resumed ordinary
activity. The focused retreat regression verifies the guard never sees
the burglar during its investigation and for the tested 90-turn interval.
The natural alarm runs use a large diagnostic HP pool as before.

## Performance

Run the existing benchmark with

```sh
venv/bin/python tools/benchmark_household.py --seeds 42 78 14 --trials 3 --active-turns 50
```

Three interleaved trials per seed compared the branch with main on this
development environment. Values are medians. The player retained 30 HP in
all 18 runs.

| Seed | Startup main (s) | Startup doors (s) | 50 waits main (ms) | 50 waits doors (ms) |
| --- | ---: | ---: | ---: | ---: |
| 42 | 2.332 | 2.276 | 458.5 | 475.2 |
| 78 | 1.718 | 1.736 | 480.3 | 488.0 |
| 14 | 1.763 | 1.853 | 328.4 | 339.7 |

Ordinary waiting increased by about 1.6–3.6%. Startup varied between
trials, with median changes from −2.4% to +5.1%. A separate earlier
non-interleaved run showed greater variance in startup and wait times;
the paired sequence above reduces that timing drift.

At the seed-42 ground-floor cell (44, 3), 3,000 calls to the old cardinal
hearing search averaged 127 microseconds (53 reached cells). The weighted
search averaged 138 microseconds with doors initially closed (28 reached
cells), and 252 microseconds with all doors open (53 cells). This is an
on-demand cost; no sound search runs for ordinary door operation.

The extended observation indicates how often FOV updates occur. On the
seed-42 ground floor, 300 waits plus 81 door operations produced 381
player FOV updates, taking 52 ms in total. The 519 actor-specific planning
fields took 17.4 ms in total (about 34 microseconds per field). The full
instrumented 30,000-tick observation took 3.48 s with doors and 3.51 s on
main. The same comparison for seed 78 was 3.86 / 3.79 s, and for seed 14
3.33 / 3.50 s. These longer observations include different household
activity and travel outcomes, along with instrumentation.

## Verification

All 233 tests passed with the software SDL driver; mypy passed all 119
source and test files. The original regression suite and the focused door
tests cover
player commands and timing, compound movement failures, furniture transitions,
peaceful exchanges, creature capability, visibility and rest, alarm
propagation, path retention, migration, resumed household travel and SDL
rendering. The existing frozen SDL reference digests matched without changes.
The revision assertions now identify revision 7. The full tower round-trip
test explicitly opens each closed door before taking its pending step. The
hostility and Witness retreat tests use careful closure of the physical
doorways to exercise their intended sight breaks.

A real main-version-3 generated tower with the player standing on a legacy
doorway migrated to version 4 successfully and advanced an ordinary wait.

The actual SDL launcher flow was exercised using ordinary input events and
temporary save slots. The seed-42 bedroom sequence reached tick 1700 with
full HP and an open door. The household demo showed initial activity at
tick 300. Its hostile monsters still make prolonged stationary observation
dangerous: ordinary waiting from arrival leads to defeat at tick 1000 in
both main and the door branch. The hostility demo produced the bow hit and
returned to the meal with F8. The Witness demo successfully warned the guard
and initiated pursuit. Each short launcher run saved and loaded successfully.

## Known limitations

Door state influences the existing Witness warnings and terrain perception.
Locks, keys, destruction, barricades, swing geometry, generalized noise
generation, hearing-based detection and stealth statistics remain future
work. Path planners use optimistic unobserved doors and temporary local
memory for animals. They do not maintain a persistent per-actor map of door
state or predict when someone else will reopen a threshold. An investigation
may stop if temporary actor congestion makes its reported destination
unavailable.
