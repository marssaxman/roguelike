# The Witness

The burglar can now turn a peaceful meal into a local security incident. A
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

New inhabitants are protected by default. The creature declarations specify
who can report an incident and who has security duties. Each actor's
disposition toward the player remains independent of these capabilities.

| Creature | Protected | Can report | Security |
| --- | --- | --- | --- |
| Household humanoid | Yes | Yes | No |
| Orc or wizard | Yes | Yes | No |
| Troll or giant | Yes | No | No |
| Soldier or archer, including the neutral guard | Yes | Yes | Yes |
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

After civilian population, the security pass repurposes one existing soldier
or archer closest to the station into a neutral `HouseholdAI` inhabitant.
Stats, art and original movement/combat capabilities remain in place. When
no such actor exists, one is spawned in available residential space using a
connectivity check. Other generated monsters remain initially hostile. The
ordinary cast and cats retain their existing generation model; station geometry
can change which initial civilian cells are available. The original household
and off-duty archer demo floors retain their isolated setup. Generator revision
6 records the new station and security population pass.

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

## Playtest

### Ordinary ground-floor combat

Run `./run.sh --seed 14` and press N then Enter. Use 1× zoom if needed to
see the entire dining room. The following sequence uses ordinary movement
and bump attacks with the starting equipment.

1. Press Down, End, Down, then End six times. End moves southwest.
2. Press Left. At (27, 10) the player has 28 HP and the orc is just above
   at (27, 9). The orc has already struck once, with no alarm.
3. Press Up. The Dwarven cellarer at (22, 10) reacts and flees southwest.
   Press Up twice more. The Gardener reacts to the second strike and
   ducks behind the eastern wall. The orc dies on the third strike.
4. Wait four times with the period key. The cellarer warns the Scullion
   from out of sight. The Scullion at (17, 15) shows a gold exclamation
   mark. The nearby rat continues to attack during the waits.

The [animated encounter](screenshots/orc-witness.gif) and
[four-frame comparison](screenshots/orc-witness.png) use the actual SDL
renderer at 32 pixels per cell. Reproduce them with
`venv/bin/python tools/preview_alarms.py --orc`. Only the animation clock
is controlled. All actors and furnishings are in their generated positions
and the actions come from the ordinary input handler.

### Isolated Witness demonstration

From the project root, run:

```sh
./run.sh --seed 42 --witness-demo 8
```

Press N then Enter to start a fresh run. This uses the ordinary generated
eighth-floor terrain, station and furnishings. The demo isolates two ordinary
humanoids and the neutral armed guard, placing the diners near an accessible
meal and the guard at the actual post. Hunger and duty start high to make the
initial choices easy to observe. The dining-side door at (28, 14) begins
open to keep the warning and investigation observable. The guard starts
50 ticks later so the messenger can clear the narrow approach. The ordinary chooser and scheduler determine
every subsequent action.

1. Wait twice with the period key. The Valet is eating at (27, 8), the House
   guest is eating at (26, 8), and the unseen Archer is standing watch at
   (17, 26). You stand at (27, 9).
2. Ctrl + Up punches the Valet. Both diners become alarmed. The House guest
   shows a gold exclamation mark and the Valet shows the combat strike.
   Wait once. At tick 300 the House guest leaves the chair and flees. The
   Valet is trapped against the wall with the burglar blocking the exit.
3. Stay in the room and wait. The guest breaks sight, runs toward the station
   and warns the Archer at tick 2800. The Archer acquires the burglar by
   tick 5100. F9 prints the alarm's culprit, location, age, intensity, expiration, duty, activity
   target and scores, and combat investigation. The guard begins outside sight
   and hearing range. The warning takes time and the guard investigates the
   attack's location.
