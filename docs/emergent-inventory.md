# What belongs here? Emergent inventory, open space and formality

The [local furnishing engine](local-furnishing.md) uses demand, spatial preferences and a choice to stop. These ideas explore open space, formality and finishes.

Imagine two people furnishing identical apartments on the same budget. One gradually surrounds a reading chair with books, a lamp, a little table and several stacks of things awaiting attention. The other spends most of the money on one extraordinary chair and keeps the view from it clear all the way to the window.

Both have finished furnishing the room. How would our generator know?

## Let the inventory be the history of placement decisions

Instead of supplying a fixed inventory, ask **what would be worth adding here, given what is already here?**

Consider a candidate to be a particular object at a particular site, facing a particular way. Each placement changes the probability field from which we draw the next placement. A desk makes one nearby square especially attractive for a chair. Once a chair occupies that square, the desk provides little reason to add another. A bookcase might still be welcome along the wall. A second desk could make the same wall valuable for quite a different reason.

At the end we can count the objects to discover what inventory we generated. We can look around to discover what sort of place we made.

### Where demand comes from

- **Intrinsic demand** gets things started. A quiet window with good light offers an opportunity for a desk. A long, conspicuous stretch of wall practically begs for a portrait of Bob.
- **Induced demand** arises from what we have placed. An unserved writing position makes a chair useful. The chair makes a reading lamp useful. One lamp might serve two chairs.
- **Household demand** eventually gives us reasons to furnish the castle as a whole. Twelve people need somewhere to sleep. The household needs enough cooking capacity. Bob's enthusiasm for antique instruments may outrun his ability to play any of them.

A need can be satisfied in several ways. A bench can seat several diners. A window might supply ample reading light during the day. A new bookcase can make an adjoining wall attractive for more shelving, with diminishing returns. Some relationships have a definite capacity, others merely express taste.

Keep a distinction between **wanting another object** and **knowing where one would go**. A desk may provide an excellent position for a chair even after its owner has wheeled one up to it. What disappeared was the unmet need. Conversely, the household may badly need a bed even when no suitable site remains. Retain that failure for inspection.

### A small rule that travels well

Suppose a desk offers a place to work while seated. A chair can serve an accessible seated activity. Introduce a harpsichord with the same property and suddenly chairs have a reason to appear beside it. A chair at the keyboard might make an excellent seat for turning pages at a nearby music stand, if those uses can share it.

This suggests a future vocabulary of capabilities. Start with concrete relationships between the few objects we have. Generalize when a second use makes the shared rule clear. A desk that always spawns a chair, two bookcases and a lamp would put the room recipe back inside the desk.

## Empty space is something worth making

There is a difference between a place where we have yet to put anything and a place we have taken care to keep clear. Someone who likes a generous expanse of bare floor may spend considerable effort arranging furniture to achieve it.

A fireplace attracts both seating and a clear hearth. A statue wants space on the side from which it can be admired. A dining chair wants room behind it to pull it out. A staircase wants a landing generous enough for two people to pause in conversation. These preferences can overlap. The same open floor might give us a view of the statue, a place to dance and a route to the stairs.

**The shape of the emptiness matters.** Two rooms with the same number of vacant tiles can feel quite different. One offers a broad, continuous center. The other offers a maze of gaps between chairs. Connectivity alone cannot tell them apart. A one-tile path can connect every gap.

### Three ways to leave space

- Protect the clearances required for movement and use. These are hard constraints.
- Give open configurations positive value. Charge a candidate for the value lost by placing it. A sufficiently attractive addition can justify the loss.
- Eventually give the generator a way to finish a locality while useful work continues elsewhere. A finished gallery need not prevent the kitchen from acquiring its first work surface.

For a first measure of generosity, count the overlapping three-by-three patches of clear floor before and after a proposed placement. A chair against the wall usually destroys fewer such patches than a chair in the middle. An isolated vacant tile contributes nothing. This is cheap to update locally and easy to explain. It favors edges and can miss long views or narrow rooms. Compare equal-density maps before trusting it.

