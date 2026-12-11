---
id: rog-id1l
status: open
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-bkka
tags: [foundation, start, graphics, kitchen]
---
# Describe DawnLike with stable sprite names and pack metadata

Give the current assets names that game content can use at any source resolution.

## Design

See docs/graphics.md. Move sheet coordinates, dimensions, masks, frame timing and mirroring behind the pack lookup. Include menu fonts, placeholders and the currently ignored appearance tint in the migration audit.

[Design reference](../docs/graphics.md)

## Acceptance Criteria

Load every current terrain and entity appearance from the bundled assets. Missing keys produce a useful diagnostic and defined fallback. No world object needs a sheet offset or an allocated codepoint.
