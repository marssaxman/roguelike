---
id: rog-o62w
status: open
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
