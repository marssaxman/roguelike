---
id: rog-wmiq
status: open
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: bug
priority: 2
parent: rog-bkka
tags: [foundation, ui]
---
# Handle an empty inventory and a failed pickup

Using or dropping from an empty inventory raises IndexError. Picking up from an empty tile silently spends a turn.

## Design

Guard selection and report invalid inventory actions through the normal failed-action path. Preserve the existing E, A, D and Z controls.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

Drop the last item, open the empty pack, move selection, use, drop and close. Empty pickup and full-pack pickup give feedback and leave the turn count unchanged.
