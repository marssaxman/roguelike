# Compare furnishing layouts with and without affinities

Suggested first Codex task. Read the current planning demo, floor analysis, planner, room layout code and tests before choosing the integration point. See the companion design note in docs/emergence.md. Adapt the names below to the current checkout.

## Question

Can we recognize related household activities from the arrangement of furniture alone, without assigning any ordinary room a purpose?

## Scope

Add an opt-in comparison to plan_demo.py for one selected non-summit floor. Preserve the existing demo defaults, playable generator, saved games and story rooms. Use the existing seed, geometry and analysis. Do not introduce new art, NPC behavior, room classifiers, a general rules language or changes to the production recipe catalog.

## Deliverable

Show two ASCII maps of the same floor, side by side or toggled, with a shared legend. Show openings, stairs and furnishings. Suppress room-use labels and make the comparison possible without seeing which map uses affinities until the developer asks.

- Take the measured floor as input. Use architectural facts such as openings, wall space, degree and the arrival-to-destination path. No recipe-derived assignments, candidate weights or access labels should inform these placements.
- Offer the same small inventory in the same order in both runs. Use the six kinds in the design note. Place each one across the whole floor. There is no privileged room for the first range or desk.
- Start with one-cell symbols. For this demo let chairs be passable and occupy a usable working square. Keep blocking furniture off doorways, landings and required approaches. Use existing traversal helpers where appropriate. Check that all previously connected openings remain connected and every required working face stays reachable after each placement.
- Use the same candidate enumeration and weighted sampler in both runs. The sole switch disables the signed preferences by setting all affinity multipliers to 1. Use a separate experimental RNG stream and one reproducible random quantile per offering, even for skipped offerings. Keep ordering stable. Do not perturb existing generation streams.
- Report skips and explain a selected placement in terms of its architectural weight, nearby influences and final weight. Include a competing site when available. Compare sites as they stood at the time of the draw.
- Keep preference data small and easy to edit. The numeric examples are starting guesses. Use the simplest representation that fits the current code.

## Checks

1. The same seed and floor reproduce the same pair. With all affinities neutral the maps and omissions are identical.
2. On a small controlled layout with otherwise equal sites, a worktable favors the site close to a range and a bookcase disfavors it. Assert relative weights without relying on a particular random winner.
3. A fixture cannot seal the only route or block the last usable approach to a previously placed fixture. An impossible offering produces a reported skip.
4. Existing tests and type checks still pass. Document the actual commands for replaying the comparison and inspecting one decision.

Start with seed 42, floor nine, then try a spacious lower floor and a cramped upper one. Return a representative map pair, one surprising result and one failure or limitation. Keep borderline cases for Mars and Malcolm to judge before tuning further.

The milestone is a working experiment. A result in which neither map looks convincing is useful evidence.
