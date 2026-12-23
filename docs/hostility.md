# Hostility as state — C3.1

C3.1 separates ordinary behavior, directional hostility, current target and
combat technique. Existing generated monsters still pursue and attack the
player. Household residents continue to use their existing motivation model.

## Actor state and turn selection

An actor keeps its ordinary `ai` controller. A combat-capable actor also
has a `combat` component, either `MeleeCombat` or `ArcheryCombat` from
`components/combat.py`. Passive is the ordinary controller for an existing
monster, and HouseholdAI remains the ordinary controller for an armed
household resident.

An actor's `hostile_toward(other)` query consults its initial
`hostile_to_player` disposition, a single explicit hostile actor reference,
and an optional hostile creature classification. This relation is directional
and independent of visibility. Use `become_hostile_toward(other)` and
`clear_hostility_toward(other)` for individual changes. The general
classification disposition persists until that disposition is changed.
There are no faction tables or collections of personal grudges.

At each scheduled actor readiness, a temporary confusion controller has
priority. Otherwise the combat component tries to acquire a visible hostile
actor or continue a pursuit. Its action selector returns an ordinary game
Action, including a wait when deliberately preparing a bow, or None when
there is no combat action. In the latter case the ordinary controller acts.
The engine retains its existing equal-time batches, action costs and
floor suspension semantics.

Combat keeps one target reference, its last seen location and the remaining
pursuit path. Melee and archery use the same production movement rules,
including legal paths from and onto furnishings. Archer preparation, range,
four-point bow damage and melee behavior remain as in the original game.
Acquiring or clearing hostility does not change readiness or the clock.
A target must still be living, present on the same floor and hostile from
the attacker's perspective to be pursued. If sight is lost, the remaining
previously established path can be followed. When the path runs out or the
target is invalid, the active intention is released. A visible target with
no applicable combat action allows an ordinary activity.

`perception.can_see(observer, subject)` tests actors on the same floor.
Player encounters reuse the current reciprocal symmetric-shadowcast field
to maintain the historical combat behavior. Non-player encounters calculate
visibility against the same production terrain transparency, independently of
the player's field. The latter calculation runs only on demand for eligible
combat targets. Closed doors and walls still obstruct vision.

## Household interruption

HouseholdAI survives an engagement as the same object, with its original
personality, appetites, motives and room memory. At the point where a
scheduled combat action takes priority, HouseholdAI integrates the elapsed
part of its last action. The abandoned activity and its path are cleared,
which releases its destination reservation. Subsequent action intervals
advance need growth without activity relief. Movement during those intervals
also relieves exercise at its ordinary rate. Movement and recovery follow
the existing rules, including leaving furniture.

An interrupted meal may finish its currently committed wait interval before
the actor is ready to fight. No extra action is granted when an attitude
changes. Clearing hostility immediately releases a matching target and
leaves the existing recovery delay in place. At the next readiness the
resident can choose a new activity from its current needs. Confusion also
interrupts household activity and advances needs during the override.
The previous ordinary controller and the combat component remain attached
and confusion restores that controller when the effect expires.

Player bump attacks and automatic enemy spells consult directional hostility.
A neutral resident, even one equipped for combat, may exchange places with
the player under the existing physical restrictions. Confused creatures
retain their accidental attacks. The fireball still hits everybody in its
area. Damage carries the responsible actor to the death handler. The player
receives experience for the player's kills, including those from area spells.
Non-player kills award no player experience.

Household inspection displays the current ordinary activity or fighting
status. The existing sprite and furniture rendering continue to use the
physical occupancy and activity state. The specialized experimental helper
now has a neutral disposition, consistent with its following behavior.
Its existing population weight is zero.

## Off-duty archer demonstration

From the project root, launch:

```sh
./run.sh --seed 42 --hostility-demo 8
```

Press N, then Enter. This development start uses the normal eighth-floor
geometry, furnishings and household demo generation. It removes the initially
hostile monsters on the selected demonstration floor so that the encounter
can be observed in isolation. A generated humanoid resident becomes the
identifiable off-duty archer with the existing archer artwork, its original
ordinary personality and the usual archery capability. It begins hungry at
.98 normalized hunger beside a visible dining opportunity when available.
Other inhabitants choose ordinary activities as usual.

Stay on the arrival tile at (27, 5).

1. Wait twice with the period key. The archer walks to the chair at (24, 8)
   and starts eating.
2. Press F8 to make the archer hostile toward the player. The toggle takes
   no turn. The current meal wait finishes according to the scheduler.
3. Wait four more ordinary turns. The archer prepares its bow and shoots,
   reducing the player's HP from 30 to 26.
4. Press F8 again to clear hostility. Wait once. The archer resumes eating
   at the same chair on its next scheduled action.

F9 prints the resident's ordinary behavior, needs, chosen activity and
alternative scores alongside combat capability, hostility toward the player,
active target and last seen location. F8 is available only with the
`--hostility-demo` option and an available demo archer. The demonstration
has its own `hostility-demo.sav` slot. The existing household demo and natural
floor starts remain available.

