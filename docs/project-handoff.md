# Tower of Bob — project handoff

*20 December 2026 · After consolidation of the local furnishing subsystem*

Mars and Malcolm are making a turn-based roguelike about burglarizing Bob's magnificent ten-story castle, stealing his life savings and getting back out. The original game already has a playable round trip. Keep Malcolm's jokes, Bob's objections and the pleasure of getting away with something. The Amulet of Yendor currently stands in for the life savings. Malcolm gets a say in what Bob's finances actually consist of.

**Resume with the distribution of activities across one floor.** We can give an individual room a mixture of intended activities and let it furnish itself. So far we've supplied those mixtures by hand. The next question is how the architecture and the needs of the household might produce them.

## Activity lab review pending

The second activity-distribution experiment is recorded on `activity-lab`.
The local engine now preserves complete mechanical continuity of unoccupied
floor, and the experimental vocabulary includes sleeping, bathing, lounging
and storage. Read the [experiment two review instructions](../experiments/activity-2/README.md)
and complete both blind reviews before opening its reveal. The first
experiment remains reproducible at `1053111`. The allocation mechanisms
continue to use no semantic or architectural role information.

## Where we left the work

The `furnishing` branch contains the consolidated local furnishing
engine and Tower Lab. The completed research is archived on
`furnishing-lab`, at the annotated tag `local-furnishing-research`
(`fe16e1e`). The full sensitivity cohort and additional targeted inputs
matched exactly during consolidation. Production integration remains a
future milestone. Check the current branch and any changes since this
snapshot before assuming what is in the game.

Read these in order if time is short.

1. [Local furnishing and emergent inventory](local-furnishing.md) is the technical reference. Section 11 has the implementation map, entry points and replay details.
2. [From intended activities to a living household](activity-furnishing.md) explains the two scales of generation. Its example matrix predates the final offering vocabulary. Use the local reference for actual coefficients.
3. [A household worth burgling](household.md) describes the playable destination, including the cook, guard, food, doors and loot.

For background, see [emergence](emergence.md), [emergent inventory](emergent-inventory.md) and [the original furnishing discussion](furnishing.md). [Design horizons](design-horizons.md) collects ideas we want to remember without turning them into prerequisites.

## The agreement between the floor and the room

| Stage | Input | Output |
| --- | --- | --- |
| Floor planner, next | Measured architecture, room connections and household intentions | Independent intensities for cooking, eating, reading and writing in each room |
| Local generator, selected | Room geometry, architectural constraints, four intensities and a room-local seed | Physical objects, their placement history and a stopping decision |
| Independent evaluator, working | Finished geometry and accessible furnishings | Usable opportunities, capacities and provisional activity scores |
| Inhabitants, future | Actual opportunities, changing resources, personal motivations and knowledge | Choices a burglar can observe and interfere with |

The four intensities need not sum to one. A strong desire for dining says nothing precise about how many diners to seat. Keep explicit population requirements separate. A descriptive room name can come after observation. Preserve deliberate story requirements such as Bob's lair.

Direct furniture affinities end at the room boundary. A kitchen can encourage dining across a door through the floor planner. A range cannot pull a worktable through that door during local placement. Given identical local inputs, furnishing a distant room first should make no difference here.

## What we selected

The selected mechanism is the default implementation. From the repository root, the following example exercises the narrow dining room that once acquired one enormous bare table.

```sh
venv/bin/python tower_lab.py --scenario narrow --inventory-seed 29 --activities 0 1 0 0
```

- Draw the next offering or STOP from activity demand, outstanding needs, satisfaction, repetition and available space. Then choose size and placement. A hundred legal chair positions do not give chairs a hundred votes.
- Dining sets and writing stations are coordinated acquisitions. Their tables, desks and chairs remain ordinary individual objects. Independent worktables and chairs are still useful.
- Preserve adaptive chair-free connections among all necessary openings and landings. The original route remains a soft preference. Keep clearance and spatial affinities. Leave the extra in-use penalty and 3×3 openness preference disabled.
- Eating no longer requests an independent worktable. Writing still can. We accepted one known oversized-table failure to preserve the possibility of a library with an enormous reference table where somebody might also eat lunch.
- Evaluate the resulting room without consulting its intentions or assembly labels. A chair shared between two surfaces offers alternatives to one person. It cannot seat two people at once.

[Experiment five](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-5-results.md) settled circulation. [Experiment six](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-6-results.md) established the inventory loop. [Experiment seven's final review](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/furnishing-experiment-7-results.md#final-joint-review-and-matrix-sensitivity) records the matrix decision. The archived checkout retains case-ID replay. In particular, E7-059 and E7-M059-E0 are different runs.

## A proposed first floor experiment

This is a starting question for discussion. No level-scale algorithm has been selected.

**Can a handful of preferences produce recognizable neighborhoods while leaving room for surprises?** Try putting supper within carrying distance of the kitchen and quiet work away from the busiest traffic. Allow a single room to support both cooking and eating, separate rooms to share the work, and some rooms to remain almost empty.

1. Start with measured architecture from `FloorAnalysis`. Inspect room area, approaches, connections, through routes and seclusion. Check which observations already exist. Avoid importing recipe-derived room assignments into the experiment.
2. Supply modest floor-wide activity totals by hand. Hold those totals and geometry fixed. Compare architecture alone with one additional relationship, such as eating near cooking. Use traversable connections to measure carrying distance. Two adjacent rooms may require a long walk.
3. Inspect the intended fields in Tower Lab before generating furniture. Then furnish independently using stable room seeds and compare realized opportunities with intentions. Keep the local generator fixed so we can tell which stage produced a surprise.
4. Start with a small upper floor and a more varied lower-floor neighborhood. Include a route where a cook might pass through a door to reach diners. Check the assembled floor for ordinary connectivity and measure actual walking distances between usable positions.
5. Review anonymous maps before reading the intentions. Record where we think someone would cook, eat or work, where a guard might go for supper, and what the burglar could exploit. Keep counterexamples alongside successes.

Treat an empty passage, an eccentric study or an unexpected lunch spot as potentially good results. Investigate systematic failures such as every meal requiring a trip through a private office. Resist repairing every mismatch between intention and outcome.

**Watch cost early.** The archived local study reported a median observed generation time of 0.38 seconds and a maximum of 34.19 seconds for one spacious hall. Those are lab measurements. Time representative floors before choosing a production strategy. Previewing activity fields separately should make iteration cheaper.

## How we work together

Mars uses ChatGPT for creative collaboration, algorithms, design documents and independent blind review. A separate Codex session works in the checkout, manages Markdown tickets with `tk`, implements experiments and runs tests. Give Mars paste-ready prompts when requested. Distinguish a proposal from an approved implementation. Preserve historical replays and the playable game while experimenting.

For blind review, open the self-contained HTML galleries first. Record guesses and preferences by case ID before reading the reveal. Compare matched seeds for causality and different seeds for variety. Repeated images of one draw tell us very little about frequency.

The practical milestone is a playable encounter. A guard leaves a post for food. The burglar sees a chance to retrieve a silver tray, knows the cook might come through that door, and has to decide what to leave behind. If Mars and Malcolm disagree about what to do, play another seed.
