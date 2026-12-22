# Inhabitants and motivations

*Tower of Bob · Long-term design notes*

What does an archer do all day when nobody is burgling the house?

He has orders to watch the door to Bob's apartments. He's been standing for hours.
There's a perfectly good chair in the next room, but he can't see the door from
there. Eventually he goes and gets the chair.

A little later the housekeeper comes along and puts it back.

We'd like to be able to watch this happen in an empty tower. We'd also like a
burglar who has seen it happen twice to have a pretty good idea how to get
through that door.

## What we're trying to get out of this

The object of the game is still to steal Bob's life savings and get out alive.
The household gives the player something to figure out along the way. Who cares
what I'm doing? What else do they care about? Can I arrange for those interests
to coincide with mine for the next fifteen turns?

Three ambitions guide the design.

- **The household has a life of its own.** Small disturbances arise continually.
  People attend to them, sometimes causing fresh disturbances. Left alone, the
  place should generally muddle along.
- **The player can learn the rules by watching.** A cook who chases mice with a
  skillet has revealed something useful about his likely response to pie theft.
- **Escalation depends on what happens.** An archer passing in the hall might
  nod politely. Fighting that same archer across an open gallery could be a
  terrible mistake. The really spectacular battles should generally be the
  consequence of something the player set in motion.

The first Household Lab experiment asks a much smaller question. Can six people
with hunger, fatigue, boredom and loneliness make convincing use of one furnished
floor? It can assume that meals materialize at tables and that company is enough
to relieve loneliness. Everything beyond that experiment here is a hypothesis
to explore. None of it is a prerequisite for tuning the game we have today.

## Who lives here?

A magnificent private residence provides plenty of legitimate reasons for a
stranger to be walking around with somebody else's property.

| Who | What brings them here | What a burglar might learn |
| --- | --- | --- |
| Residents and long-term guests | Home, hospitality, private pursuits | Which rooms people treat as their own |
| Domestic staff | Cooking, cleaning, tending the library, looking after guests | What gets put back, by whom, and where |
| Guards | Protecting people, places and valuables | Which duties compete for their attention |
| Tradesfolk and visitors | A delivery, a repair, an appointment | When strangers are expected and what they carry |
| Pets and vermin | Warmth, food, shelter, each other | What reliably causes a commotion |
| Magical inhabitants | Employment, enchantment, captivity, prior ownership | Which peculiar rules they take very seriously |

The lower floors might see enough traffic that nobody knows everyone. Outside
Bob's bedroom, a stranger calls for some explanation. The useful distinction is
who expects whom in a particular place. Floor number is one possible influence
on that expectation.

Magic gives us considerable latitude. A skeleton might still be employed as a
gardener. A wizard might be trying to recapture an escaped experiment before
anyone discovers it. The ghost might want the furniture restored to the
arrangement of 1732. Everyone takes their circumstances seriously.

## One decision process, many inhabitants

Generate individuals by combining characteristics that can vary independently.

| Dimension | Contribution |
| --- | --- |
| Species or physical nature | Senses, movement, basic needs and physical capabilities |
| Occupation | Responsibilities, areas of interest and reasons to be somewhere |
| Skills and equipment | Available means and likely effectiveness |
| Personality | How strongly pressures develop and what risks seem worthwhile |
| Relationships | Whose wishes, property and welfare matter |
| Experience | What the individual has observed, been told or come to expect |
| Present circumstances | What needs attention now and what can be done about it |

An archer is a guard equipped and trained to use a bow. The same skill might
belong to a visiting noble. A wizard could be on security duty or employed to
entertain the children. A mouse can use the same decision process with a very
short list of things it knows how to do.

Occupations can bias the distributions from which we sample traits. Leave room
for a remarkably cowardly guard, a ferocious chambermaid and, occasionally, a
mouse with no discernible sense of self-preservation.

A trait earns its place when it affects several recognizable choices. Curiosity
might draw someone to a conversation, an unfamiliar object or a suspicious
noise. Courage affects willingness to face danger. Aggression affects willingness
to use force. Keeping those two separate permits both a brave peacemaker and a
bully who picks his fights very carefully.

## From furnished rooms to available actions

During generation, demand for activities helps determine what to put in a room.
During play, we can run that relationship in the other direction. Look at what
actually ended up in the room and ask what someone could do there. An intended
library with no books is a poor place to go looking for something to read.

An **affordance** is an opportunity for a particular actor to do something with
some part of the world. A chair affords sitting to a tired guard, moving to a
housekeeper and hiding underneath to a mouse. The same chair can support several
plans, some mutually exclusive.

