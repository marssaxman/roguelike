# Let the household furnish the tower

Design direction for Tower of Bob. This records the original affinity investigation. The [consolidated local mechanism](local-furnishing.md) now implements its selected results. The existing playable generator remains the baseline for future production integration.

## The wager

A player walks through a door, sees shelves of books, two armchairs by the fire and a half-eaten sandwich, and thinks "Someone's been spending a lot of time in the library." The generator never had to know what a library was.

Keep the three story roles in the Lair of Bob. Elsewhere, let the building suggest where things belong, let the things already there influence what comes next, and let the player decide what to call the result. A single activity can spill across a doorway. Several activities can share a room. No room needs to acquire a single dominant purpose.

The same principle could eventually guide inhabitants. A scholar wants a book, a comfortable seat and enough light. A cat wants the seat because it is warm. The scholar's opinion of the cat may depend on whether any other seat is available.

## What survives from the planner

Keep the seeded tower geometry, room identities, openings, landings, graph analysis, landmarks that follow from the architecture, and the ability to explain a weighted draw. Keep public approaches clear. A protected route through a room leaves the rest of the room available for use.

Separate observations from decisions. A dead end is observable. Privacy is a reasonable inference. A rule excluding visitors is a household decision. None of these requires a bedroom label.

The current planner can supply useful algorithms even where its outputs already incorporate recipes. In particular, calling the existing planner and then erasing recipe IDs can leak recipe choices through gathering centers, routes, rank and access. Start the experiment from the measured floor. Introduce formality gradually as a preference for finishes and arrangements.

## Original first experiment

Can identical inventories produce different, intelligible arrangements on different plans? Compare two runs on the same floor with the same offerings. Both respect geometry and architectural preferences. Only one uses relationships between furnishings.

Use two families of everyday activity so it is possible to see whether things actually cluster. Include an object useful to both. A possible test inventory follows. Quantities are experimental inputs, independent of room count or identity.

| Offering | Count | Architectural preference | Influences worth trying |
| --- | ---: | --- | --- |
| Cooking range | 1 | Wall with working space | Preparation surfaces nearby |
| Worktable | 1 | Space to stand beside it | Strong preference for a range |
| Cupboard | 2 | Usable wall | Worktable or range, even through a door |
| Bookcase | 3 | Quiet wall | Desk, modest attraction to other bookcases |
| Desk | 1 | Low traffic | Books, distance from cooking |
| Chair | 3 | Outside a through lane | Directly beside a desk or table |

The fixed inventory controls the comparison. It also limits what the experiment can prove. We are testing where things go. Whether the household should own three bookcases is a later question.

### One possible algorithm

1. Make a reproducible order of offerings. Start with the range and desk in either order, then shuffle the remainder. Use the same order in both runs. This lets the first few objects establish competing centers without choosing rooms for them.
2. For each offering, enumerate legal placements in stable order. Start with one-cell symbols and cardinal working faces. Keep occupied cells distinct, preserve through routes, and check that earlier working faces remain reachable. A working square can serve more than one fixture. A chair may need to be passable in this abstraction.
3. Give each legal site a positive architectural weight. For the affinity run, multiply by the applicable proximity factors. Sample once from the weighted candidates. If there are no legal sites, record the omission and continue.
4. Show the result with all room names hidden. Let the developer inspect the factors responsible for a placement, along with at least one plausible alternative.

Start with a sparse directed table. For instance, a cupboard might favor a worktable by a factor of 6, and a bookcase might favor a range by a factor of 0.2. Unspecified relationships have multiplier 1. For each influencing kind, take only its strongest nearby instance. Apply the multiplier raised to a proximity exponent, initially 1 for adjacency within a room, 0.6 elsewhere in the same room, 0.35 through a passage, 0.2 through a door and 0 otherwise. These numbers are tuning guesses. A wall alone should give no direct access bonus.

A candidate consults its own preferences toward things already present. If both orders should work, specify both directions. Reverse the placement order occasionally during evaluation. Strong dependence on order tells us where to try a second pass that relocates a few objects.

Sampling across sites gives large rooms more chances. Count a site once if several equivalent facings work. Watch for the largest room swallowing every activity before adding any size correction.

## What would convince us?

Look at paired maps before revealing which is which. Can we guess where somebody would work, find provisions or sit down with a book? Can we point to an arrangement that made us smile? Has the burglar acquired a tempting reason to leave the obvious path?

Keep memorable seeds, including failures. Compare walking distances between work surfaces and ranges, between desks and shelves, and between cooking and books. Report omitted furnishings alongside distances so a run cannot look better by failing to fit awkward pieces. Inspect cramped rooms, open halls and floors with many doors. A beautiful average can conceal a very monotonous castle.

## If it works

- Vary quantities and let an unmet activity make a new offering more likely. A desk without seating makes a chair desirable. An abundance of chairs reduces that pressure. Allow the generator to stop.
- Introduce composite arrangements when geometry demands coordination. A long table with reachable seats is a useful reusable unit. It need not imply a banquet hall.
- Let a wing share a vivid palette through open passages, with more freedom to change finishes across a door. Bob's taste runs to colorful aristocratic grandeur and playful exaggeration.
- Try one interaction in play. A burglar moves a source of food. A hungry creature that can detect it changes destination. Give the player a chance to exploit the newly vacant space.

Furniture placement can know the entire building. Inhabitants should act on what they can perceive or remember, pay travel costs and persist long enough to finish a task. Share concepts where useful. Wait for evidence before sharing an engine.
