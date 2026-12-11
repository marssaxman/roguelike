---
id: rog-yl8z
status: open
deps: [rog-kssu]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-bkka
tags: [foundation, graphics, ui, kitchen]
---
# Give the camera and mouse one pixel-to-cell transform

Decouple map cell size, visible extent and interface font size. Keep targeting accurate through resize and fullscreen changes.

## Design

Use the same viewport, padding, map origin and display scale in drawing and picking. Reject clicks on UI and letterboxing. Account for high-DPI coordinates and keyboard targeting at the edge.

[Design reference](../docs/graphics.md)

## Acceptance Criteria

At 1280×720 and 1920×1080 with 16, 32 and 48 pixel display cells, select corners, center, scrolled tiles and a stair. Controls and FOV agree after resize and zoom. HUD and inventory remain readable.
