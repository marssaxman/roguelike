# Burglarizing Bob's castle

A servant sees you pocket the good wine. She bolts through a door. You can
follow her into the guardroom, close the door and duck behind the pantry
shelves, or leave by the grand dining room. Somewhere upstairs Bob has an
opinion about all three choices.

That's the kind of story a finished run should produce. The player learns
the castle's habits. A good guess about who works here, what lies through a
door, or where a servant is running should pay off.

## Development priorities

First make the generated world varied, interesting and explorable. Next
populate it with varied inhabitants whose interactions with one another and
the world can combine into emergent behavior. Then balance the game so it is
fun and encourages exploration and different approaches. Finally, make it
look really good. These are priorities, not a ban on iteration: a kitchen
playtest, basic tuning or readable graphics can help earlier work succeed.
Major visual polish waits until the gameplay has settled.

## Generate the castle from rules and probabilities

Let each seed generate the tower's geometry, the organization of rooms into
neighborhoods, and the layout, furnishings and occupants of each room. Put
design effort into the rules, weights and relationships that make those
choices fit together. Keep stairs, objectives and an escape route reachable.
Within those constraints, let the seed choose among plausible outcomes.

Look for good results across many seeds. A familiar kind of room should
stay recognizable while its arrangement, approaches and occupants vary.
When an arrangement repeats too often or the results feel incoherent, tune
the process. Keep memorable seeds as examples to study and replay.

For the Lair of Bob, imagine a story exception. Its antechamber, ritual chamber and
treasure room have a deliberate sequence. The generator can still vary
their geometry and details within that structure.

## What we have

The game builds a connected ten-story pyramid, remembers explored
terrain, supports turn-based movement and combat, equipment, consumables,
leveling and two-way stairs. The summit has three rooms. The player can
take the amulet, currently named “Bob's life savings”, and win by carrying
it through the exterior door. Bob speaks at the start. Residents pursue their own needs,
operate doors and warn each other about attacks. Bob himself has yet to appear.

Keep the short, argumentative voice of the menu and messages. Let Bob reveal
a rule or hint at a consequence while he's complaining. Give the player the
objective early, and let the locked front door explain why simply leaving
won't work.

## Shape of a run

| Stories | Character | What the player learns |
| --- | --- | --- |
| 1–2 | Gatehouse, supplies, kitchens and common rooms | Read a threshold, find food, lose a pursuer |
| 3–4 | Garrison and administration | Recognize patrols, overhear reports, take a detour |
| 5–6 | Guest suites, household and social rooms | Use service routes to reach valuables |
| 7–8 | Nobility, scholarship and magic | Anticipate unfamiliar effects from the surroundings |
| 9 | Bob's personal household | Prepare a way through his defenses and a way back |
| 10 | The Lair of Bob | Get past Bob and make off with the amulet |

Treat these as overlapping probability weights. Even Bob needs somewhere to
wash his socks. Give the big lower floors several centers of activity and
chances to learn. On a tiny upper floor, one compelling encounter may be enough.
Make the entrance ceremonial, even if the door opens onto a small vestibule.

The round trip matters. Keep changed doors, looted rooms, defeated residents,
discoveries and opened shortcuts across floor changes. On the way up, let a
player unlock a passage from the far side and recognize where it leads. On
the way down, make that discovery worth remembering.

## How to play a room

Look for its function, social rank and traffic. Decide whether to enter,
eavesdrop, steal, wait, sneak, fight or find another way. Each interesting
room needs a readable cue and a reason to care. A quiet pantry with a single
ration can matter more than a crowded hall.

The [furnishing engine](furnishing-engine.md) distributes activities and
places objects. The [household](living-household.md) responds to what it finds.
An ordinary room should be able to produce different stories by changing one thing,
such as who's on duty or whether the pantry has already been raided.

### Residents

Separate occupation and allegiance from species and magical ability.
Use the original groups of vermin, pets, staff, supervisors and lords.
Give each resident a home and a small number of duties or interests.
Sample who lives or works in a room from choices weighted by its purpose,
nearby activity and the floor's overall population.

| Resident | What it wants | What the player can do about it |
| --- | --- | --- |
| Rat | Food and a way back to its drain | Drop bait, follow it to a gap |
| Armored rat | To keep its territory | Recognize the armor and choose another approach |
| Castle cat | A rat to chase | Let a commotion draw it away |
| Cook | To keep the kitchen supplied | Wait until the cook's back is turned |
| Servant | Someone else to deal with a burglar | Close a door before the report reaches a guard |
| Guard | A quiet patrol or a secure post | Learn the route, make noise elsewhere |
| Archer | An unobstructed shot | Notice the wind-up and get behind a wall |
| Captain | To bring nearby guards together | Exploit the post they've left empty |
| Apprentice | To try unpredictable magic | Read an announced effect and get clear |
| Steward | To keep keys and household information safe | Observe which door the steward uses |
| Noble | Safety and the return of their valuables | Let the noble flee or risk the alarm |
| Bob | For you to get out of his castle | Take him at his word, eventually |