These specific arrival coordinates and timings are for seed 42 and floor 8.
Other suitable floors can be selected, including floors whose local dining
opportunities require the archer to travel further. In an additional 500-turn
observation after the demo engagement, the same archer visited nine room IDs
and was observed walking, reading, resting, eating, strolling and idling.

## Adding another inhabitant

Construct an Actor with `ai_cls=HouseholdAI` and configure its existing
Characteristics, Personality and individual motives as usual. Supply
`combat=MeleeCombat()` or `combat=ArcheryCombat()` for an armed resident.
With the default disposition it begins neutral. Set
`hostile_to_player=True` for an initially hostile inhabitant.

For an explicit encounter after placement, call
`actor.become_hostile_toward(other)`. Combat can acquire a visible target
automatically at its next readiness. To specify who it should pursue, use
`actor.combat.set_target(other)` on a combat-capable actor. The target
is still subject to hostility, same-floor membership, life and visibility
checks. Setting the target gives no remembered position. Clearing the
individual hostility through `actor.clear_hostility_toward(other)` releases
the pursuit and allows the ordinary controller to resume at its next turn.
A creature classification may also give it a general hostile disposition.

The ordinary rat and armored rat have separate CreatureKind values.
The domestic cat declares hostility toward the ordinary rat classification
at creation. The ordinary production cat has no combat component, so the
new disposition does not change the household's existing simulation.
The focused cat-and-rat test gives a cat MeleeCombat and a usable melee
power, in a room outside the player's sight. It acquires the ordinary rat,
pursues and kills it, ignores the armored rat, remains neutral toward the
player and resumes ordinary household decisions. The player gains zero
experience from that kill.

## Compatibility and validation

The generator revision stays at 5. Ordinary geometry, furnishings and
population streams were preserved. Old hostile AI pickle identities are
retained for loading. The save loader converts legacy melee and archer
controllers to Passive plus their corresponding combat component, retaining
their pursuit paths and bow preparation counter. Confusion chains are
preserved and their underlying legacy controller is converted. The old
peaceful flag is consumed during migration. Old household actors receive
neutral dispositions, and old cats and rat records receive their
classifications. Actor references and the separate ordinary/combat states
are serialized with the existing save system.

The complete ten-floor physical, decoration and initial household fingerprints
matched the C2 tree for seeds 42, 78 and 14. The furnishing verification also
matched all 2,115 reference rooms across ten towers. The test suite passed
190 tests, including all existing rendering reference fixtures. Mypy passed 112 source files. Focused tests cover directional
hostility, acquired and cleared targets, physical furniture transitions,
interruption and elapsed needs, confusion, player and non-player combat,
sight loss, removed/off-floor targets, legacy confusion state migration
and save/load during the actual demo engagement including a floor suspension.

An independent comparison ran ordinary production player actions toward
nearby monsters on seeds 42, 78 and 14 on floors 1 and 4. The complete
per-turn fingerprints (actor positions, HP, player XP, readiness, messages,
RNG, resident state and visibility) matched the pre-change implementation
for all six runs.

| Seed / floor | Turns | Player HP | Experience | Outcome |
| --- | ---: | ---: | ---: | --- |
| 42 / 1 | 100 | 4 | 340 | In progress |
| 78 / 1 | 100 | 16 | 270 | In progress |
| 14 / 1 | 100 | 2 | 250 | In progress |
| 42 / 4 | 22 | 0 | 90 | Defeat |
| 78 / 4 | 24 | 0 | 100 | Defeat |
| 14 / 4 | 15 | 0 | 10 | Defeat |

An actual C2 save from seed 42 after six ordinary player actions also loaded
under both implementations. Forty subsequent actions produced identical
fingerprints through time, movements, combat and household behavior.

Using the existing household benchmark (three trials per seed, median on the
same machine), startup and 50 ordinary waits were close to C2.

| Seed | C2 startup (s) | C3.1 startup (s) | C2 50 waits (ms) | C3.1 50 waits (ms) |
| --- | ---: | ---: | ---: | ---: |
| 42 | 1.885 | 1.851 | 344 | 354 |
| 78 | 1.499 | 1.453 | 363 | 372 |
| 14 | 1.515 | 1.490 | 260 | 263 |

All benchmark household initial and post-simulation fingerprints matched
and each player retained 30 HP. The small measured increase in ordinary
turn processing is consistent with the extra combat target checks.

## Next developments

Hostility is an explicit disposition. Recognition, witness reactions and
alarms can later change it through those same actor methods. There is no
automatic recognition, noise or crime model. The player may intentionally
toggle the demo, and ordinary monsters retain their initial aggression.

Perception of other actors is terrain-based. Actor occlusion, hearing,
shared sightings and search beyond a remembered route are deferred.
Non-player visibility is computed on demand, and the need for cached
observer fields should be evaluated when automatic hunting or more frequent
non-player combat is introduced. Combat messages currently use the ordinary
game log. Off-screen information presentation will need attention when
non-player encounters become part of regular play.

One explicit hostile actor reference and one active target suffice for
this milestone. Production cats keep their new disposition without
automatic hunting. The expanded household, furnishing generator and original
monster population mechanism still coexist.
