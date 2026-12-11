---
id: rog-0wdu
status: open
deps: [rog-yl8z, rog-wmiq]
links: []
created: 2026-12-11T23:05:17Z
type: bug
priority: 2
parent: rog-hxb1
tags: [finish, ui]
---
# Give the log, inventory and targeting cursor room to breathe

The inventory frame overprints messages and the current black-square cursor hides the target.

## Design

Reserve UI rectangles. Show the current objective, room or inspected object, and responsive controls. Highlight the actual affected cells of area effects using their range rule.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

At narrow and wide sizes the last log line and controls are readable. Keyboard and mouse agree. A targeting preview matches damage at the edge of its radius and near the viewport boundary.
