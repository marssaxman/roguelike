---
id: rog-v8gr
status: closed
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: bug
priority: 1
parent: rog-bkka
tags: [foundation, start, kitchen]
---
# Reserve the entrance and keep the player on one floor

Seeds 4, 12 and 59 spawned a monster on the player. Seed 78 put a potion there. All ten maps initially included the player.

## Design

Compute the interior landing from the exterior wall once, before population. Share it with GameWorld. Add the player only through placement on the active map. Retain bump-to-travel stairs.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

Those four starts have clear landings. On repeated trips up and down, exactly one map contains the player. A stair fixture underneath the arriving player still works after stepping away.

## Notes

**2026-12-12T05:38:00Z**

Verified headlessly through New Game on seeds 4, 12, 59 and 78. The entrance landing is clear, the exterior door works, and repeated stair bumps keep one player on the active floor. Seed 42 passed all 18 transitions up and down the tower. Round-trip saves preserve player placement, and loading the previous save shape removes inactive references.
