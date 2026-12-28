# Hostility as state and deliberate aggression

Disposition, combat capability, current target and ordinary behavior are separate. A guard can eat lunch while neutral and draw a bow when provoked.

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
including legal paths from and onto furnishings. Archers can prepare a four-point
shot at range or attack in melee.
Acquiring or clearing hostility does not change readiness or the clock.
A target must still be living, present on the same floor and hostile from
the attacker's perspective to be pursued. If sight is lost, the remaining
previously established path can be followed. Physical doors can be opened
along that route while the movement waypoint remains pending. When the path runs out or the
target is invalid, the active intention is released. A visible target with
no applicable combat action allows an ordinary activity.

`perception.can_see(observer, subject)` tests actors on the same floor.
Player encounters use the reciprocal symmetric-shadowcast field. Non-player encounters calculate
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

Noncombatants can [flee a visible personal enemy](witness.md#flight-and-immediate-danger)
at the same readiness boundary. This also applies to a surviving cat.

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

F9 shows the current activity, combat target, disposition and any reported or last-seen position. [Inspection commands](development.md#inspect-a-household)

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

Cats declare hostility toward ordinary rats. Armored rats have a separate classification. A cat needs a combat component to pursue and attack its enemy.
