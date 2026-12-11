---
id: rog-2t3m
status: open
deps: [rog-yl8z]
links: []
created: 2026-12-11T23:05:16Z
type: task
priority: 2
parent: rog-bkka
tags: [foundation, graphics, playtest]
---
# Prove that source art and display size can change independently

Catch hidden 16-pixel assumptions now while the original art is available.

## Design

Use in-memory proxy packs and asymmetric test patterns at 16, 32 and 48. Test each source against all three display sizes. Check odd corners, half-wall seams and the software SDL threefold scaling issue in docs/graphics.md.

[Design reference](../docs/graphics.md)

## Acceptance Criteria

All nine combinations preserve map coordinates, anchor positions, picking and frame order on seed 42. Compare exact nearest-neighbor integer enlargement, including both outermost pixels. Record an interactive hardware check separately.
