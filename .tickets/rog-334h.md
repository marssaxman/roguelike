---
id: rog-334h
status: open
deps: [rog-zxgs]
links: []
created: 2026-12-11T23:05:16Z
type: task
priority: 1
parent: rog-bkka
tags: [foundation, maze, playtest, kitchen]
---
# Measure and protect the pyramid generator

Turn the 100-seed review into a repeatable headless check of the architecture.

## Design

Exercise maze.create.tower with the game parameters. Check containment using footprints, room connectivity, legal aligned stairs, the exterior start, and the three-room lair. Bound the test and report the seed on failure. See docs/playtesting.md.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

Seeds 1–100 either pass or print an actionable counterexample. Report room sizes, distances and branch counts by floor. Room counts and decoration may vary.
