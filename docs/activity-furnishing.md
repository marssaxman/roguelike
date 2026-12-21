# From intended activities to a living household

*Design proposal for Tower of Bob, following [Emergence](emergence.md) and [Emergent inventory](emergent-inventory.md). It explores the connection between floor-scale intentions and room-scale furnishing.*

The local furnishing experiments are complete. See [the selected working configuration](local-furnishing.md) for the accepted room-local mechanism and independent opportunity assessment. The following is the earlier design exploration. The illustrative matrix and fixed-budget trial below document the reasoning that led to the current probabilistic generator. The level-scale investigation has now selected the immediate-adjacency exposure-weighted lottery. See the [production furnishing engine](furnishing-engine.md) for the implemented floor planner and expanded catalogue.

The generator has intentions. The inhabitants have observations.

Suppose we want a dozen people to be able to eat together near the kitchen. The floor planner finds a promising space. Once we account for the doors, the path to the stairs and the shape of the table, the room ends up seating eight. Across the passage, a perfectly serviceable little table seats another four.

The planner has learned something useful. Twelve people can eat, but they cannot all eat together. A hungry guard can use either room. Bob, who has invited eleven guests to dinner, has a problem.

No part of this requires deciding which room deserves the name “dining room.”

## Two scales of generation, one measurement pass

| Stage | Spatial representation | Decision | Output |
| --- | --- | --- | --- |
| Distribute activities | Rooms and their connections | Where would the level benefit from supporting each activity? | An intended activity vector per room |
| Furnish each room | Tiles, footprints and interaction positions | What would be worth adding here, and where would it fit? | Objects in usable spatial relationships |
| Measure the result | Actual objects, access and available positions | What can someone do here now? | Realized activity scores, capacities and destinations |

### The level distributes activities

Start with what the level needs to support. For an experiment we can supply that by hand. Eventually the household, the story and the distribution of facilities across the tower may all contribute. Preserve explicit requirements for landmarks such as Bob's lair.

Use the room graph to distribute pressure for activities. Size, exposure, seclusion and through traffic help distinguish plausible locations. Cooking encourages eating and food storage nearby. Sleeping tends to avoid noisy work. One room can support several activities, and an activity can extend across several rooms.

Distance depends on the relationship. Carrying dinner through an open passage is convenient. Carrying it through a shared wall is impossible. Noise may travel through either. Start with the connection distinctions we already have and add more only when the results warrant it.

The output for each room is a vector of independent intensities. High demand for eating need not diminish the desire to read. These numbers need not sum to one. Keep explicit capacity goals such as twelve simultaneous diners separate from relative preferences such as a strong desire for dining.

### The room distributes furnishings

Once the intended vectors and circulation constraints are established, furnish each ordinary room independently. Preserve required connections, opening approaches and usable interaction positions. The floor remains responsible for verifying the resulting routes.

**Direct furnishing affinities stop at the room boundary.** A cooking range cannot attract a worktable through a doorway. A desire to cook in one room can still encourage eating next door through the level's activity distribution. We deliberately give up some of the cross-doorway coincidences seen in the first experiment. Watch for open suites where that loss matters.

This boundary addresses a scale problem we observed with the eleven-object inventory. On seed 6, floor 9, spatial weighting raised one chair's chance of occupying a desk's working face from 1.7% to 40.8%. On seed 42, floor 1, another chair's chance rose from 0.3% to just 11.9%. The floor-wide draw let distant vacant tiles compete with a local opportunity. A room-local draw removes that source of competition, although a large ballroom can still dilute a preference.

A useful test follows. With the room, its openings, intended activities, initial placements, spaciousness and random stream held fixed, adding a distant wing should leave its furnishings unchanged. Recomputing the level's activity distribution is a separate experiment.

## A recipe is a row in a matrix

Let each row describe an activity and each column a furnishing kind. Reading across a row tells us what supports writing. Reading down a column tells us why a chair might belong here. We can author either view and derive the other.

Here is a small illustrative matrix of additive contributions. These numbers are for working through the idea, not proposed coefficients.

| Activity | Range | Worktable | Cupboard | Desk | Bookcase | Chair |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cooking | 5 | 3 | 2 | 0 | 0 | 0 |
| Eating | 0 | 3 | 1 | 0 | 0 | 4 |
| Reading | 0 | 0 | 0 | 1 | 4 | 2 |
| Writing | 0 | 1 | 1 | 4 | 2 | 2 |

For activity intensities a and matrix R, the initial demand for furnishing f is the sum of each activity's contribution.

$$
d_f = \sum_i a_i R_{if}
$$

A room with cooking 0.4, eating 0.9, reading 0.2 and writing 0 receives the following contributions.

| Range | Worktable | Cupboard | Desk | Bookcase | Chair |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2.0 | 3.9 | 1.7 | 0.2 | 0.8 | 4.0 |

The worktable scores 1.2 from cooking and 2.7 from eating. One object could serve both activities at different times. A bookcase has a modest reason to appear. Four points of chair demand do not order four chairs.

Selecting a single activity at unit intensity recovers exactly one row. This captures the furnishing preferences of a conventional recipe. Mandatory quantities, alternatives, access rules and scripted geometry require separate treatment if we still need them.

