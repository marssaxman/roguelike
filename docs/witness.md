# The Witness

The burglar can turn a peaceful meal into a local security incident. A
household witness can acquire hostility, abandon a meal, travel to a guard
station and communicate information that lets a guard investigate. Guard duty,
ordinary household activities and actual combat use their existing controllers
and the production actor scheduler.

## Incidents, alarm and information

`household/alarm.py` contains an immutable `Alarm` with a culprit reference,
last observed position, observation tick and expiry tick. A new incident lasts
6,000 elapsed floor ticks (60 ordinary movement turns). Intensity is the
remaining fraction of that interval. Expired reports remain as knowledge and
hostility persists. An expired alarm supplies no utility or warning action.

The trigger is a legal melee attack by the player, including zero damage, or
actual damage attributable to the player. `Fighter.take_damage` reports injury
once and the melee action reports a legal zero-damage attempt separately. A
victim that dies remains a physical incident location for witnesses. A living
victim can witness the aggression itself. In either case, reporting inhabitants
need terrain visibility of both the culprit and the victim's location using
their own symmetric-shadowcast sight field. A surviving victim may become
personally hostile through damage even when the spell caster is unseen.
Confusion without damage retains its existing provocation rules.

Inhabitants are protected by default. The creature declarations specify
who can report an incident and who has security duties. Each actor's
disposition toward the player remains independent of these capabilities.

| Creature | Protected | Can report | Security |
| --- | --- | --- | --- |
| Household humanoid | Yes | Yes | No |
| Orc or wizard | Yes | Yes | No |
| Troll or giant | Yes | No | No |
| Guard or archer, including the neutral watchkeeper | Yes | Yes | Yes |
| Domestic cat | Yes | No | No |
| Rat or armored rat | No | No | No |
| Player or Helper | No | No | No |

The Helper follows the burglar and is outside Bob's household. The wizard
factory has the same reporting capability as the orc. The current tower
population tables still omit wizards and give the Helper zero weight.

Only the player's aggression against a protected creature initiates a report.
An orc striking the burglar draws no accusation. If the burglar retaliates,
anyone who sees both participants can object, even if the orc struck first.
An eligible survivor can also learn the report itself. A lethal first blow
still leaves an incident for witnesses. Killing either kind of rat produces
no alarm. A cat, troll or giant can be the victim of a witnessed attack
without being able to report it personally.

Learning a report always establishes persistent hostility toward its culprit
when eligible. An actor holds one alarm. The latest observation wins, with
expiry and persistent actor ID breaking ties deterministically. A repeat
requires no action unless the recipient lacks the hostility or has older
information. Original observation and expiration ticks travel with the report.
Merely seeing someone already regarded as hostile produces no fresh alarm.

`GameMap.local_time` is the existing floor clock minus its accumulated paused
time. The engine adds the suspension interval to that offset when rebasing
readiness. Alarm timestamps therefore stay in the floor's elapsed simulation
coordinate system. No new scheduling loop or periodic decay is necessary.

## Warnings

A warning is a 100-tick `WarnAction`. A bounded cardinal weighted search
uses a budget of eight. Floor, furniture and open doorways cost one unit;
closed doors cost four units and solid walls are impassable. The search
considers cheaper routes around obstacles. Only eligible listeners within
that hearing neighborhood can learn the report. See [Interior doors](doors.md). The scheduler awards no immediate turn or
changes to recovery when someone receives information. The sender checks for
useful recipients before attempting the action, using recipients' knowledge to
avoid repeated identical shouts. The sender retains its own report and can
warn another group as it travels.

Warning consumes ordinary action time. It pauses a household journey while
preserving the path and destination. Previous activity effects are integrated
up to readiness and the warning interval provides no activity relief. The
player hears a visible inhabitant shout for the guards or a generic shout
behind a wall only if the player is in the hearing flood.

## Visual feedback

A gold exclamation mark appears over an observer when they first witness
an attack or receive a warning. A struck inhabitant can learn the same
alarm, with the combat strike providing the visual feedback. A newer report
during an existing alarm updates the information without repeating the
reaction. Once the alarm expires, a new incident can start another reaction.
A successful warning that reaches an eligible listener outlines the
speaker's silhouette in gold. The victim's combat strike,
multiple witnesses' reactions and a speaker's warning can appear together.

