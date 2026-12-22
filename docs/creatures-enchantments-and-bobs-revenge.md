# Creatures, enchantments and Bob’s revenge

*Tower of Bob · Long-term design notes · Companion to [Inhabitants and motivations](inhabitants-and-motivations.md)*

On the way up, you pass a pair of magnificent silver candelabras. You take
one. The other would put you over your weight allowance, and you've still got
six floors to go.

On the way down, the other one comes looking for you.

## The pleasure of coming back down

By the time you steal Bob's life savings, you've learned a great deal about
his house. You know where the back stairs come out, which guard can be
persuaded to leave his post, and how to slip through the dark end of the
gallery without being seen. You've probably made a few changes of your own.

Then Bob discovers what you've done.

We want his response to make that hard-won knowledge interesting a second
time. The dark end of the gallery is still there. The guard still needs light
to see you. The trouble is that a determined little pool of light is now
following you down the hall.

There are two ideas here that we can explore independently.

- Declare what a creature wants and what it can do. A rat should be cheap to
  describe, and an enchanted broom cheaper still.
- Let magic confer those same characteristics on things already in the world.
  Bob's taste in interior decoration can then have a considerable bearing on
  the difficulty of getting out of his house.

## How much mind does a broom need?

A common decision process can serve inhabitants with very different inner
lives. Give each individual just the motives it has, the means at its disposal
and the senses through which it discovers opportunities. Some of these sets
may be empty.

| Inhabitant | What concerns it | What it can do about it |
| --- | --- | --- |
| Rat | Hunger, danger, a safe nest | Follow smells, scurry, gnaw, squeeze under furniture |
| Cook | Hunger, fatigue, dinner for twelve | Eat, rest, prepare food, ask for help, wield a skillet |
| Ghost | An unfinished affair, the arrangement of the west parlor in 1732 | Drift through walls, speak, frighten people |
| Animated armor | Keep unauthorized visitors out of the cellar | Observe, challenge, interpose itself, strike |
| Enchanted broom | Dirt | Find it, go there, sweep |

An absent motivation is different from a satisfied one. A well-fed rat has
hunger that will return. A ghost has no hunger to accumulate. A suit of armor
can spend a hundred years at its post without developing a recreational
interest in the library.

Ability is a separate question. Give the rat curiosity and it might investigate
a book. It still can't read. A literate ghost might be perfectly capable of
reading the page on display and quite unable to turn it.

### Where behavior comes from

An action becomes a candidate when something the actor cares about meets
something the actor knows how to do in circumstances that permit it. The
existing idea of scoring anticipated benefits against costs still applies
after that point.

Consider a book lying in the hall.

| Observer | Candidate action | Why |
| --- | --- | --- |
| Librarian | Carry it back to the library | A volume is out of place |
| Rat | Gnaw the pages | The nest needs lining |
| Burglar | Pocket it | The cover is studded with rubies |
| Ghost | Ask someone to turn the page | It's getting to the good bit |
| Broom | Sweep around it | There's dust underneath the edges |

The book supplies facts about itself. The actor supplies purposes and
capabilities. Shared interaction rules decide whether this actor can do this
particular thing with this particular book. A book chained to a lectern
changes several answers at once.

The authoring goal is to combine a small vocabulary of working parts. We
still have to teach the game what it means to gnaw, sweep or ask for help.
Once those actions work, a new species, occupation or spell should be able
to make use of them without adding a branch to the decision algorithm.

### A sketch of the declarations

The examples below illustrate the information we might want to express.
The file format and runtime representation are open questions.

```yaml
rat:
  senses: [sight, smell]
  motives: [hunger, safety, nesting]
  abilities: [scurry, gnaw, eat, squeeze]
  diet: [grain, fruit, meat, cheese]

ghost:
  senses: [sight, hearing]
  motives: [unfinished_business]
  abilities: [drift, pass_through_walls, speak, frighten]

silver_candelabrum:
  properties: [portable, silver, valuable, light_source]
```

Different sources can contribute characteristics for different lengths of
time. A body provides senses and physical limits. An occupation adds duties.
A personal interest might give Edith a desire to read even when she isn't
bored. Equipment supplies means. A witnessed theft creates a concern about a
particular thief or a particular missing pie.

For implementation, a short list of active motives is an appealing conceptual
model. A small fixed array with a mask could work just as well. Keep that
choice separate from how we describe a creature.

## Enchantment as a change to an existing thing

Suppose Bob knows a spell called *Pursuing Light*.

```yaml
pursuing_light:
  applies_to: [light_source]
  grants:
    senses: [sight]
    abilities: [walk]
    motives:
      - illuminate:
          subject: designated_intruder
```

The spell gives the candelabrum legs, figuratively or otherwise. It already
provides light. Its new purpose is to keep a particular subject illuminated.
That distinction matters. If you're standing in a brightly lit ballroom, it
may be quite content to stand in the doorway. Step into a shadow and it comes
trotting after you.

The interesting part is how little else has to change.

- It still occupies space, casts light, weighs something and belongs to Bob.
- The guard still has to see you. The light improves his chances without
  telling him who you are or what you've done.
- The burglar can still pick it up, provided there's room to carry it.
- If you put it down again while the spell lasts, it can resume its work.
- When the enchantment ends, the same piece of silver stands wherever it
  wound up. It's still worth stealing.

That suggests a useful rule for the prototype. **Keep the identity of the
object throughout.** Adding behavior shouldn't replace a furnishing with a
monster and later require us to reconstruct the furnishing.