### Combining reasons to exist and reasons to go here

Start by adding positive contributions to demand. This allows a reading corner to survive in a room mostly used for eating. Use the experimental multiplicative factors to express how well a particular placement suits its surroundings. Hard constraints exclude impossible placements before sampling.

A different blending rule is worth preserving for comparison. If each entry is a positive multiplier M with neutral value one, the room can modify a furnishing's base weight b as follows.

$$
w_f = b_f \prod_i M_{if}^{a_i}
$$

Shared preferences reinforce one another. A strong aversion can suppress something another activity wants. This is a different interpretation of the matrix entries. A zero in the additive example means no contribution, while a zero multiplier could forbid the furnishing altogether.

## Let the room develop

The matrix supplies initial preferences. Each placement changes what would be useful next.

1. Consider furnishing kinds supported by the activity mixture or by an unmet local opportunity. Discard kinds with no legal placement.
2. Draw a kind according to current demand. Then draw a legal placement using architectural and spatial weights. This keeps a hundred mediocre sites from automatically giving a chair a hundred votes against a range.
3. Update the opportunities created, consumed or shared by that placement. A desk invites a chair. Once its working face is occupied, that particular opportunity disappears.
4. Repeat under a fixed occupied-tile budget for the first trial. Record unmet demand and skipped choices. Later, investigate how preserving generous open space can make a room feel finished.

This is one candidate sampler. A joint draw over kind, position and orientation is a useful alternative if we want abundance of suitable sites to affect the inventory itself.

Footprints matter to both cost and capacity. A one-tile table has at most four cardinal seating positions. A two-by-eight table has at most twenty. Walls, clearance, other furniture and actual chair placement determine how many can be used. A long bookcase consumes wall space and offers access along its front. These two furnishings make useful first tests of geometry. Carpets can wait for the painting pass.

## Measure what happened

Keep the intended vector for diagnostics. Compute the realized vector from the world a character will encounter. Use the same activity vocabulary so the two views can be displayed side by side.

The matrix identifies relevant evidence. Simply multiplying its rows by object counts would give twenty chairs far too much credit for supporting a dinner party.

| Activity | Evidence to inspect | Useful output |
| --- | --- | --- |
| Writing | Reachable desk with a chair on its working face | Available workstations and where to sit |
| Eating | Usable seats at accessible table edges | Distinct seats and largest group at one table |
| Cooking | Reachable range and convenient preparation surface | Work positions and walking distance between them |
| Reading | Books and nearby seating, eventually illumination | Places to obtain a book and settle down |

Count shared resources carefully. In the second experiment one chair served two adjacent tables. Both tables offered a seating opportunity, but two people could not use that chair simultaneously. Likewise, a table can support food preparation in the morning and dining at noon. Whether it can do both at once is a question for the simulation.

Intention is a preference. Realization may be a count, distance or quality score. Compare like units when evaluating a shortfall. If the floor needs twelve seats, count seats. A reading intensity of 0.7 has no inherent numerical equivalent in bookcases.

### From measurement to behavior

Use realized opportunities to place inhabitants initially and to identify destinations during play. A scholar can choose among places to write according to availability, travel cost, quiet and personal preference. Navigation needs the actual interaction position. A room score helps narrow the search.

If the burglar steals the chair from Bob's desk, the original intention survives in the generation record. Reassessing the available workstations may send Bob downstairs to conduct his correspondence in the servants' quarters. Whether Bob knows about the theft before walking to his desk is a separate question about perception and memory.

Preserve ordinary discrepancies. They give the household character and the player opportunities. If a truly essential facility is missing, report the shortfall explicitly. A later experiment could redistribute unmet demand through the graph. Avoid automatically repairing every eccentricity.

### Finishes and identity

The painting pass can inspect realized use when choosing floor materials, wall treatments and rugs. Keep formality independent of capacity. The servants may have the longest table in the castle, while Bob takes breakfast at a tiny mahogany masterpiece.

A room name remains optional. Two observers can disagree about whether a space is a study or a breakfast room while agreeing exactly where to sit down with a book.

## Original sequence of experiments

1. **Geometry first.** With a supplied inventory, test variable-size tables and bookcases. Verify that occupancy, access and capacity agree with the map.
2. **One room at a time.** Supply activity vectors by hand. Compare single rows and mixtures on the same geometry and budget. Inspect the inventory that emerges, especially shared furnishings and activities that fail to find support.
3. **Measure independently.** Hide the intended vector from the evaluator. Move a chair off a working face, remove it, then restore it. Check that the measured opportunity changes and returns without rerunning generation.
4. **Connect rooms.** Generate intended vectors on the room graph. Compare adjacent activities, circulation and surprises with the earlier floor-wide experiments. Inspect broad openings where a room boundary may be too strong.

Tower Lab now displays intended and realized activities for the inspected room. It could eventually show them as separate floor-wide overlays. Select a room to see which objects support the assessment, then step back through placement history to see how it got that way.

The most interesting result may be a space that works beautifully for an activity we barely encouraged. Keep the seed.
