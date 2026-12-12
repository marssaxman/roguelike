---
id: rog-o62w
status: closed
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: bug
priority: 2
parent: rog-bkka
tags: [foundation, simulation]
---
# Use one identity for actions and item prototypes

Mixed src.* and top-level imports create duplicate factories. The Death Scroll appears under both identities in the weighted tables.

## Design

Follow the normal run.sh import path through procgen.py and components/ai.py. Preserve the standalone maze demo import path.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

Normal launch, scroll use and ranged AI work. Updating the Death Scroll weight on floor three replaces its earlier weight exactly once.

## Notes

**2026-12-12T06:07:49Z**

Verified with the normal dependency set. The Death Scroll has one prototype across floors 1, 2, 3 and 10, with weights 2, 10, 25 and 25. Headless startup, New Game, pickup and use from the inventory, archer wind-up and firing, and the standalone ten-story preview passed. Mypy uses default module discovery again and reports the seven existing errors tracked in rog-ykj9.