4. Alternatively, after the first punch and one wait hide in the side room at (24, 17).
   Starting at (27, 9), use End, Page Down, End, Down, Page Down, Right,
   Page Down twice, End, Page Down, End, Down three times, End, Home twice.
   At (26, 21), use Shift-Up twice to enter the open door at (26, 20)
   and close it behind you at (26, 19). Continue Shift-Page Up,
   Home, Left twice to (24, 17). Wait there. The guard investigates the
   original report and the closed side-room door conceals the burglar
   during that investigation. Hostility persists after expiry.


The demo uses `witness-demo.sav`, with no debug toggle required. The earlier
household and hostility demo commands and F8/F9 controls remain available.

### Crowded dining room preview

Run the following command from the project root to capture a comparison
and a looping preview with the software SDL renderer.

```sh
venv/bin/python tools/preview_alarms.py
```

The capture starts with the seed-42 Witness demonstration after two waits.
It adds a Cook at (24, 10), a Housekeeper at (25, 11) and a Footman at
(28, 14). The Footman starts out of sight around the corner.
The two extra witnesses are ready at tick 300 and the Footman at tick 400.
Ctrl + Up produces three simultaneous witness reactions at tick 200. Press
End to step southwest and see the Footman through the open door. The Cook
and Housekeeper flee. The House guest has no clear exit and shouts at
tick 300, informing the Footman. The ordinary
scheduler and warning rules determine the outcome.

The script uses fixed wall-clock timestamps at 40 ms intervals and crops
the actual rendered map at 32 pixels per tile. The stills show the quiet
room, the strike and peak reactions, then the warning at 40 and 440 ms.
The preview holds the initial and final frames for readability.

[Animated preview](screenshots/alarm-effects.gif) · [Four-frame comparison](screenshots/alarm-effects.png)

## Flight observations

Paired runs on 42/1, 78/1, 14/1 and 42/8 used the natural populations and
one legal attack per floor. The player stayed at the incident for 60 turns.
Unrelated hostile monsters stayed stationary. Eight noncombatants learned
the incidents directly, including the targets. The first evasive move
increased distance or broke sight. All eight made one at their first
ready action, compared with five previously. The previous delays were
300, 400 and 400 ticks.

Four chose flight, gaining 1, 6, 7 and 5 tiles during those journeys.
The other four had useful station routes. Seven broke sight and sought
assistance. The seed-78 Butler gained one tile and remained in sight,
with no better local escape. Across the four floors, ready actions ending
within two visible tiles fell from 15 to nine. Neither run included an
ordinary meal, reading or rest there. The controlled dinner and confinement
tests in `tests/test_flight.py` cover those cases directly.

Warnings fell from 32 to 30 and responding security actors from 16 to 14.
Three neutral guards responded in both runs. The four flight choices
completed without blocked escape steps. The instrumented runs averaged
4.1 to 4.2 ms per quiet turn and 6.9 to 7.4 ms per alarmed turn. These
are single paired runs under shared machine load.

## Expanded protection comparison

Run `venv/bin/python tools/compare_protection.py` to compare the previous
and expanded creature declarations on floors 1, 4 and 7 of seeds 14, 42,
78 and 7. Each pair starts from the same generated world and landing.
The diagnostic follows the shortest available ordinary route toward an
initially hostile opponent and uses bump actions for up to 60 turns or
until defeat. The player has normal starting equipment and health. All
actors take their ordinary turns. The comparison changes only the original
monsters' protection and reporting flags in the previous-rule copy.

A witnessed strike means that at least one other actor learned the incident
directly at the time of the attack. A witnessed opponent counts once even
if struck repeatedly. Newly hostile inhabitants were peaceful toward the
player at the start and subsequently learned a report. Guard responses
count distinct security actors who pursued the player or investigated
while holding a report. The totals count actors separately on each floor.

