# Game clock

The production clock replaces the round loop on `game-clock`, based on
`main` at `ae754e8`. The first milestone keeps the current playable
game's timing and balance. Household Lab's `Simulation.step` and
`_schedule` (see `household-lab:src/household/simulation.py`) supplied
the integer readiness and act-now, recover-afterward model. Production
uses the existing Actor, Action, GameMap and Engine.

## Legacy behavior

Before this change, the input handler submitted an Action to the engine.
A successful action applied its effects, refreshed the player's FOV on
the current floor, and took a snapshot of living non-player actors sorted
by (x, y). Each actor's current AI ran once in that order. Impossible
AI actions were ignored. Actors killed before their slot were skipped.
The player acted first, including on the first turn after starting or
continuing a run. Victory or defeat terminated the round.

| Existing operation | Cost in the new clock |
| --- | --- |
| Wait (period, keypad 5, Clear), cardinal or diagonal movement | 100 ticks |
| Bump attack, including zero-damage melee, successful fixture operation | 100 |
| Bump into a wall, furniture or map boundary | Free; an attempted facing change may still occur |
| Pickup, equip/unequip, drop (including automatic unequip) | 100 on success |
| Missing pickup, full pack, empty cupboard, blocked fixture | Free |
| Successful healing or ration use, Death Scroll, confirmed valid fireball or confusion spell | 100 |
| Full-health potion, invalid scroll target, no target in range or radius | Free |
| Selecting/cancelling a spell target, examining the map, browsing inventory, history, character info | Free |
| Level-up attribute selection | Free; the popup appears after the preceding action's simulation finishes |
| Stair bump | 100; destination-floor actors respond |
| Locked outside-door bump without the amulet | 100; the mechanism reports failure but returns successfully |
| Escape with the amulet | Successful action ends the run immediately |
| Non-player melee, bow attack, pursuing a path, following, waiting, failed attempt or AI restoration | 100 |

Inventory selection of an item with neither an equippable nor a consumable
component returns no action. Combat damage, XP, equipment, messages,
consumption, and attack indicators still occur synchronously within the
action. The existing passive and friendly AIs retain their waits and
following behavior, including the existing bump-attack rules.

## Time and readiness

`actions.ORDINARY_ACTION_TICKS` is 100. All durations and simulation
timestamps are positive integer tick counts or zero for the initial time.
`Engine.time` is the current global time. Each Actor has `next_ready`
and a persistent `schedule_id`. A successful action at time T applies
its effects immediately, then sets readiness to T + its recovery cost.

`Engine.perform_player_action` is the gameplay entry point. The player
starts ready at time zero. The engine catches Impossible before spending
time and leaves the player ready at the same tick. After success it
updates visibility and advances non-player actions with readiness
strictly earlier than the player's next readiness. On returning to input,
the clock equals the player's readiness. At ordinary costs this yields

| Tick | Action |
| --- | --- |
| 0 | Player, A, B |
| 100 | Player ready; after input, player, A, B |
| 200 | Player ready |

With a 50-tick actor, a 200-tick actor and a 100-tick player action,
both actors act at tick zero and the fast actor acts again at tick 50.
The player can then act at tick 100 while the slow actor is recovering.
A long action lets the clock jump through many such events without
requiring rendering or polling input. Positive durations ensure progress
even when an AI fails. Time is an arbitrary-precision Python integer.

The active floor's small actor population permits selecting the minimum
readiness by scanning its living actors, then processing an equal-time
snapshot. This keeps readiness authoritative on the Actor and avoids
heap invalidation on death, spawning, AI changes or map transitions.
The scan can later be replaced by a derived priority index if profiling
justifies it. The ordering contract is independent of the index.

## Simultaneous readiness

- Player priority wins every tie. Snapshot selection for non-player
  actors at that tick happens after a successful player action, including
  its movement, kills and floor transition.
- Non-player actors ready at the earliest tick are selected in spatial
  (x, y) order, with persistent schedule ID as the final tie-breaker.
  Their order stays fixed for that batch even if an earlier action
  changes a selected actor's position. The next batch uses current positions.
- IDs are allocated by the engine at explicit actor placement/spawn,
  independent of the entity set's iteration or Python object addresses.
  New actors created during a player action are ready for the ensuing
  batch. Those created on the active floor during a non-player batch
  become ready one ordinary duration later.
- Dead or removed actors skip their slot. Replacing the AI does not
  replace the actor or change its pending readiness.
- Living-actor iteration is spatial/ID ordered throughout the game.
  This also resolves previously unordered equal-distance Death Scroll
  target ties and fireball message ordering. These ties had no stable
  legacy order across processes. Damage and target eligibility are preserved.

## Writing an action or AI

The default action cost is `Action.base_duration`. A leaf implements
`perform()` as before, returning None on success or raising Impossible
on rejection. Set a different base duration on the action class, for
example

```python
class LongWait(WaitAction):
    base_duration = 3 * ORDINARY_ACTION_TICKS
```

This is an example for extensions and tests. Existing WaitAction retains
the ordinary cost. `Action.duration()` evaluates the cost before effects
and calls `Actor.action_duration(base_ticks)`, the single capability hook.
A context-dependent action can override duration and use the actor hook
with an adjusted base cost. Cost queries should be side-effect-free.
All existing actors use the identity implementation of the hook.

