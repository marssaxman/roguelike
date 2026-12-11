---
id: rog-bwnv
status: open
deps: [rog-chyz, rog-id1l, rog-3914]
links: []
created: 2026-12-11T23:05:16Z
type: bug
priority: 1
parent: rog-bkka
tags: [foundation, graphics, saves, kitchen]
---
# Resume a versioned world in a fresh process

Old saves persist generated glyph IDs whose images vanish at restart. Save the chosen world and actor state with stable IDs.

## Design

See docs/graphics.md. Preserve exploration, RNG state, inventory, location and outcome. Rebuild disposable graphics from durable data. Use an atomic replacement and an explicit legacy path that preserves the original file.

[Design reference](../docs/graphics.md)

## Acceptance Criteria

Save on a landing, restart the program and revisit earlier floors. Terrain and objects are intact and the next action agrees. Exercise truncated, legacy and unknown versions and interrupted replacement without losing the last usable save.