| Source | Possible actions |
| --- | --- |
| Furnishing or fixture | Sit, sleep, browse, open, close, move, hide behind |
| Portable object | Take, carry, eat, equip, give, return, strike with |
| Another inhabitant | Join, avoid, follow, warn, question, ask for help, attack |
| A place or event | Watch a doorway, investigate a noise, search a last known location |

A candidate needs enough detail to evaluate its consequences. “Sit in the red
chair facing the door” and “sit in the dining room” relieve fatigue equally well.
Only one lets the guard keep watch. A skillet affords a means of striking someone.
It supplies no particular reason to do so.

### What makes an action desirable?

Start with a matrix whose rows are activities and whose columns are motivations.
Entries estimate how much an activity might relieve or aggravate each pressure.
The following signs are illustrative.

| Candidate | Hunger | Fatigue | Loneliness | Exposure to danger | Neglected duty |
| --- | --- | --- | --- | --- | --- |
| Eat alone | + | | | | |
| Eat with friends | + | | + | | |
| Sit within sight of the post | | + | | | + |
| Leave the post to sleep | | + | | | − |
| Withdraw from a threatening intruder | | | | + | − |
| Recruit a nearby guard | | | | + | + |

Positive means relief. A blank means no modeled effect. The last three rows
assume particular responsibilities and circumstances. A cook fleeing danger
may be doing exactly what the household expects of him.

A simple initial scoring rule is

    utility(candidate) =
        sum over motivations of
            current pressure × personal weight × expected relief
        − cost of getting there and doing it

Use the matrix for ordinary effects and adjust estimates when the actor,
target or circumstances matter. Expected relief can include the chance of
success. A request for help is worth more when a willing guard is within
earshot than when the nearest known guard is three rooms away.

Keep a few distinctions clear as the model develops.

- **A need has a magnitude. A concern may also have a subject.** Hunger can
  be a number. Duty to watch a particular door must retain which door. Fear
  of a particular dog should make some routes less attractive than others.
- **Utility and probability are different quantities.** Scoring estimates how
  desirable each outcome is. Choosing the highest score or sampling among
  attractive alternatives is a separate experiment. Twenty interchangeable
  chairs shouldn't give sitting twenty chances to beat eating.
- **A decision takes time to carry out.** Keep an intention while it remains
  worthwhile. Reconsider when the seat is taken, the target disappears or
  the kitchen catches fire. Compare activities over a sensible interval so
  a long activity doesn't win simply by promising more total relief.
- **An opportunity can require preparation.** Eventually the guard should be
  able to fetch a chair. First try evaluating a concrete option such as
  moving a known chair to a suitable spot. See how far that gets us before
  considering general planning.

The common machinery is the choice among opportunities. Individual actions
still need their own rules for movement, physical effects and communication.
Where practical the burglar should use those same rules, with the player
supplying the decisions.

## Obligations and the disturbances they cause

An obligation describes some condition an inhabitant cares about maintaining.
Failure to maintain it creates pressure to do something. Conscientiousness
might determine how quickly that pressure becomes intolerable.

| Inhabitant | Desired condition | Possible intervention by the player |
| --- | --- | --- |
| Guard | The entrance is under observation | Move the comfortable chair just around the corner |
| Librarian | The collection is accounted for | Leave a book conspicuously out in the hall |
| Cook | Dinner is ready and intact | Release a mouse in the pantry |
| Housekeeper | Furnishings are where they belong | Move a chair into the guard's preferred position |
| Ghost | The west parlor looks as it did in 1732 | Help put it right and see what the ghost stops doing |

The difference between a patrol and a desire to keep an entrance under
observation is that the latter admits unexpected solutions. The guard might
find a seat with a view, ask a colleague to cover, or decide the risk of a
brief absence is tolerable.

Conflicting obligations should produce occasional comedy. If the guard and
housekeeper spend the rest of their lives passing a chair back and forth,
we've learned something about the cost of moving furniture, the urgency of
tidying up, or their capacity to recognize a losing battle.

## Getting caught is a situation

Consider four encounters with the same cook.

1. You pocket Bob's candlestick. He shrugs.
2. You take the pie he spent all morning making. He reaches for the skillet.
3. You take the pie wearing bloodstained plate armor and carrying a battleaxe.
   He goes for help.
4. Same armor, same axe, same pie. Three guards are having lunch in the kitchen.
   Back to the skillet.

These are examples of outcomes we might get by varying the value of the loss,
the apparent danger and the availability of support. The interesting question
for the player is how to change one of those facts before taking the pie.