`Action.execute()` applies effects and returns the positive integer
recovery cost. Compound actions such as BumpAction or the existing
AI controllers return the result of the chosen child's execute().
The engine applies the returned duration once. Calling perform directly
is an effect-only operation, used in some setup and focused tests.
Instantaneous interface operations continue to return an event handler
or no action. Scheduled actions cannot return a zero, negative or
noninteger duration.

A controller returning None spends its default recovery. An Impossible
AI attempt spends the actor-adjusted ordinary wait cost. Confusion
retains its original controller and turn counter on the replacement
controller. The counter measures attempted actor actions, including
blocked stumbles, and restoring the previous controller consumes an
ordinary AI slot as before. Bow readiness likewise advances on archer
actions. A future elapsed-time effect can use the clock when its
gameplay semantics are determined.

## Floors, visibility and persistence

Newly generated household residents start ready at the initial floor clock.
See [Living household](living-household.md) for their elapsed motivation
accounting and ordinary activity selection.

Only the active map participates in event selection. Each inactive floor
stores `suspended_at`, the global time at which it was last active
(zero for an eagerly generated floor). On leaving, freeze it at the
current tick. On entering, shift its living actors' readiness by
current time minus suspended_at. An actor ready when the floor was
left is ready on return. A partially recovered actor retains its
remaining delay. The player keeps one continuous global clock. The Witness uses
`GameMap.local_time`, the floor clock minus accumulated paused time, for
observation and alarm expiration timestamps. `Engine.activate_floor` advances
that offset along with actor readiness when a suspended floor resumes.
GameWorld routes floor selection through Engine.activate_floor,
and the existing Entity.place path preserves remaining delays when
placing an actor on another floor.

Player movement and stairs refresh FOV before the next non-player batch.
[Interior door](doors.md) operations by NPCs can change terrain opacity
and refresh the player's FOV immediately, before the next actor acts.
Compound player door movements refresh sight once before enemy recovery. The simulation stops
after the action that produces a terminal outcome, at that action's tick.
An individual action's effects, including an area attack, remain atomic.
Animations, combat markers, camera, rendering and event waits use their
existing presentation clocks and never advance Engine.time.

Save version 3 introduced engine time, readiness and actor IDs, the next
identity to allocate, floor suspension timestamps, and existing RNG and
world state. Equal-time snapshots are derived from saved positions and
readiness when simulation resumes. Ordinary saves occur at player
decision boundaries, where no non-player batch is partially processed.
Terminal snapshots retain the exact terminal tick. The validated writer
rejects unfinished in-progress turns, preserving the previous save if
an unexpected exception interrupts recovery. Older version 1, version 2
and compatible unversioned saves migrate to tick zero, with every living
actor ready, the player first, and IDs assigned in floor/spatial order.
Old saves had no elapsed-time history. Geometry, items, AI and RNG are
retained, and FOV is rebuilt as before. Save version 4 adds physical door
state and observed door memory. See [Interior doors](doors.md) for migration.

## Verification and extension

`tests/test_turn_resolution.py` characterizes the old spatial ordering,
locked-door cost, invalid actions, spell and bow feedback, visibility,
stairs, and terminal outcomes. `tests/test_game_clock.py` exercises
mixed 50/70/100/130/200-tick schedules, a 182,000-tick exact action trace,
long and short player actions, creation/removal, AI replacement,
suspended floors, v2 migration and deterministic resumed scheduling.
SDL regressions exercise time-free navigation, rendering and zoom.

A before/after comparison on actual production castles with seeds 42
and 78 ran 90 commands each, including waits every seventh command,
pickups every eleventh otherwise, and eight-direction bumps chosen by
Python's random.Random(seed) from offsets ordered by dx then dy.
Command counting starts at zero.
Both traces matched byte for byte (63 and 67 successful actions,
respectively), comparing success, player health/position/XP, floor,
actor health/position/AI/path/bow state, inventory, messages, outcome
and simulation RNG. An actual v2 snapshot from the baseline also loaded
and advanced on the new implementation.

The scripted SDL launcher smoke used a real seed-42 New Game, opening
preview, wait, inventory, look, zoom and Q. Loading the resulting save
reported tick 100. Continue, wait and Q produced tick 200. The software
video driver was used because the interactive display was unavailable.

For manual checking, run `./run.sh --seed 42`, start a new game, move,
wait, try a wall or blocked furniture, open and close the inventory and
look around. Observe that only successful actions allow enemies to
respond. Use a potion at full health and try leaving without the amulet.
Travel up and back down and verify the destination gets its usual
response each time. Save with Q, Continue and repeat. The test-only
variable durations are exercised via
`PYTHONPATH=src:tests venv/bin/python -m unittest test_game_clock`.
To inspect the clock in a saved run, use
`PYTHONPATH=src venv/bin/python -c 'from savegame import load_game; print(load_game("savegame.sav").time)'`.

[Furniture movement and recovery](furniture-movement.md) uses these interfaces
for careful movement, physical occupancy and extended resting (rog-sn0e and
rog-4zf9). The existing WaitAction duration remains 100 ticks. Safe waiting
can now accrue recovery based on elapsed simulation time and occupied furniture.
Peaceful encounters and HouseholdAI remain tracked in rog-0plk and rog-3j1e.
The discoverable Controls reference is rog-wnng.
