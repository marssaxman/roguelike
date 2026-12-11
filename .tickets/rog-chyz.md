---
id: rog-chyz
status: open
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-bkka
tags: [foundation, start, kitchen, graphics, saves]
---
# Retain the floor plan and separate simulation from painted tiles

GameMap retains painted glyphs while the room graph and style choices disappear after generation. Preserve the information that future room planning and saves need.

## Design

At src/procgen.py and src/game_map.py retain room IDs, geometry, actual connections, door states, landings and stable material choices. Derive movement and transparency separately. Keep a path for the current renderer during migration.

[Design reference](../docs/graphics.md)

## Acceptance Criteria

Build a floor headlessly without graphics initialization. Repaint it twice with the same room IDs and materials. Movement, FOV and paths agree with the pre-migration baseline, including split walls and passages.
