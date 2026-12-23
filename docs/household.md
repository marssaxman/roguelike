# A household worth burgling

The first peaceful production residents and their motivation model are described
in [Living household](living-household.md). The proposal below remains the
longer-term burglary and household design.

*Proposed first playable household for Tower of Bob. Companion to [game design](design.md), [emergence](emergence.md) and [activities and furnishings](activity-furnishing.md). The counts and prices below are playtest choices. This is a scope proposal, not a backlog of prerequisites.*

You’re halfway down the tower with Bob’s life savings in your pack. You left a silver serving tray near the kitchen on the way up. The guard who used to stand outside has gone in for supper. The door is open. Do you shut it, fetch the tray and risk meeting the guard on the way back? What are you going to put down?

**That decision is the first milestone.** If you and Malcolm can have an interesting argument about what to do, play another seed before adding more possessions.

## Keep Malcolm’s game intact

Keep the ten stories, the return journey, Bob’s objections and the existing victory check. The prototype’s Amulet of Yendor represents Bob’s life savings. Carry it out through the front door to win. This leaves Malcolm free to decide what Bob’s finances actually consist of. Optional loot can never substitute for the objective.

A successful escape with nothing extra is a full victory worth zero bonus points. A player who wants more can take risks on either leg of the trip. Leave the player free to drop valuables, remember promising rooms and recover a cache on the descent.

## Start in one working part of the castle

Try one occupied neighborhood on a lower floor of a playable tower. Keep the rest of the game available. Use a known seed or a small test fixture for the first pass. A player should be able to watch from cover, see at least one change of routine and act on it within a handful of turns.

Give the neighborhood a cook, a guard, a door the player can operate, a food source, a place to eat, a visible prize and a reason to pass by again. Use existing stairs, openings and furniture where they serve these purposes. Avoid requiring the whole tower to simulate a day’s work before the kitchen is fun.

### First encounter

1. The guard alternates between two recognizable posts. The cook carries a ration from the pantry to a serving position near a table. They go about this even if the player waits outside.
2. Hunger eventually draws the guard to available food. When the guard eats, the ration disappears and the guard returns to duty. The cook can replenish the serving position when supplies permit.
3. The player can take the ration, put it somewhere else, or exploit the guard’s absence. A guard already walking toward missing food checks the destination and chooses again. If the meal is gone, duty remains available.
4. The player can close the door to interrupt sight. A guard who saw the burglar goes to the last observed position. Someone on the far side of a closed door gets no fresh sighting through it.
5. Put a modest prize on the easy route and a better one where reaching it costs exposure or time. Make the choice legible before the player commits.

Use an ordinary ration for deliveries. Let the player drop the prize cheese as a second food source. A guard who eats it has just cost the burglar 25 points. Add a cooking step at the range if the cook needs a more interesting absence. The whole thing can run on the active floor, with changes preserved when the player leaves. No scheduled turkeys, crockery economy or off-screen workforce required.

## A small vocabulary of motivations

A **motivation** belongs to an inhabitant. An **activity** is what they choose to do about it. An **opportunity** is a usable place or object that makes the activity possible. A hungry guard and a cook on duty may seek the same ration for different reasons.

| Motivation | First useful choices | What a burglar can learn or change |
| --- | --- | --- |
| Hunger | Pick up an accessible ration, or eat a meal at a table | Move the food or wait for a post to be vacated |
| Duty | Patrol between posts, or fetch and deliver food | Learn which journeys repeat and when a room empties |
| Suspicion | Investigate a witnessed disturbance or search the last place an intruder was seen | Break sight, change direction or lead a search away |
| Safety | Retreat from a visible threat toward a guard or behind a door | Intercept a witness or let them escape at a cost |
| Fatigue | Doze in a chair or sleep in a bed | Exploit a longer quiet interval or risk waking someone |
| Boredom | Read a book or seek the company of another idle resident | Predict where people gather and when a passage clears |

**Implement hunger, duty and visual suspicion first.** Safety is the next addition if being seen by the cook has no interesting consequence. Fatigue and boredom can wait for playtests to show that routines need more variation. A motivation can be a simple state or a timer. There is no requirement for six continuously simulated meters.

### Two jobs and a couple of later variations

