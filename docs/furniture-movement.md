# Furniture movement and recovery

Milestone B integrates deliberate physical furniture occupancy and time-based
recovery into the production game clock. Household Lab at 00624b0 and 5781543
supplied the chair approach rules and compact seated and reclining sprites.
Production uses the existing map, furnishing records, actors, actions and
scheduler.

## Controls

| Gameplay command | Keys |
| --- | --- |
| Ordinary move/bump | Arrows, Home/End/PageUp/PageDown, keypad directions, H/J/K/L/Y/U/B/N |
| Careful move/clamber, open or close a door in passing | Shift + any of those directions |
| Dismount to clear floor | Ordinary or careful direction through an accessible edge |
| Single ordinary wait | Period, keypad 5, Clear |
| Extended rest/wait | Shift-period (greater-than), Shift-keypad 5, Shift-Clear |
| Cancel extended rest | Any fresh non-modifier gameplay key (including Esc/Q) or map click |
| Save and quit | Q/Esc from normal play, or close the window |

The cancelling key is consumed. Press Q/Esc again to save and quit after
cancellation. Held key repeats and additional buffered commands in the current
event batch are suppressed on cancellation. F10 zoom and F11 fullscreen still
work. In targeting and look mode Shift still moves the cursor five cells,
Ctrl ten and Alt twenty. SDL3 translates shifted period, directions, letters
and keypad keys to their ordinary key symbols with the modifier set, including
with Num Lock. The gameplay handler also accepts the greater-than symbol.
See the [README](../README.md) for other controls.

## Physical rules

Occupancy is the actor's actual tile, with a terrain and furnishing capacity
check and ordinary blocking-entity collision. The map's furniture_at index
identifies the stable furnishing placement at every footprint tile.
GameMap.walkable excludes every furnishing footprint, including low seats.
Generation, ordinary paths, population eligibility and circulation retain
their existing masks. Terrain walkability remains governed by architecture.

`src/furniture_movement.py` holds a small classification and shared functions
for static occupancy, contact and traversal. MovementAction applies the
edge rule, checks blocking entities and moves the actor. Bump actions retain
melee and fixture delegation. Attempting an impossible edge, wall or occupied
move spends no time. A careful bump against a reachable creature uses the
ordinary melee action, while a reachable stair or fixture uses its existing
mechanism and ordinary duration.

| Destination or transition | Accessible edges | Step ticks |
| --- | --- | ---: |
| Clear floor, ordinary | Existing floor movement | 100 |
| Clear floor, careful | Existing floor movement | 150 |
| Chair | Cardinal perimeter | 175 |
| Armchair | Working face | 200 |
| Settee (couch) | Oriented front/cushion edge | 200 |
| Bed, single or double | Sides and foot, as defined by BedPose | 200 |
| Worktable of any catalogue size or desk | Cardinal perimeter | 250 |
| Step from furniture to clear floor | Reverse of the legal entry edge | 150 |

Other furnishings, including bookcases, cupboards, chests, ranges, bedside
stands, bathtubs and washstands, remain solid. A furniture-related step must
be cardinal, including a step within one footprint. Between separate pieces,
both corresponding edges must be accessible. Every entry edge is reversible,
so the original approach remains an exit if clear. Within an eligible
footprint, every tile supports one blocking actor. Multiple actors can occupy
different tiles of a bed, couch or table. Movement across ordinary floor
retains the existing eight-direction rules, including its diagonal behavior.
Clambering cannot cut diagonally around an obstacle or through the back of
a furnishing.

The destination sets the clamber duration, including steps along the surface
and between different pieces. A floor destination costs 150 when leaving
furniture regardless of the modifier. A two-step crossing of a table costs
400 ticks. Static furnishing placements, dimensions, orientation, assemblies
and contents remain ordinary world records. Activity and pose are independent
of traversal. Entering a bed leaves the player free to move, fight, use items
or rest.

## Clock and enemies

The [game clock](game-clock.md) spends the duration returned by the leaf
action once. Acting at tick 0 and taking a 250-tick table step gives an
ordinary-speed enemy ready at tick 0 actions at ticks 0, 100 and 200.
Player and NPC capability hooks and existing combat durations continue to
apply. Careful movement currently changes physical access and action time.
The Witness adds local audible warnings through terrain connectivity.
[Interior doors](doors.md) add a 50-tick surcharge for each door operation
during careful movement, retaining the physical furniture step cost. Sneaking
and sound from ordinary movement remain future gameplay features.

When pursuit or following involves furniture, the AI searches for a legal
reachable attack/approach position with the same contact and step_ticks
rules. It first searches using floor movement and a legal dismount if needed.
If that fails, it can deliberately clamber through eligible furniture with
the same costs as the player. The search accounts for actual blocking entities
and stops at a legal adjacent position. Melee contact involving furniture
uses cardinal accessible edges, including contact within a single footprint.
The ordinary floor-to-floor tcod pathfinder uses actor-local door costs,
and melee range remains in use
for ordinary encounters. Steps must be adjacent, so a stale path cannot
jump over a failed step.

Archers retain visibility, range and readiness rules and can shoot an actor
on furniture. The existing targeting and item effects resolve the actor at
its real tile. Furniture continues to leave architectural transparency
unchanged. Confused actors stumble with ordinary bumps, including melee
against reachable occupied furniture. Friendly followers use the same
approach search.

## Activity and recovery

Ordinary waits and extended resting use the same underlying WaitAction.
The first 300 ticks of uninterrupted safe waiting settle the player. Every
subsequent complete recovery interval restores one HP, capped at maximum.
The integer Actor.rest_ticks stores the accumulated time, including partial
intervals. Recovery is credited by the engine after actual simulated time has
elapsed, from action start to the next decision boundary.

