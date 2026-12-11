---
id: rog-pecj
status: open
deps: [rog-ki2t, rog-ceca]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 2
parent: rog-jtnq
tags: [residents, ai, kitchen]
---
# Patrol between rooms and make ranged attacks readable

Distinguish patrols, sentries and archers using the existing AI and action components.

## Design

Pick reachable patrol points by room role. Signal a ranged attack before it resolves, recheck sight and let a player use doors or cover to interrupt it. Match animation and message to the action.

[Design reference](../docs/design.md)

## Acceptance Criteria

A patrol leaves and returns to its post. The same archer can hit an exposed player and lose a shot when the player steps behind a wall. A blocked creature cannot skip ahead on a stale path.