Here, a passable chair still occupies space. A rug may leave a dance floor entirely usable. What counts as clear depends on what someone hopes to do there.

A preference for openness can belong to a person, a household, an activity or an architectural feature. Wealth and appetite for clutter can vary independently. Bob may love extravagance yet insist that nothing interrupt the view of Bob.

### Knowing when to stop

A fixed budget lets us study arrangement separately from quantity. Rewarding openness under that budget can shift furniture elsewhere but cannot reduce the total amount. A single global stop competing with every legal placement on the floor grows relatively weaker as the building grows. Local STOP lets each room finish on its own.

The placement review favored functional clearance, a soft circulation preference and hard connectivity checks. Counting clear patches remains an idea for exploring architectural generosity.

Avoid permanently stamping empty tiles at random. Preserve a valuable configuration while allowing a later opportunity to change the balance. An open center, peripheral seating and a few instruments might make us think *ballroom* without anyone having ordered one.

## Which way does formality flow?

The three familiar room attributes need not have the same origin.

| Attribute | Possible source |
| --- | --- |
| Access | Read connectivity, through routes and seclusion from the graph. Social permission may require additional information. |
| Function | Observe the activities supported by furnishings and usable space. Several activities may coexist. |
| Formality | Assign it from the architecture, infer it from the contents, or let the two influence one another. |

### From the room to the objects

Place a table because someone needs a surface. Choose its execution from the room's assigned formality. The same table might be a rough slab on trestles, a sturdy piece of everyday carpentry or a finely carved mahogany masterpiece.

This is a good first choice when the variants share geometry and behavior. It gives a suite visual continuity and lets us test many treatments on one layout. If a grand table seats twelve or alters the value of a burglary, those differences must be known when they become relevant. An oversized table needs its footprint at placement time.

### From the objects to the room

Give particular furnishings a level of formality. Favor companions at the same or adjacent levels and discourage larger gaps. As objects accumulate, their distribution describes the room so far. The first grand writing desk might attract fine cabinetry, while a plain workbench makes utilitarian storage more likely.

Preserve the distribution long enough to see disagreement. A gilded throne in a room full of kitchen stools is an interesting observation. Averaging everything into a moderately respectable chair loses the joke. Also beware of allowing six matching stools to outvote the banquet table that explains their presence.

This model offers local character and accidental contrasts. It also gives the earliest draw considerable power. Try changing which object arrives first.

### A hybrid worth testing

Architecture can offer a weak initial expectation. Distinctive possessions can revise it. Ordinary objects with interchangeable variants can take their cue from the result. A room with little evidence can lean on its surroundings.

Keep independent evidence separate from choices made to match it. If we select six gilt chairs because of one grand desk, counting all six as independent evidence of grandeur would make our first guess almost impossible to dislodge.

For a particularly revealing test, hold geometry and furniture positions fixed. Replace a single plain writing desk with an extravagant one. What else should change? Its chair? The carpet? The wall treatment? The finish of the room across an open arch? Where we want the effect to stop tells us which relationships deserve rules.

## Finish the room after seeing what it became

Inspect supported activities, degree of formality, distribution of open space and neighboring finishes before choosing floors and walls. A cooking area might favor washable tile. A grand one might get brilliantly patterned encaustic tile while a service area gets plain quarry tile. Both express the same practical concern. A reading corner might acquire a rug without changing the flooring of the entire hall.

A mixed room can keep its ambiguity. Let materials pass through open arches where that looks convincing and change at thresholds where use changes. Aim for jewel colors, playful exaggeration and aristocratic exuberance. Formality needn't drain the color out of Bob's home.

If materials later affect footsteps, light or warmth, let inhabitants respond to those actual properties. A burglar may learn more from the strip of exposed marble between two carpets than from any name we could give the room.

