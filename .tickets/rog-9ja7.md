---
id: rog-9ja7
status: open
deps: [rog-a2nw, rog-v8gr, rog-o62w]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-jtnq
tags: [residents, balance, kitchen]
---
# Budget encounters across a whole floor

Permit quiet rooms and concentrate danger where it makes sense. The existing minimum puts enemies in almost every room.

## Design

Use the experimental mix in docs/design.md. Weight by route, story, area, residents and available space. Protect arrival tiles and door approaches. Never spend the whole budget to fill a tiny room.

[Design reference](../docs/design.md)

## Acceptance Criteria

Report actual encounters and dropped placements by room function and floor. Both quiet and occupied rooms occur. No resident spawns on a landing or next to a doorway. Preserve a safe introduction.

## Notes

**2026-12-13T00:16:39Z**

Added a first-floor rule for new games. The entrance and a randomly selected third of the other rooms start without monsters. These rooms still roll for loot. Across 30 seeds, the generator set aside 417 of 1,187 rooms, and loot appeared in 194 of the quiet rooms. Six of twelve scripted attempts reached the first staircase with enemies active, all at player level one. The broader encounter budget still needs room roles, route weighting and doorway placement rules.