Start with only the states each occupation needs. A guard on patrol can
investigate a noise, pursue a visible intruder, search the last known
location and return to duty. Give a witness somewhere and someone to run
to. Let a report fail when a door closes. Save these decisions and their
remaining durations so a restart preserves the situation.
Prefer reusable perceptions, needs, actions and world interactions that
different residents can combine. Test interactions between inhabitants as
well as their responses to the player, and let complex behavior emerge from
these shared rules rather than requiring a separate script for every story.

### Time, perception and doors

- Resolve a successful player action, check for a terminal outcome, update
  perception, resolve resident actions in a stable order and refresh the
  display. Recheck sight when someone moves or a door changes. Invalid
  input and UI navigation cost no time.
- Give each observer its own evidence. A door can stop sight and muffle
  sound. A future low table could conceal a crouching burglar while leaving footsteps
  audible. Show the player what caused suspicion.
- Shift + move now provides careful movement and access to low furniture,
  and Shift + wait performs interruptible resting. See
  [Furniture movement and recovery](furniture-movement.md). Future quiet
  movement and hiding should have observable costs and benefits. Preserve
  the existing targeting modifiers when selecting those controls.
- Try one turn to bump a closed door open. Leave an ordinary passage open.
  A player can deliberately close a clear doorway. Try closing behind a
  sneaking player once clear. Keep the actor legible when standing in the
  doorway, as Malcolm suggested.

### Pacing, objects and rewards

Start by sampling a room's main situation from the following mix, then adjust
by floor, room, available space and critical route. Incidental creatures
and props can occur in several categories.

| Main situation | Trial share |
| --- | ---: |
| Quiet exploration | 30% |
| A resource, clue or interesting object | 20% |
| A neutral or avoidable resident | 20% |
| An ordinary hostile encounter | 20% |
| An unusually dangerous encounter | 10% |

These numbers are a playtest hypothesis. Budget pressure across a floor,
especially the route a player must take. Leave the first few decisions
readable. A larger floor can support several clusters of activity with quiet
space between them. A tiny landing has very little room for an encounter.

Teach players where to look. Pantries offer recovery or bait, offices hold
clues, guardrooms suggest equipment, laboratories suggest magical supplies
and formal rooms contain portable valuables. The ten-slot pack makes taking
a meal home compete with keeping a useful scroll. Make the full-pack case
at the amulet obvious and recoverable.

Keep deterministic combat initially. Compare time to defeat, expected
retaliation, equipment breakpoints, recovery and experience together.
Try one-time experience for discoveries, important thefts and reaching
objectives. Record the identity of the achievement so dropping and taking an
item repeatedly cannot pay twice. Compare successful evasion with clearing
the same floor. See the [playtest notes](playtesting.md).

## The owner and his life savings

Bob gets a few lines per run, triggered by real trouble. Give him a memory
for things he's already complained about. Three possible lines follow.

> Why are you still here? I distinctly remember asking you to leave.

> Those rats are wearing armor because of people like you.

> You drank the GOOD wine?

Preserve the summit's three-room sequence. The antechamber telegraphs the
situation, the large central room is Bob's regally furnished ritual chamber,
and the far room holds the unique amulet. Give Bob a readable routine and
a moment the player can exploit. Support a direct confrontation and a way
through that leaves him alive. An earlier secret may help. Every seed needs
a solution even if the player missed all the optional clues.

The first theft starts the escape once. Mobilize surviving staff and give
the amulet a useful power. One candidate is to reveal the nearest discovered
shortcut. Try waking a few decorations if the return needs pressure. Test
whether the player is making decisions or simply retracing hundreds of
steps. Dropping the amulet can suspend its benefit while leaving the alarm
active. The front door checks the actual amulet's identity. Victory deserves
its own screen, with room for Bob's last word.

## What counts as finished

A new player can learn the objective and controls, recognize rooms and
danger, make an informed choice between routes, reach Bob, and attempt the
escape. A run can be interrupted and resumed in another process. Two
different approaches can reach the ending. The bundled graphics support the
whole game. The [development guide](development.md) covers inspection and testing.

## Ideas to revisit after the first complete game

Keep the [original notes](archive/BRAINSTORM.md) for the details. Revisit these
when playtesting reveals a reason to pay their complexity cost.

- Try wall removal for irregular suites or additional stair pairs if repeated
  floor plans become predictable.
- Try pushable chairs, blocked doors, hidden hearths, fire and breakable
  furnishings if players want more control over pursuit.
- Consider a variable-duration action scheduler if simple sneaking costs
  prove too coarse.
- Explore shrines, offerings, rival gods and discovery through books if a
  longer progression system fits the run.
- Explore [procedural materials and floor transitions](graphics.md#future-visual-direction)
  after gameplay and balance settle; a commissioned art pack remains optional.
