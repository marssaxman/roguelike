---
id: rog-ceca
status: open
deps: [rog-mbih]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-jtnq
tags: [residents, ai, kitchen]
---
# Let residents notice sight and sound independently

Replace checks against the player's visible mask with what a particular observer can perceive.

## Design

Use distance, sight lines, door state, recent noise and a last-known location. Limit propagation through rooms. Show the cause of suspicion in the playtest view.

[Design reference](../docs/design.md)

## Acceptance Criteria

Behind a closed door a resident can hear a loud noise without tracking an unseen player. Searching a stale location eventually ends. Repeated alerts decay.
