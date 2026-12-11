---
id: rog-ki2t
status: open
deps: [rog-9ja7]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 2
parent: rog-jtnq
tags: [residents, ai, kitchen]
---
# Give residents jobs, affiliations and home rooms

Attach a role and home to a creature so it has something to do when the player is absent.

## Design

Use the room's allowed roles and jobs. Start with vermin, household pets, staff, supervisors and nobles. Add idle, investigate, pursue, search and return states where appropriate. Keep AI state serializable.

[Design reference](../docs/design.md)

## Acceptance Criteria

A cook and a guard can have different responses to the same player. A displaced resident can find home or recover if a door blocks it. Save and reload during investigation.
