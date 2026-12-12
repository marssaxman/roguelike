---
id: rog-ykj9
status: open
deps: []
links: []
created: 2026-12-12T05:55:46Z
type: bug
priority: 1
assignee: Mars Saxman
parent: rog-bkka
tags: [foundation, tools, compatibility]
---
# Restore fresh-install compatibility and clear the type-check errors

A clean Python 3.10 install resolves tcod 21.2.5 and NumPy 2.2.6. The game then fails at startup with AttributeError for tcod.event.KeySym.h, and ./check.sh reports 32 errors. With tcod 18.0.0 and NumPy 1.21.5, the game starts and the checker reports 7 errors. The per-file counts and setup are in [rog-p2jz](rog-p2jz.md).

## Design

Verify which tcod and NumPy versions the game supports and declare that range in the runtime requirements. Fix the startup incompatibility and the remaining type errors in actions, rendering, input handling and generation. Keep mypy in the development requirements.

## Acceptance Criteria

A fresh install using the documented runtime requirements reaches the menu and starts a new game. Movement, pickup and targeting input work. With the documented development dependencies, ./check.sh passes against the supported game dependencies.

