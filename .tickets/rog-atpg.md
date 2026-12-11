---
id: rog-atpg
status: open
deps: [rog-pmou, rog-v53h]
links: []
created: 2026-12-11T23:05:16Z
type: task
priority: 2
parent: rog-9yk9
tags: [rooms, kitchen, tools]
---
# Inspect a seed as a labeled floor and room graph

Expose design decisions without requiring a complete playthrough.

## Design

Extend the maze preview or add a headless view using the same planner. Show IDs, geometry, styles, functional assignments, actual doors, main and service paths, repair reasons and remaining clearance.

[Design reference](../docs/castle.md)

## Acceptance Criteria

One command reproduces seed 42 floor nine and explains its assignments. An isolated room can be traced back to the same floor in the game.
