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

The generator installs closed doors at interior thresholds after placing furnishings, stations, items and monsters. Placement is deterministic. Household population excludes openings and approaches.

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
controllers. The player, household humanoids, orcs, guards, archers,
trolls, giants, wizards and helper have it. Domestic cats, ordinary rats and
armored rats lack it.

Each household humanoid, including a guard, has an independent 50% chance
of preferring to close doors behind themselves during ordinary travel.
The preference is sampled once at generation. Alarmed residents, combatants, investigators
and assistance-seekers leave doors open during urgent travel. A fleeing
resident also leaves doors open, even after the alarm expires. A closing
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
door uses that remembered state.

Closed doors cost four units of the eight-unit hearing budget. Warnings can travel by a cheaper route around a closed door. [Hearing and warnings](witness.md#warnings)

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

The save persists the mechanisms, exploration memory, creature
capability, actor-local observations and existing pending routes. Fixture
blocking, transparency and the door lookup are reconstructed from state
on load. The ordinary floor lifecycle freezes door state and actor recovery.
No inhabitants operate doors on suspended floors.