### Questions to settle by playing

**How does it find you?** Start with sight and a last known position. Bob
can designate the subject of a spell without continuously supplying that
subject's coordinates. Breaking contact at a corner should buy the player
something. A magically unerring pursuer would be a different, much more
dangerous spell.

**What happens when you pick it up?** A promising first rule is that being
carried prevents independent movement. The light still shines while carried
openly. You've caught the damned thing and are now illuminating yourself.
Whether a sack can contain the light is a question about sacks.

**What happens when you snuff it out?** Let the light source go dark. If the
candelabrum has no means of relighting itself, its instructions have become
impossible to carry out. A later experiment could give it a reason to seek
a lit candle or the assistance of a passing servant.

**What happens to an object you stole on the way up?** Decide which objects a
spell can reach. One especially legible first experiment would affect only
exposed objects in a room. That gives the player a chance to understand the
spell's reach before we entertain the possibility of an angry inventory.

**What survives disenchantment?** Remove what the spell supplied. If the
recipient could already walk, it should still be able to walk. Leave moved
objects, open doors, spilled wax and eyewitness accounts alone. Overlapping
spells can wait until we have a good reason to try them.

## Bob loses his temper

The theft creates a new problem for Bob. If he wants his money back, he
might enchant the valuables themselves. If he wants the burglar caught, he
might mobilize the household. If he fears for his life, he might order every
guard in the building to come upstairs, clearing the escape route in the
process.

Eventually Bob might choose among these responses using the same machinery
as everybody else. A single, plainly signaled spell at the moment of defeat
is enough to test the descent.

### The house has been telling you about Bob all along

A tower-wide preference could influence both what Bob buys and what he does
in a crisis. This would let players form a theory about him before meeting him.

| The Bob we're imagining | Evidence on the ascent | A possible act of revenge |
| --- | --- | --- |
| Ostentatious | Acres of polished silver and elaborate lighting | Sends his candelabras out to expose you |
| Paranoid | Portraits facing doorways, armored sentries, locks everywhere | Gives his portraits voices and orders them to raise the alarm |
| Scholarly | Laboratories, specimen cabinets, suspiciously sturdy cages | Releases unfinished experiments |
| Miserly | Locked strongboxes, account books, meticulous inventories | Calls his possessions home |
| Vindictive | An impressive collection of curses and a long list of grievances | Curses the burglar personally |
| Cowardly | Private escape routes and an excessive personal escort | Recalls the guards to defend him |

These are possible correlations. Leave room for the player to be wrong.
A house full of portraits might just mean Bob thinks he's very handsome.

### A few instructions Bob might regret giving

| Recipient | Instruction | How it might go wrong for Bob |
| --- | --- | --- |
| Chairs | Obstruct the burglar's passage | The guards are coming through the same door |
| Carpets | Roll up anyone running across you | A pursuing swordsman is running too |
| Portraits | Shout when you see the thief | The shouting gives away which rooms are watched |
| Chests | Recover stolen valuables | The burglar can follow a laden chest back to the treasury |
| Armor | Defend the cellar entrance | The burglar wants to leave the cellar |
| Brooms | Sweep the intruder out of the building | This is also the intruder's objective |

The more literal the instruction, the more fun it may be to cooperate with
it. We should resist the temptation to correct every outcome that inconveniences
Bob. An exploitable mistake is especially satisfying when the player could
have predicted it.

### Keep the escape playable

The return trip should reward preparation and improvisation. Preserve the
consequences of the ascent wherever practical. A chair dragged upstairs is
upstairs. A stolen candelabrum leaves an empty stand. A guard who went looking
for a disturbance has a reason to be away from his post.

Give an unfamiliar enchantment a readable first move. Silver feet scrape the
floor. A portrait clears its throat. The end of a carpet curls. Give the
player a chance to act on the clue before the consequence lands.

An extravagant floor could contain dozens of eligible objects. Before
animating all of them, try a single room and watch what happens in doorways.
A jam that inconveniences both sides can be funny. A sealed staircase with
no way to proceed ends the joke. Check that the player can still make progress
without having to kill an entire dining suite.

## The smallest useful experiments

These belong after the current Household Lab work. They can be tried
separately, and none requires a complete ten-floor simulation.

### 1. Give a broom a job

Put two patches of dirt and an ordinary broom on one furnished floor. Cast
a spell that lets it perceive dirt, move and sweep. Watch it choose a patch,
clean both and come to rest. Make another mess. End the enchantment halfway
through the next job.

Can we explain all of this with one concern and a handful of abilities?
Does the broom stay where it was when the spell ended? Can somebody still
pick it up?

### 2. Steal the light

Use one gallery, a shadowed route, a guard, a burglar and a portable lamp.
Play the same approach with the lamp stationary and then enchanted. Try
breaking sight, taking the lamp and leaving it somewhere inconvenient.

If lighting and guard perception aren't ready, first test whether the lamp
can reach and maintain a useful position. Save the judgment about stealth
until the guard can actually benefit from the light.

### 3. Rob the same floor twice

Replay a furnished floor with the same starting conditions. On the first
ascent, leave the silver alone. On the second, steal or relocate some of it.
Trigger the same spell on both descents. Observe the paths available, who
sees the burglar, and whether the player can explain why the escapes differ.

The most telling question is what the player does on the *next ascent*.
If they pause in front of a handsome pair of silver candelabras and start
calculating whether they can afford to leave one behind, the idea is working.
