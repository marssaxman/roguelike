---
id: rog-p2jz
status: closed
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

## Notes

**2026-12-12T05:54:06Z**

Verified the documented setup in a clean copy with Python 3.10.12 and mypy 1.19.1. The script also runs from outside the checkout and provides setup instructions when the virtual environment or mypy is missing. The checker follows the launcher's top-level imports from src. Default namespace discovery stops at the duplicate actions import tracked in [rog-o62w](rog-o62w.md).

- With the installed game versions (tcod 18.0.0 and NumPy 1.21.5), mypy reports 7 existing errors across actions.py (4), game_map.py (1), message_log.py (1) and procgen.py (1).
- With fresh game dependencies (tcod 21.2.5 and NumPy 2.2.6), mypy reports 32 existing errors across actions.py (4), game_map.py (1), input_handlers.py (18), maze/create.py (3), procgen.py (3) and setup_game.py (3). A fresh game launch with tcod 21.2.5 also fails on the lowercase KeySym.h reference.
