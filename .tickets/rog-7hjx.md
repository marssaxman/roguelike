---
id: rog-7hjx
status: open
deps: [rog-givv, rog-1hs6]
links: []
created: 2026-12-11T23:05:17Z
type: feature
priority: 3
parent: rog-b8u2
tags: [heist, maze, items]
---
# Hide an optional treasury and put its clue somewhere sensible

Reward detours and learning the household's habits.

## Design

Try a dead-end room and an off-route clue or key. Check reachability with the secret closed and with any required key collected. Use a fallback on floors with no candidate.

[Design reference](../docs/design.md)

## Acceptance Criteria

A clue leads to valuable optional loot. The route to Bob and back works even if the player misses the secret or drops a key.
