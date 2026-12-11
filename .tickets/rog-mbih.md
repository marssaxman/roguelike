---
id: rog-mbih
status: open
deps: [rog-chyz, rog-3914]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-9yk9
tags: [rooms, kitchen, simulation]
---
# Make interior doors open, close and stay out of the way

Turn the existing walkable opaque door tiles into stateful thresholds. Preserve Malcolm's idea that an open doorway leaves the actor visible.

## Design

Distinguish ordinary doors from open passages. Start by charging one turn to bump open and allow deliberate closing. Update access, FOV, AI routing and save state together.

[Design reference](../docs/castle.md)

## Acceptance Criteria

A closed door blocks sight, opening reveals the next room at the intended time, an occupied doorway cannot close, and all actors remain visible while crossing. Test both orientations and reopening after load.
