# Tower of Bob — project handoff

*December 2026 · Playable furnished castle*

Mars and Malcolm are making a turn-based roguelike about burglarizing Bob's magnificent ten-story castle, stealing his life savings and getting back out. The original game already has a playable round trip. Keep Malcolm's jokes, Bob's objections and the pleasure of getting away with something. The Amulet of Yendor currently stands in for the life savings. Malcolm gets a say in what Bob's finances actually consist of.

**Play the furnished castle.** Look for rooms that make you want to stop, residents whose habits you can exploit and opportunities to make the way back down interesting. New Game builds all ten floors. The player can clamber over furniture, operate doors, provoke inhabitants and hear a warning travel through the household.

The [furnishing engine](furnishing-engine.md), [living household](living-household.md) and [Witness](witness.md) describe the current rules. [Design horizons](design-horizons.md) collects ideas for future play. The [household proposal](household.md) gives the burglar a reason to return to the kitchen.

## The agreement between the floor and the room

| Stage | Input | Output |
| --- | --- | --- |
| Floor planner | Measured architecture and room connections | Eight activity intensities for each room |
| Local generator | Room geometry, architectural constraints, eight intensities and a room-local seed | Final physical objects, assembly membership and a stopping decision |
| Independent evaluator | Finished geometry and accessible furnishings | Usable opportunities, capacities and provisional activity scores |
| Inhabitants | Actual opportunities, changing resources, personal motivations and knowledge | Choices a burglar can observe and interfere with |

The eight intensities sum to .03 times the room area. A strong desire for dining says nothing precise about how many diners to seat. Keep explicit population requirements separate. A descriptive room name can come after observation. Preserve deliberate story requirements such as Bob's lair.

Direct furniture affinities end at the room boundary. A kitchen can encourage dining across a door through the floor planner. A range cannot pull a worktable through that door during local placement. Given identical local inputs, furnishing a distant room first should make no difference here.

## Inspect a room

This [Tower Lab](tower-lab.md) example exercises a narrow dining room that once acquired one enormous bare table.

```sh
venv/bin/python tower_lab.py --scenario narrow --inventory-seed 29 --activities 0 1 0 0
```

- Draw the next offering or STOP from activity demand, outstanding needs, repetition and available space. Retry infeasible offerings without committing demand. Select size and placement using a lazy catalogue, reverse exclusion indices and bounded local influence fields.
- Dining sets and writing stations are transactional acquisitions. Their tables, desks and chairs remain ordinary individual objects.
- Preserve ordinary cardinal access to every unoccupied floor tile through every required opening approach and landing. Chairs obstruct ordinary movement while retaining their seating interactions. The original architectural route remains a soft preference.
- Evaluate the resulting room independently of its intentions or assembly labels. A chair shared between two surfaces offers alternatives to one person. It cannot seat two people at once.

## What we learned

A fixed inventory can force a room to take objects it has no use for. Let demand and available space compete with STOP. Choose an offering before choosing a site so a chair with a hundred possible positions gets one vote. Protect all bare floor and allow a route to bend. A connected stair path alone can leave isolated pockets behind chairs.

A room can turn out to serve several purposes. Keeping a little writing demand for independent tables gave a library somewhere to eat. An aggregate score can miss that pleasure. [The library story](design-horizons.md)

## How we work together

Mars uses ChatGPT for creative collaboration, algorithms, design documents and independent blind review. A separate Codex session works in the checkout, manages Markdown tickets with `tk`, implements experiments and runs tests. Give Mars paste-ready prompts when requested. Distinguish a proposal from an approved implementation. Keep the game playable while experimenting.

For blind review, open the self-contained HTML galleries first. Record guesses and preferences by case ID before reading the reveal. Compare matched seeds for causality and different seeds for variety. Repeated images of one draw tell us very little about frequency.

The practical milestone is a playable encounter. A guard leaves a post for food. The burglar sees a chance to retrieve a silver tray, knows the cook might come through that door, and has to decide what to leave behind. If Mars and Malcolm disagree about what to do, play another seed.