### What does a witness know?

Suppose a servant walks in while you're rifling through a desk.

> “What the hell are you doing?”

The question gives you a turn to respond. You might leave, shut the door,
finish the search, return what you took or draw a weapon. The servant may be
satisfied, become suspicious, run for help or scream loudly enough to involve
everyone nearby. A warning has gameplay value only if there's time to heed it.

Suppose the servant decides to fetch a guard.

1. **The servant saw a stranger at the desk.** Perhaps they saw a ring change
   hands. Perhaps they only saw an open drawer. These support different claims.
2. **Finding help costs time.** The servant heads for the last place they saw
   a guard. A closed door, an abandoned post or a nearby lunch party changes
   how soon help arrives. Shouting trades discretion for speed.
3. **The guard hears a report.** “Someone's stealing things in the study”
   supplies a location and a reason to investigate. It may supply no useful
   description of the suspect.
4. **The guard reaches the study.** You left ten turns ago. What evidence
   remains? Can the servant point you out? How long is it worth searching
   before the guard's own neglected post becomes a more pressing concern?

The player can intervene throughout. They might even accompany the distraught
servant in a perfectly sincere attempt to locate a guard.

Keep knowledge local. A first model might remember a subject, what happened,
where, when and how the observer knows. A report can be accurate and already
out of date. Losing sight of a fleeing burglar leaves a last known position.
An alarm can spread through the tower as people hear it, with the resulting
confusion and delay.

### A small vocabulary for communication

Try a handful of parameterized social actions. Keep their meaning separate
from the lines Malcolm writes for the characters.

| Act | Example meaning |
| --- | --- |
| Inform | A stranger entered the study |
| Inquire | Have you seen the guard? |
| Request | Please remove this person from the kitchen |
| Demand | Put the pie back |
| Offer | I'll give you this ring if you let me pass |
| Warn | There's something loose in the pantry |
| Summon | Come to the kitchen immediately |

A request names a desired action and its subject. The listener decides whether
to comply. That lets a frightened cook recruit a better fighter and a hungry
guest recruit a better cook. It also lets a guard decline to help because he
has very specific instructions about leaving this door unattended.

Start with as little as a report and a request. Bargaining, deception and
trust can wait until there's something interesting to bargain about.

### When a fight does break out

Guards share responsibilities. Equipment and skill give them different ideas
about where they'd like to stand. A swordsman wants to close the distance.
An archer wants a clear shot. A pikeman might do particularly well holding a
doorway. See how much apparent coordination follows from each choosing a
useful position while accounting for the others.

A dangerous opponent can be fun if the player understands the danger and has
ways to avoid or escape it. That's a hypothesis to test in play. The prospect
of future stealth mechanics doesn't settle how deadly archers should be in
the current game.

## How we'll know whether this works

Household Lab lets us watch a floor without a burglar, replay it from a seed,
inspect individual decisions and compare many runs. Preserve the reasons for
the decision at the time it was made. By the time we pause, the chair may
already be gone.

A useful sequence of experiments follows. Each can change what we try next.

| Experiment | What to watch for |
| --- | --- |
| Six humans, four needs | Do floor layouts affect routines? Who travels furthest? Which needs go unmet? |
| Vary personal weights | Can we recognize an individual before opening the inspector? |
| Add mice and cats | Does pursuit disrupt ordinary activity without permanently derailing it? |
| Give a guard and housekeeper one movable chair | Can we explain the resulting arrangement, including any recurring dispute? |
| Let a witness fetch a guard | Does moving the guard change how the incident unfolds? Does the search end? |
| Put a burglar in the room | Can a player form a plan, try it, understand the outcome and try something cleverer? |

Bring the player in as soon as there's a promising interaction to test.
Moving a single chair or dropping a book may be enough. We can learn whether
the burglary is fun well before we've simulated an entire household.

For a particularly useful comparison, replay the same starting situation
three times. Leave the household alone, move one object, then try to exploit
the resulting behavior. Look at the path taken, how long the disturbance
lasted and what the player could actually see. If the trick makes sense only
with the decision inspector open, the game needs better clues.

There are two clocks worth keeping in mind. A pattern may look wonderful
over ten thousand simulated turns and never occur during the dozen turns
a burglar spends crossing a room. Try starting a floor partway through an
ordinary day. Watch how many opportunities arise during a plausible visit
and how often the best strategy is to stand still and wait.

The little scene with the chair is a good test to come back to. Can the
player notice what the guard wants, do him a small favor, and rob Bob blind
while he's enjoying it?
