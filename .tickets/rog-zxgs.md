---
id: rog-zxgs
status: open
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-bkka
tags: [foundation, start, kitchen, maze]
---
# Choose, display and replay a castle seed

Make a surprising floor easy to reproduce from the game and the maze demo.

## Design

Start in src/setup_game.py and maze_demo.py. Accept zero. Record the effective seed and generator revision. Keep the existing geometry stream stable and derive independent streams for room choices, population and decoration. Use stable ID order for random draws.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

Seeds 0 and 42 repeat across processes. The demo and game agree on geometry with matching parameters. Extra cosmetic draws leave room assignments and encounters alone. An omitted seed is reported.
