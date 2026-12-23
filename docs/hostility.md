# Hostility as state and deliberate aggression

C3.1 separates ordinary behavior, directional hostility, current target and
combat technique. Existing generated monsters still pursue and attack the
player. Household residents continue to use their existing motivation model.

## Actor state and turn selection

An actor keeps its ordinary `ai` controller. A combat-capable actor also
has a `combat` component, either `MeleeCombat` or `RangedCombat` from
`components/combat.py`. Passive is the ordinary controller for an existing
monster, and HouseholdAI remains the ordinary controller for an armed
household resident.

An actor's `hostile_toward(other)` query consults its initial
`hostile_to_player` disposition, an ordered tuple of explicit hostile actor
references, and an optional hostile creature classification. This relation is
directional and independent of visibility and engagement. Use
`become_hostile_toward(other)` and `clear_hostility_toward(other)` for individual
changes. Multiple aggressors can be remembered, even while combat pursues a
single target. Explicit hostility persists for the game unless cleared. The
general classification disposition persists until that disposition is changed.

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

## Deliberate attacks and provocation

Ordinary directional movement still exchanges positions with neutral residents
and attacks enemies. Shift + direction retains careful furniture traversal.
Ctrl + direction deliberately attacks the adjacent cell using MeleeAction,
including when Shift is also held. A opens attack targeting, initially selecting
the nearest eligible visible enemy or the player's own cell. Move the reticule
with the usual targeting controls and confirm with Enter or a left click.
Escape cancels. The colored reticule and attack status distinguish legal and
invalid selections. Both commands use the same melee reach, furniture contact
and visibility validation. Invalid attempts take no time, and invalid targeting
confirmations leave the reticule active. Inventory A retains its use/equip role.

A surviving victim becomes hostile toward the responsible actor after a legal
attack (even at zero damage), actual injury, or successful confusion spell.
`Actor.provoked_by` handles the reaction. `Fighter.take_damage` reports actual
injury, and the melee action reports a zero-damage attempt directly. Environmental
damage with no responsible actor and self-inflicted injuries create no personal
hostility. Repeated aggression preserves combat preparation, target, path, and
readiness. The player does not record hostility merely for choosing to attack.

An armed resident reacts at its ordinary scheduled readiness, using the
existing combat arbitration. Losing sight or exhausting a pursuit releases the
active engagement, while hostility persists. The creature can resume household
activities and engage again when it sees the attacker. Unarmed residents keep
their ordinary AI even when hostile, and do not interrupt resting merely through
their disposition. They remain valid targets for subsequent ordinary bump attacks.
Visible hostile actors with combat capability or a confusion override interrupt rest.

Explicitly targeted confusion accepts visible neutral residents and preserves
their ordinary controller, combat component and hostility across recovery.
The fireball still hits everybody in its area. Other automatically targeting
offensive scrolls continue to select hostile enemies. Damage carries the
responsible actor to the death handler. The player receives experience for the
player's kills, including those from area spells. Non-player kills award no
player experience. New player-caused hostility is announced once when visible.
Invisible non-player fights do not announce their attacks to the player.

Household inspection displays the current ordinary activity or fighting
status, including hostility toward the player. The existing sprite and furniture
rendering continue to use the physical occupancy and activity state. The specialized experimental helper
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

1. Wait twice with the period key. The archer walks to the chair at (22, 8)
   and starts eating.
2. Press F8 to make the archer hostile toward the player. The toggle takes
   no turn. The current meal wait finishes according to the scheduler.
3. Wait four more ordinary turns. The archer prepares its bow and shoots,
   reducing the player's HP from 30 to 26.
4. Press F8 again to clear hostility. Wait once. The archer resumes eating
   at the same chair on its next scheduled action.

To provoke the archer through ordinary gameplay, start a fresh demonstration.

1. Wait twice with the period key. Move Left five times, End (southwest) once,
   then Down twice. The player stands at (21, 8), next to the eating archer.
2. Press Ctrl + Right. The archer takes four damage, becomes hostile, and
   interrupts the meal at its scheduled readiness. An ordinary Right now
   attacks again, taking the archer to two HP.
3. On a fresh run, follow the same approach and press A, Right, Enter instead.
   This produces the identical first attack and reaction. A left click on the
   archer in attack targeting also works.
4. To see hostility persist after sight is lost, following the first attack
   leave the archer alive and move Page Down six times (southeast), then Right
   twice across the doorway at (28, 14). At (29, 14) the archer abandons combat
   and begins walking. Press Page Down, Down, Home twice (northwest) to return
   through the doorway. The archer reacquires the player at (28, 14), with no
   further provocation.

The demo chooses a dining seat with a short walking approach near the arrival
point. F8 remains a development-only toggle. Clearing it also clears the player's
personal hostility toward the demo archer to reset the demonstration.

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
`combat=MeleeCombat()` or `combat=RangedCombat()` for an armed resident.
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

`RangedCombat` is the new name for `ArcheryCombat`. The old class name
remains a pickle alias. C3.1 saves with a single explicit hostility reference
are migrated to the ordered tuple, preserving active targets and bow preparation.
No generator revision is needed for this change.

The deliberate attack implementation was compared against C3.1 across seeds
42, 78 and 14. All ten floors matched their original physical, decoration and
household generation fingerprints. Ordinary combat traces on floors 1 and 4
matched for every recorded turn (361 turns in total), including positions,
HP, experience, readiness, messages, random state, household activity and
visibility. The original F8 demonstration, both deliberate attack commands,
loss of sight and subsequent reacquisition were exercised with the production
input handlers and scheduler. SDL tests exercise attack targeting and mouse
confirmation at normal and doubled zoom. A real C3.1 snapshot loaded with its
bow preparation counter and active target preserved. All 201 tests passed,
including the existing rendering reference fixtures. Mypy passed all 113 source
files.

Three-trial medians from `tools/benchmark_household.py --seeds 42 78 14
--trials 3 --active-turns 50` on the current test environment showed mixed
wall-clock variation with identical initial and final household fingerprints:

| Seed | C3.1 startup (s) | Provocation startup (s) | C3.1 50 waits (ms) | Provocation 50 waits (ms) |
| --- | ---: | ---: | ---: | ---: |
| 42 | 5.700 | 5.175 | 1060 | 900 |
| 78 | 3.659 | 4.132 | 959 | 1071 |
| 14 | 4.334 | 3.953 | 743 | 691 |

The absolute timings were higher than the historical C3.1 measurements below.
There was no consistent slowdown across seeds in the same-session comparison.
All players retained 30 HP in these idle-player runs.

The following records the original C3.1 validation.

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
alarms can later change it through those same actor methods. Deliberate attacks
and injury establish hostility directly. Ordinary monsters retain their initial
aggression. Noncombatant complaints, fleeing, obtaining help, and forgiveness
remain future work.

Perception of other actors is terrain-based. Actor occlusion, hearing,
shared sightings and search beyond a remembered route are deferred.
Non-player visibility is computed on demand, and the need for cached
observer fields should be evaluated when automatic hunting or more frequent
non-player combat is introduced. Combat messages use the ordinary game log. Hostility and attack feedback
respect player visibility.

Combat selects one active target at a time, preferring an existing pursuit
and then eligible visible explicit aggressors in their recorded order. Production cats keep their new disposition without
automatic hunting. The expanded household, furnishing generator and original
monster population mechanism still coexist.
