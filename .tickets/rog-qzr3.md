---
id: rog-qzr3
status: open
deps: [rog-givv]
links: []
created: 2026-12-11T23:05:17Z
type: feature
priority: 2
parent: rog-b8u2
tags: [heist, maze]
---
# Open useful shortcuts from above

Let discoveries on the way up shorten the escape.

## Design

Use suitable shared walls or one-way unlocks on individual floors. Show the opened connection in the terrain, room graph and memory. Compare ascent and return costs.

[Design reference](../docs/design.md)

## Acceptance Criteria

Unlock from the far side, travel both ways and reload. At least one measured example shortens the trip. The ordinary route remains valid on a floor without a useful shortcut.
