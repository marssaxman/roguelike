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

The current black-square cursor hides the target. The inventory overlap fix is recorded below.

## Design

Reserve UI rectangles. Show the current objective, room or inspected object, and responsive controls. Highlight the actual affected cells of area effects using their range rule.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

At narrow and wide sizes the last log line and controls are readable. Keyboard and mouse agree. A targeting preview matches damage at the edge of its radius and near the viewport boundary.

## Notes

**2026-12-13T00:10:06Z**

Fixed the inventory overlap in the existing layout. The inventory shortcut sits with the stats, and the open pack appears above the HUD on the opposite side from the player. The message log and stats stay readable with the pack open or closed. Verified in headless renders with empty, partially filled, and full packs at three console sizes. The remaining acceptance criteria cover the broader HUD and targeting changes.
