# Game clock

Actions take effect at the actor's current tick. Their cost is the time until that actor can act again. The player acts first at a tie.

## Action costs

| Operation | Base cost |
| --- | --- |
| Wait (period, keypad 5, Clear), cardinal or diagonal movement | 100 ticks |
| Bump attack, including zero-damage melee, successful fixture operation | 100 |
| Blocked bump into a wall, furniture or map boundary | Free; an attempted facing change may still occur |
| Pickup, equip/unequip, drop (including automatic unequip) | 100 on success |
| Missing pickup, full pack, blocked fixture | Free |
| Successful healing, Death Scroll, confirmed valid fireball or confusion spell | 100 |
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
  This resolves equal-distance Death Scroll targets and fireball message order.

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

Saves retain engine time, readiness and actor IDs, the next
identity to allocate, floor suspension timestamps, and existing RNG and
world state. Equal-time snapshots are derived from saved positions and
readiness when simulation resumes. Ordinary saves occur at player
decision boundaries, where no non-player batch is partially processed.
See [save handling](graphics.md#what-persists) for the persisted and derived state.
