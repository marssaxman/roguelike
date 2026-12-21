# Tower of Bob — project handoff

*December 2026 · Placement catalogue consolidation*

Mars and Malcolm are making a turn-based roguelike about burglarizing Bob's magnificent ten-story castle, stealing his life savings and getting back out. The original game already has a playable round trip. Keep Malcolm's jokes, Bob's objections and the pleasure of getting away with something. The Amulet of Yendor currently stands in for the life savings. Malcolm gets a say in what Bob's finances actually consist of.

**Resume with game-world furniture integration.** The selected room-local engine and H2 floor activity planner are callable production components. The legacy game generator is still active. Review the [production engine](furnishing-engine.md), [equivalence checks](furnishing-verification.md) and [performance findings](furnishing-performance.md) before connecting the new physical records to gameplay.

## Where we left the work

The `furnished-tower` working tree now consolidates the selected placement catalogue, the stronger all-bare-floor ordinary connectivity invariant, the eight-activity production engine and Tower Lab. The placement-lab archive retains the paired review and performance experiments. The corrected catalogue reference was reproduced exactly across ten towers. Four activity-distribution experiments selected H2, the exposure-weighted sequential immediate-adjacency lottery; the full research record remains in the activity-lab reference. The earlier `furnishing` branch contained the consolidated local furnishing engine. The completed research is archived on
`furnishing-lab`, at the annotated tag `local-furnishing-research`
(`fe16e1e`). The full sensitivity cohort and additional targeted inputs
matched exactly during consolidation. Production integration remains a
future milestone. Check the current branch and any changes since this
snapshot before assuming what is in the game.

Read these in order if time is short.

1. [Local furnishing and emergent inventory](local-furnishing.md) is the technical reference. It describes the selected placement catalogue, demand model and legality.
2. [From intended activities to a living household](activity-furnishing.md) explains the two scales of generation. Its example matrix predates the final offering vocabulary. Use the local reference for actual coefficients.
3. [A household worth burgling](household.md) describes the playable destination, including the cook, guard, food, doors and loot.

For background, see [emergence](emergence.md), [emergent inventory](emergent-inventory.md) and [the original furnishing discussion](furnishing.md). [Design horizons](design-horizons.md) collects ideas we want to remember without turning them into prerequisites.

## The agreement between the floor and the room

| Stage | Input | Output |
| --- | --- | --- |
| Floor planner, selected | Measured architecture and room connections | Independent intensities for eight activities in each room |
| Local generator, selected | Room geometry, architectural constraints, eight intensities and a room-local seed | Final physical objects, assembly membership and a stopping decision |
| Independent evaluator, working | Finished geometry and accessible furnishings | Usable opportunities, capacities and provisional activity scores |
| Inhabitants, future | Actual opportunities, changing resources, personal motivations and knowledge | Choices a burglar can observe and interfere with |

The eight intensities need not sum to one. A strong desire for dining says nothing precise about how many diners to seat. Keep explicit population requirements separate. A descriptive room name can come after observation. Preserve deliberate story requirements such as Bob's lair.

Direct furniture affinities end at the room boundary. A kitchen can encourage dining across a door through the floor planner. A range cannot pull a worktable through that door during local placement. Given identical local inputs, furnishing a distant room first should make no difference here.

## What we selected

The selected mechanism is the default implementation. From the repository root, the following example exercises the narrow dining room that once acquired one enormous bare table.

```sh
venv/bin/python tower_lab.py --scenario narrow --inventory-seed 29 --activities 0 1 0 0
```

- Draw the next offering or STOP from activity demand, outstanding needs, repetition and available space. Retry infeasible offerings without committing demand. Select size and placement using a lazy catalogue, reverse exclusion indices and bounded local influence fields.
- Dining sets and writing stations are transactional acquisitions. Their tables, desks and chairs remain ordinary individual objects.
- Preserve ordinary cardinal access to every unoccupied floor tile through every required opening approach and landing. Chairs obstruct ordinary movement while retaining their seating interactions. The original architectural route remains a soft preference.
- Evaluate the resulting room independently of its intentions or assembly labels. A chair shared between two surfaces offers alternatives to one person. It cannot seat two people at once.

[Experiment five](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-5-results.md) settled circulation. [Experiment six](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-6-results.md) established the inventory loop. [Experiment seven's final review](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-7-results.md#final-joint-review-and-matrix-sensitivity) records the matrix decision. The archived checkout retains case-ID replay. In particular, E7-059 and E7-M059-E0 are different runs.

## Next engineering milestone

The production planner, final physical records and independent evaluator are ready for integration. The catalogue consolidation and fresh performance baseline are complete. Connect physical placements to the game world, with explicit movement and interaction semantics and an appropriate gameplay generator revision at that milestone. Keep the legacy gameplay generator active until furniture placement, movement and rendering integration are deliberately addressed. Preserve exact selection semantics when optimizing. Population derived from realized affordances, household schedules and tower-wide distribution remain later investigations.

## How we work together

Mars uses ChatGPT for creative collaboration, algorithms, design documents and independent blind review. A separate Codex session works in the checkout, manages Markdown tickets with `tk`, implements experiments and runs tests. Give Mars paste-ready prompts when requested. Distinguish a proposal from an approved implementation. Preserve historical replays and the playable game while experimenting.

For blind review, open the self-contained HTML galleries first. Record guesses and preferences by case ID before reading the reveal. Compare matched seeds for causality and different seeds for variety. Repeated images of one draw tell us very little about frequency.

The practical milestone is a playable encounter. A guard leaves a post for food. The burglar sees a chance to retrieve a silver tray, knows the cook might come through that door, and has to decide what to leave behind. If Mars and Malcolm disagree about what to do, play another seed.