| Measure across 12 floors | Previous | Expanded |
| --- | ---: | ---: |
| Witnessed strikes | 25 of 113 (22%) | 48 of 109 (44%) |
| Opponents with a witnessed fight | 12 of 61 (20%) | 21 of 58 (36%) |
| Floors with a firsthand witness | 7 | 10 |
| Inhabitants informed | 46 | 90 |
| Newly hostile inhabitants | 25 | 46 |
| Successful warnings | 39 | 70 |
| Floors with a guard response | 8 | 10 |
| Responding guards | 22 | 27 |
| Guards investigating | 13 | 18 |
| Initially neutral guards informed | 2 | 3 |
| Player defeats | 8 | 8 |

The largest change was on seed 14's ground floor. The previous rules
produced no reports there. With expanded protection, 19 warnings informed
18 inhabitants, 11 became newly hostile and four guards investigated.
Player health at 60 turns fell from 16 to 10. Repeated attacks refresh
reports, so a busy encounter can sustain a chain of warnings even when
each recipient learns a particular report only once.

All eight upper-floor runs ended in defeat under both rules. All four
ground-floor runs survived the observation interval. The short, aggressive
routes demonstrate broader alarm propagation and a risk of attracting
several guards at once. The sample is too small to estimate ordinary player
survival. Population, stats, hearing, expiry and guard behavior are unchanged.

## Running the Witness diagnostic

The development-only diagnostic records actual incident/warning deliveries and
security actions while the production scheduler runs. It compares quiet and
alarmed runs over 10,000 ticks with three trials per case by default. The demo
runs use ordinary movement to the side room; the natural floor runs hold
unrelated hostile monsters as stationary obstructions and use a large player
HP pool so no early death truncates observation. No subsequent player attack is
issued. Maximum distance is the largest Manhattan displacement from the report
position to a recipient when they first receive information. Mode and blocked
journey measurements are snapshots at player decision boundaries.

```sh
venv/bin/python tools/analyze_witness.py --seed 42 --floor 8
venv/bin/python tools/analyze_witness.py --seed 42 --floor 1 --ordinary
venv/bin/python tools/analyze_witness.py --seed 78 --floor 1 --ordinary
venv/bin/python tools/benchmark_household.py --seeds 42 78 14 --trials 3 --active-turns 50
```

## Original Witness validation and results

The new focused tests cover actual lethal and zero-damage incidents, victim
alarm, cat protection, spell collateral, obstructed visibility, local sound
around corners, multiple recipients, hidden messengers, unchanged original
report timestamps, expiry and stale information, duty, inaccessible stations,
reported-position investigation, save/load during warning and investigation,
floor suspension, and both outcomes of the actual generated demonstration.
A saved pre-Witness tower at tick 300 loaded successfully and completed 20
subsequent ordinary waits. Older worlds retain their existing layout and cast.
Stations, reporting capabilities and neutral security are supplied by new tower
generation. The final full suite passed all 215 tests, including SDL reference
frames and interaction tests. Mypy passed all 117 source files.

Eight generated towers (seeds 0, 1, 2, 14, 42, 78, 121 and 2024) had one station
and one neutral guard on each of their nine ordinary floors (72 total). No
living actors initially overlapped. Seed 78 had 16 household actors on its
starting floor, including cats and the guard. For seeds 42, 78 and 14, complete
geometry, ordinary furnishings, decoration, loot and original monster
position/stat fingerprints matched pre-Witness generation. All 27 security
conversions reused existing soldier or archer placements in those three
seeds. The original hostile population was preserved apart from the deliberate
neutral conversions. The updated floor-8 reference images move one initially
visible house guest from (24, 11) to (24, 12). The floor-9 image adds the
station at (31, 16). Removing that station reproduced the original render
hash exactly.

### Isolated incident results

All three incidents informed the surviving victim in addition to the firsthand
witnesses counted below. The quiet comparisons issued zero warnings. The
maximum distance is measured from the attacker's reported position to the
new recipient's position at delivery, in Manhattan tiles. The last warning
and expiry are measured in ticks after the original attack.

