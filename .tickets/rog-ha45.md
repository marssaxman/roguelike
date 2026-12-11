---
id: rog-ha45
status: open
deps: [rog-0xo2, rog-wmiq]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 2
parent: rog-jtnq
tags: [residents, items, kitchen]
---
# Make food worth stealing or leaving as bait

Give a pantry two uses with a single shared item.

## Design

Build on the current inventory and consumables. Let the player eat food to recover health or drop it as a scent source. Keep food quantities and healing easy to tune.

[Design reference](../docs/design.md)

## Acceptance Criteria

Eating consumes exactly one portion with clear feedback. Dropped food persists across floors and can be claimed once by a scavenger. Inventory capacity is respected.