- **Guard.** Patrol or stand watch. Respond to a visible intruder, search briefly after losing sight and return to a post. Let a strong competing need occasionally interrupt a quiet shift.
- **Cook.** Keep a serving position supplied, fetch provisions and eat when hungry. Start with one delivery at a time. If supplies run out, return to work or idle without retrying every turn.
- **Clerk, later.** Alternate between a bookcase and a usable desk. Losing a book or seat can change the next destination. This tests the same machinery outside the kitchen.
- **Bob, eventually.** Preserve his special role at the summit. Borrow ordinary needs where they make him funnier or more interesting to evade. Leave his biography and particular enthusiasms open for Malcolm.

A post can simply be a spot with a useful view. A goal can be another inhabitant. Neither requires a new furnishing.

## From an opportunity to a decision

Start with the simplest rule that produces a readable interruption. Choose the strongest applicable motivation, pursue a reachable opportunity, spend a visible turn using it, then reassess. Give an ongoing task enough persistence to finish. Immediate danger can interrupt it. If a destination disappears or becomes unavailable, reconsider without spending the next hundred turns walking into a cupboard.

A door is the first piece of household equipment worth getting right. Opening or closing one costs a turn. A closed door blocks sight. Give residents a deliberate way to open ordinary doors they can use. Keep sight, memory and movement distinct. Closing a door should buy time without erasing what someone just saw. Leave sound propagation and locks for later.

Make changes of intent visible through short messages or activity indicators. “The guard eyes the cheese.” “The cook finds the tray empty.” Show enough to support a plan. Keep unseen events private unless the player could hear them.

### Shared availability fields, when useful

The room planner supplies intended activities. The finished world supplies actual opportunities. A table with three accessible chairs affords three places to sit. An empty plate affords no meal. A chair shared by two tables seats one person at a time.

For a few residents, direct path queries may suffice. If many share a goal, seed a multi-source distance field at usable interaction positions. For a need, a possible value at tile x is the best source quality minus travel cost to that source. A resident chooses the motivation locally and follows the corresponding field toward an improving value. Fixed furniture changes rarely. Food, occupancy and door state can change during a turn.

A global field can leak knowledge. Decide what an inhabitant knows before using it. A guard may know the route to the pantry and expect supper at the usual table. A ration hidden behind a closed door should not summon the guard by magic. For the first trial, use familiar destinations and visible loose food. Search from remembered sightings. Save smell, gossip, reservations and blended motivations for a demonstrated need.

## The furnishing catalog

The [local furnishing engine](local-furnishing.md) implements six physical kinds. Use those as a vocabulary for the first household and introduce only a bed and hearth when the corresponding behavior earns its place. A lab placement becomes gameplay infrastructure when an actor can actually use it.

| Kind | Variants or contexts | Opportunities and contents |
| --- | --- | --- |
| Cupboard | Pantry, linen press, locked-looking cabinet | Retrieve provisions, store dishes, conceal a purse |
| Table | Narrow preparation counter, small supper table, long banquet table | Work, serve, eat, display a tray or candlestick |
| Chair | Stool, plain chair, upholstered chair | Sit, eat, write, rest. A chair can serve several purposes |
| Range | Kitchen stove, grand tiled range | Prepare food, eventually warm oneself. A place to find copperware |
| Bookcase | Short bookstand, long wall of books | Retrieve a book, read, find a valuable manuscript |
| Desk | Plain writing table, carved bureau | Write from a usable seat, store a ring or a purse |
| Bed, later | Narrow cot, extravagant bedstead | Sleep, leave jewelry nearby |
| Hearth, later | Modest fireplace, enormous carved mantel | Warm oneself, gather, display a clock or candlesticks |

Use simple labels or, eventually, the room painting pass for variations that share geometry and behavior. Treat a rug as a floor finish. Let ordinary and extravagant rooms use the same mechanics. A servants’ table can be longer than Bob’s.

### First activity–furnishing relationships

These are reasons to favor things, not room checklists. A single object can support several rows.

| Activity | Strong reasons to furnish | Useful companions | What we can measure afterward |
| --- | --- | --- | --- |
| Preparing food | Range, worktable | Cupboard | Reachable work positions and distance to provisions |
| Serving and eating | Table, chairs | Cupboard, nearby preparation | Actual seats and food currently available, counted separately |
| Reading | Bookcase | Chair, desk | Accessible books and places to sit |
| Writing | Desk | Chair, bookcase | Desk with an available working seat |
| Resting | Chair, later bed | Later hearth | Available rest positions in quiet places |
| Keeping watch | Clear approach and sightline | Door, optional stool | What can be seen from a reachable post |

