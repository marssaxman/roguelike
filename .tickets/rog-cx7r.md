---
id: rog-cx7r
status: open
deps: [rog-2t3m, rog-bwnv]
links: []
created: 2026-12-11T23:05:16Z
type: task
priority: 2
parent: rog-bkka
tags: [foundation, graphics, saves, playtest]
---
# Switch the default renderer after a full round-trip comparison

Verify the replacement in the normal entry point and retire obsolete dynamic glyph storage.

## Design

Use run.sh, menus, animated map, targeting and inventory. Change art packs between launches on the same save. Measure frame cost and texture growth over several floors.

[Design reference](../docs/graphics.md)

## Acceptance Criteria

Play and resume on a second pack, then return to the bundled pack. Check all UI modes, mixed wall styles and the entrance ending. Map painting and loading no longer allocate composite glyphs.
