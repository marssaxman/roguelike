---
id: rog-bkka
status: open
deps: [rog-v53h, rog-p2jz, rog-334h, rog-v8gr, rog-o62w, rog-wmiq, rog-cx7r]
links: []
created: 2026-12-11T23:05:15Z
type: epic
priority: 1
tags: [foundation, milestone]
---
# Make a run reproducible and safe to resume

Protect the existing maze and make the map renderer replaceable. A reproducible run gives every later change a fair comparison.

## Design

Start at docs/graphics.md and docs/playtesting.md. Work on the headless floor plan can proceed alongside the display work.

[Design reference](../docs/graphics.md)

## Acceptance Criteria

Start a known run, cross floors, resume in a new process and finish it. Map geometry, visibility, inventory and controls survive. The renderer draws the current pack without allocating composite glyphs.