The player must see the actor both when the event occurs and while it is
displayed. A reaction that falls out of sight ends immediately. An unseen
speaker retains the anonymous message when audible. Effects follow actors
in view, expire in wall time, clear on a floor change and are omitted from
saves. See [transient map effects](graphics.md#transient-map-effects) for
timing, dimensions and layering.

## Stations and guard duty

A `guard station` is a distinct one-cell solid furnishing using the bundled
directional desk artwork. A dedicated placement pass runs after ordinary
furniture, loot and monster placement, and before household population. The
pass uses a new `SECURITY` seed stream and the existing `RoomAccess` validator.
It prefers accessible room space near an opening while avoiding landing and
opening approaches, occupied cells and required furniture faces. It checks
that putting the station down and standing at its post preserve ordinary room
connectivity. Each site needs a clear post and other nearby floor space. One
station is attempted per ordinary residential floor, with none at the summit.
If no suitable site exists, the floor remains without a station.

The environment derives `stand watch` on the working face and `seek protection`
on distinct nearby floor cells reached within two cardinal steps of the post.
Existing occupancy, approach, path and destination reservation mechanisms
apply. A frightened inhabitant can gather near a station even with nobody on
watch. Stations grant no information or protection by themselves.

`GUARD` extends the humanoid characteristics with `Need.DUTY` and the
watch capability. Duty grows by 36–54 millionths of normalized need per tick,
with an independent utility weight of .96–1.44. Its discomfort is
1.8 times the squared level. A 2,000-tick watch activity relieves .85 duty
before ordinary growth. Hunger and fatigue may interrupt watch and guards
can independently choose meals, reading, sleep, rest or exploration. No
guard is assigned a permanent station or a fixed attendance schedule.

Security positions can hold melee guards or archers. Each position has a 20% chance of an archer, controlled by
`ARCHER_FRACTION` in `household/security.py`. Guards use ordinary melee
with 12 HP, 1 defense and 4 power. Archers retain their bow and melee attacks.

Both use `HouseholdAI` with the same `GUARD` motivations. They patrol, attend
to ordinary needs and pass on warnings when combat takes no priority. The
security inhabitant nearest each station starts neutral. If the floor has
a station and no security, the existing connectivity check places one
watchkeeper. Other security actors start hostile.

## Flight and immediate danger

Unarmed household humanoids and cats can flee. Guards retain their combat
and investigation priorities. A cat can flee its attacker without reporting
anything. Its general disposition toward rats does not trigger flight.
The chooser uses the nearest visible personal enemy, including a hostile
player. A new sighting can interrupt a meal or a journey even after the
alarm has expired. It neither creates a report nor extends one.

For Chebyshev distance *d*, immediate danger is `max(0, (8 − d) / 7)` in
sight and zero out of sight. A single sight field estimates cover from the
visible enemy's position. A resident considers reachable, unreserved floor
within ten ordinary steps using the same route field as other activities.
Doorways are passage points. Flight scores
`10 × danger reduction − 3 × closest approach in tiles − adjacent steps − travel cost`.
Closest approach counts only tiles closer than the starting distance.
Travel costs .012 per 100 ticks. A short route behind a wall can beat a
longer run across open ground. A station offering the same safety can win
with its additional assistance value, discounted over the ten-step horizon.
Ordinary activities lose utility in proportion to present danger.

The resident commits to a refuge while the threat stays put, including
finishing the short journey after losing sight. A changed visible position
can trigger a new choice. Blocked routes release their reservation and
retry after an ordinary idle interval. A nearby last sighting discourages
routes back past the aggressor for 600 ticks or while the alarm is active.
An unseen enemy's movements never update that position.

At readiness, the resident integrates the completed part of the previous
activity. A meal wait can delay departure by up to 300 ticks. Leaving a
chair costs 150 ticks. Opening a door still takes its own action and leaves
the waypoint pending. Fleeing residents leave doors open. A useful escape
takes priority over warning while danger is immediate. A trapped resident
can warn or wait and reconsider. The inspection label is `fleeing`. F9
shows the visible threat, danger, destination, safety contribution and
competing activity scores.

## Seeking help and investigating

Humanoids capable of seeking protection can select it through the existing
household utility chooser. At the first ready action after a new alarm, they
reconsider incompatible ordinary activity. The temporary relief score is
four times remaining alarm intensity, less ordinary travel cost, and a modest
penalty near the reported culprit. The physical route is the same resolved
ordinary household field, with actor occupancy blocking travel. The observable
mode while travelling is `running`. On arrival the actor can wait for a
600-tick activity interval and reconsider. Needs can win as alarm fades. An
expired seeking goal is abandoned even if its journey was incomplete. A
warning can interrupt travel briefly without losing its reservation. With no
reachable opportunity, ordinary decisions and useful local warnings remain
available.

Combat selection still prioritizes a visible hostile actor and an existing
pursuit. An armed security actor with a useful, unhandled current report can
investigate its recorded location through ordinary movement, using reachable
floor or furniture approaches if the cell is obstructed. The investigation
holds the original report, a path and an already-handled marker in the combat
component. The guard has no active combat target simply because it received
information. If a real target becomes visible, the guard uses ordinary melee
or ranged combat, preserving bow preparation and recovery. More recent
personal sightings take precedence over older reports. When the route ends,
a step becomes unavailable or the alarm expires, the investigation ends and
ordinary AI can resume. The same report cannot restart the investigation.
New attacks can create new reports.

[Witness reaction](screenshots/orc-witness.gif) · [Warning outline](screenshots/alarm-effects.gif)
