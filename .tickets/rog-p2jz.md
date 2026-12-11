---
id: rog-p2jz
status: open
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: chore
priority: 3
parent: rog-bkka
tags: [foundation, tools]
---
# Make the development checks reproducible

The existing check.sh calls mypy, which the supplied virtual environment lacks.

## Design

Document development dependencies and the setup for running the checker in an isolated environment. Keep the game install lightweight.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

A fresh checkout can run the documented check and receive diagnostics or success. Record any pre-existing diagnostics.