| Case | Firsthand witnesses | Subsequently informed | Warnings | Responding guards | Investigating guards | Neutral guards responding | Maximum distance | Final warning | Expiry |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 42/8 demo | 1 | 1 | 1 | 1 | 1 | 1 | 27 | 2,550 | 6,000 |
| 42/1 natural | 1 | 14 | 14 | 7 | 7 | 1 | 56 | 5,000 | 6,000 |
| 78/1 natural | 2 | 8 | 7 | 3 | 2 | 1 | 51 | 5,300 | 6,000 |

The demo guest relayed the incident from (20, 22) to the Archer at (17, 26),
2,550 ticks after the attack. In the retreat run the Archer searched the last
reported location and never acquired the player, who retained all 30 HP. On
naturally populated ground floors, overlapping hearing neighborhoods led to
much broader dissemination. The initially neutral guard responded in every
case, along with already hostile archers where available. The distances of
51–56 tiles over 50–53 movement turns reflect successive local actions.
There was no fresh incident, repeated identical delivery, active investigation
or unexpired report at the end of any run. These are three observed cases,
so they establish that warnings can reach distant assistance without an
indefinite cascade. They also show that a single assault on a crowded lower
floor can bring a substantial number of armed adversaries into play.

Station occupancy (maximum number of inhabitants on post or protection
positions sampled at player decisions) was 1 to 1 in the demo's quiet and
alarmed runs, 2 to 4 on seed 42 ground floor and 1 to 3 on seed 78 ground
floor. Blocked-journey samples increased from 0 to 3, 21 to 45, and 25 to 45
respectively. These are samples of the current decision reason, so they may
include the same blocked journey across adjacent player turns. The congestion
warrants playtesting when populations grow. Actors continued ordinary activity
selection after expiry, and the diagnostic runs completed without a stalled
investigation.

### Performance

The existing production benchmark ran three trials per seed before and after
implementation. Each value is the median wall-clock time. The player waited
50 ordinary turns on the ground floor and retained 30 HP in all six benchmark
cases.

| Seed | Pre-Witness startup (s) | Witness startup (s) | Pre-Witness 50 waits (ms) | Witness 50 waits (ms) |
| --- | ---: | ---: | ---: | ---: |
| 42 | 1.933 | 1.999 | 353 | 383 |
| 78 | 1.506 | 1.573 | 383 | 406 |
| 14 | 1.548 | 1.594 | 270 | 280 |

Startup increased by approximately 3–4 percent, and ordinary waiting by
approximately 4–9 percent. This includes the guard generation pass and the
additional ordinary household duty decisions.

The isolated-incident diagnostic used three trials per case and 10,000
additional ticks. The measured time includes actor actions, reporting
instrumentation, and the diagnostic player's movement decisions.

| Case | Quiet (ms) | Alarmed (ms) | Additional cost |
| --- | ---: | ---: | ---: |
| 42/8 demo | 76 | 82 | 7% |
| 42/1 natural | 450 | 611 | 36% |
| 78/1 natural | 569 | 669 | 18% |

The alarmed cases add routes, pursuit, warnings and household reconsideration.
The denser natural cases are still below seven milliseconds per ordinary
movement turn on this test environment, averaged across the observation.
Future tuning should assess how often guards from distant rooms converge, and
whether the eight-step hearing range or 60-turn lifetime is too generous on
busy floors. The ordinary motivation values were left intact.

## Limitations

Recognition of burglars outside a witnessed attack, non-player culpability,
hearing beyond local warnings, deliberate defensive door closing,
additional duties and search patterns are future work. Inhabitants do not know
individual guard locations. A blocked investigation may end before reaching its
reported neighborhood; a new incident is required to warrant another attempt.
An unarmed inhabitant may choose ordinary needs over a fading alarm. A crowded
station or an unattended one may be a poor place to obtain help. These are
intentional consequences of available physical space and ordinary decisions.
