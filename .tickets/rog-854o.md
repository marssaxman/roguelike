---
id: rog-854o
status: open
deps: [rog-81r5, rog-v8gr]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-9yk9
tags: [rooms, kitchen, maze]
---
# Keep furnished rooms traversable at tile scale

Protect door approaches, landings, interactive faces and space for the treasure.

## Design

Reserve arrival and circulation space before placing furniture. Flood-fill using actual movement rules and bump targets. Roll back the last blocking group on failure and retry within a bound.

[Design reference](../docs/castle.md)

## Acceptance Criteria

A table across a 3-wide room cannot strand the player. Every usable doorway, stair, required object and exit remains approachable from both directions. Failed attempts leave no stray blockers.
