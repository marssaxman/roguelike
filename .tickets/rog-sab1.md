---
id: rog-sab1
status: open
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: task
priority: 1
parent: rog-9yk9
tags: [rooms, start, kitchen, content]
---
# Define room recipes and a small household vocabulary

Express purpose and formality independently, with privacy inferred from access. Give different room types common rules for realizing them.

## Design

Start from the matrix and example in docs/castle.md. Define footprint limits, affinities, style families, required and optional furnishings, resident roles and item pools. Allow several recipes per cell and a plain fallback.

[Design reference](../docs/castle.md)

## Acceptance Criteria

Specify a kitchen, pantry, mess and banquet hall with distinct cues. Invalid ranges, unknown references and impossible required furnishings fail with the recipe name. A new recipe uses the same selection code.
