---
id: rog-kssu
status: open
deps: [rog-chyz, rog-id1l]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-bkka
tags: [foundation, graphics, kitchen]
---
# Draw the map as SDL layers behind the tcod interface

Replace combinatorial glyph allocation with reusable textures and draw commands.

## Design

Follow the seed-42 experiment in docs/graphics.md. Reproduce half-wall joins, door thresholds, directional animation, actor ordering, shroud and dim remembered fixtures. Keep the tcod menus as an overlay. Check and document the minimum supported tcod version.

[Design reference](../docs/graphics.md)

## Acceptance Criteria

Compare six reference views with animation frozen. Exercise overlapping items, transparent pixels, a tile under the player and a closed door. Repeated launches in one process avoid glyph exhaustion and divide-by-zero warnings.