| Occupied surface | Ticks per HP after settling | Ticks for 5 HP from a fresh rest |
| --- | ---: | ---: |
| Floor, table or desk | 4,000 | 20,300 |
| Ordinary chair | 2,500 | 12,800 |
| Armchair or settee | 1,500 | 7,800 |
| Bed | 1,000 | 5,300 |

For a starting 30 HP player, five HP therefore costs 203 ordinary waits on
floor or 53 on a bed. A 4 HP potion remains an immediate 100-tick action.
The rates, settling duration, traversal costs and maximum rest interval are
provisional playtest parameters in `src/furniture_movement.py`.

Successful non-wait actions (including movement, fighting and item use),
damage, visible danger and attaining full HP reset recovery progress. Free inspection,
an unsuccessful command and manual cancellation preserve already-earned safe
waiting time. Starting and immediately cancelling spends zero ticks and grants
zero recovery. Dead actors cannot recover. Waiting in combat still spends
100 ticks, with recovery suspended and partial progress cleared when danger
is visible or damage occurs.

Extended rest is an interface activity. A RestingEventHandler submits one
ordinary wait per SDL loop iteration, after polling events. Each wait permits
normal enemy scheduling, preserves the player-first readiness tie, and
finishes at a decision boundary or an earlier terminal tick. The display is
rendered between increments. The UI pacing controls how quickly the player
sees the simulation run.

A visible hostile melee or archer AI, or any confused actor, prevents starting
rest. Passive and friendly actors are tolerated. The same visible-danger check
is latched after each NPC action during a wait. At the next player decision
rest stops if danger was visible, HP decreased, the run ended or a level-up
requires input. Manual cancellation also returns at a decision boundary.
An injured player stops on reaching full HP. A healthy player can still wait
for an event. Both modes stop after at most 40,000 ticks (400 ordinary waits)
without further input. A fresh command can continue resting if desired.

## Rendering, saves and future inhabitants

Furniture draws in the existing furniture layer before actors. Compact
seating sprites and oriented reclining bed sprites draw within the occupied
cell, using the pack's existing actor frames. The reclining visual is shown
during extended rest. Moving onto a bed uses ordinary standing art.
Furniture remains identifiable around the actor. Camera, mouse picking,
inspection names, spell selection and combat markers use the authoritative
tile. The visuals scale with the existing map zoom and art atlas.

Save version 3 retains physical occupancy in actor coordinates and saves
rest_ticks with the actor. The reader validates static occupancy, including
eligible furniture, and nonnegative integer recovery time. Older saves
default to zero recovery progress. Derived furniture indices and visibility
are rebuilt on load. The rest handler and interruption latches are transient.
Continue opens normal gameplay, retaining partial safe waiting time until an
action or event interrupts it. Stair travel uses existing floor activation
and suspension rules and clears recovery progress when relocating.

Future HouseholdAI inhabitants can query the existing placements and shared
physical profiles, use the same movement actions, and call
`recover_from_wait(actor, elapsed)` to recover during their own activity at
their real position. Their AI can choose when to sit, rest, sleep or leave.
Future ownership and unauthorized use, furniture displacement, crawling
under furniture, concealment and sound belong to their respective backlog
tasks.

## Playtesting

The following routes use the default decoration variant and ordinary
cardinal steps except where Shift is specified. They were checked on actual
generated ground floors through the SDL software launcher with the original
population present. F10 zooms in for the views.

**Seed 14, floor 1** — `./run.sh --seed 14`, N, Enter.

- Starting at (35, 1), Shift-Left occupies the single bed at (34, 1).
  Shift-period rests there even at full health. Press Space to cancel,
  then Right to dismount.
- From the entrance, Down twice, Left twice, Shift-Up occupies the chair
  at (33, 2). Down dismounts.
- From (33, 3), Right, Down twice, Right, Down three times, Left reaches
  the east side of the long table at (34, 8). Shift-Left climbs onto it
  at (33, 8). Left dismounts at (32, 8), crossing the table in 400 ticks.
  Try ordinary movement onto the table first to see it block. Shift-Up
  or Shift-Down from the table moves along its length.

[Bed rest](screenshots/furniture-movement/bed.png) ·
[Chair occupancy](screenshots/furniture-movement/chair.png) ·
[Table crossing](screenshots/furniture-movement/table.png)

**Seed 46, floor 1** — `./run.sh --seed 46`, N, Enter.

- From (10, 1), Left three, Down twice, Left, Down twice, Right, Down
  three, Right twice, Up, Right five, then Shift-Right reaches the settee
  at (15, 7). Shift-keypad 5 or Shift-period rests. Cancel with Space,
  then Q saves while still on the settee. Continue and Left dismounts.

[Settee rest](screenshots/furniture-movement/couch.png)

In scripted launcher smoke testing, seed 14 crossed the worktable and saved
at tick 2,475. Continue followed by a single wait saved at tick 2,575.
Seed 46 saved on the settee at tick 2,400 and Continue plus dismount saved
at tick 2,550. Both routes retained full starting health. Recovery, danger
interruption and multi-tile combat are exercised independently in controlled
fixtures. In a separate seed-14 production-floor check with a controlled
5 HP injury on the bed and all generated residents still active, 1,200 ticks
of safe waiting were saved at tick 1,400 and restored. Continued rest healed
the fifth HP and stopped at tick 5,500, exactly 5,300 ticks after beginning
recovery. The full test suite passed 155 tests, and the standard type check
passed all 98 source files. See `tests/test_furniture_movement.py`,
`tests/test_game_session.py`, `tests/test_sdl_game.py` and the clock and save
regressions.