Reading and writing can make rooms and loot placements recognizable before a clerk exists. Avoid generating furniture solely to give every motivation a row. Investigation depends on events, and watchfulness may be best served by leaving a space empty.

## Things worth putting in the pack

Keep the existing ten-item inventory as the first constraint. One portable object uses one slot, including the amulet. A large gold candlestick and a brooch therefore compete on value alone. The harder decision is whether either is worth giving up a ration, useful equipment or the time it takes to steal it. Try that before introducing weight, bulk or inventory puzzles.

Use eight recognizable pickups. The numbers are provisional score units and can live on the item definition. Each row needs only a name, value, a readable symbol and a plausible source. A functional variant can reuse an existing action.

| Possession | Value | Likely location | Other use or character |
| --- | ---: | --- | --- |
| Silver spoon | 10 | Serving table or cupboard | Common enough to abandon without regret |
| Prize cheese | 25 | Pantry or supper table | Uses the ration action. Eating it forfeits the points |
| Brass candlestick | 35 | Desk or serving table | A removable piece of the room’s decoration |
| Embroidered purse | 50 | Desk or cupboard | A single scored object, no currency system |
| Pearl brooch | 75 | Guest apartments or bedside | An attractive early find |
| Silver serving tray | 100 | Near the cook’s route | A reason to double back |
| Illuminated manuscript | 150 | Bookcase or desk | Could later satisfy a reader as well as a burglar |
| Golden candlestick | 200 | Formal table or private study | Same object family as the brass one, much harder to leave behind |

Use the spoon, cheese, brooch and tray for the first encounter. The other four broaden the tower once pickup and scoring work. If a crude placeholder glyph and a name communicate the choice, the artwork can wait.

Portable decoration is the simplest overlap between furnishing and loot. A candlestick on a desk can be represented by a fixture interaction or a pickup at a reachable adjacent tile. Use whichever existing mechanism is easiest. Taking it removes that same item from the world. Avoid requiring stacked entities, movable desks or a general container interface. A candlestick need not illuminate anything yet.

### Distribution and scoring

- Stock a few plausible places per occupied neighborhood. Allow empty cupboards. Put something tempting off the direct stairs route early enough to teach exploration.
- Let wealth and formality bias the value distribution. Keep an occasional excellent find downstairs and cheap household effects upstairs. Otherwise the player learns to ignore the lower floors.
- Give the player a way to see value before exchanging items. Make the current haul visible in inventory. Keep ordinary starting gear, weapons and supplies at zero bonus unless explicitly designated as loot.
- Score the sum of loot still carried on a successful exit. No points for first pickup. Dropping, recovering or repeatedly inspecting an item cannot generate points. Keep the amulet outside the monetary total.
- A full pack at the summit must allow the player to drop something and retry. Preserve caches and missing items across floor changes and saves. Verify that a failed pickup leaves the object available.
- Let an ordinary run present more worthwhile loot than the pack can hold. If nobody ever gives anything up, inspect the number and placement of choices before adding inventory mechanics.

> **You have successfully burglarized Bob.**
>
> Bob’s life savings recovered. By you.\
> Additional proceeds — 175\
> Bob has asked you not to come back.

## When to stop building and play

| Pass | Deliverable | Question for the next playtest |
| --- | --- | --- |
| 1. Temptation | Four pickups, value display, exit score and persistent drops using the existing round trip | Did you leave something behind on purpose? |
| 2. Opportunity | One working door, one patrolling guard, sight and a short search | Could you predict an opening and exploit it? |
| 3. Interference | One cook, a pantry ration, a serving position and a hungry guard | Could you change somebody’s route by changing the world? |
| 4. Variety | Spread successful arrangements across several seeds and add the remaining loot | Did another castle suggest a different plan? |

Play after each pass. Use the same seed twice, once heading straight for the objective and once trying to come home rich. Compare the route, the moment of greatest risk and what Malcolm remembers afterward. Ask what he *wanted* to try and couldn’t.

If the player can spot a prize, infer who might interrupt, manipulate a door or meal, and reconsider the prize on the way out, **stop expanding the catalog and play the game**. A funny failure caused by understandable rules counts as progress. If the best strategy is always to fight everyone or wait indefinitely, address that before adding an astrologer.

High scores, item appraisal, ownership and sentimental value, household-wide alarms, cleaning up abandoned loot, pets, elaborate cooking, full schedules and Bob’s private museum can all wait. Promote one when it creates a choice the current game is missing.
