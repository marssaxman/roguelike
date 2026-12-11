---
id: rog-18ob
status: open
deps: [rog-chyz, rog-zxgs]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-9yk9
tags: [rooms, maze, kitchen]
---
# Describe how each room fits into the floor

Give the planner shape, exposure and traffic information for every room, including narrow halls.

## Design

Use Room.tiles, neighbors, connections and actual door positions. Record entrance count, exterior contact, stair distances, through routes, dead ends and choke points. Keep the old width-one corridor rule separate from architectural role.

[Design reference](../docs/castle.md)

## Acceptance Criteria

Explain every room in seed 42 floor nine and a 3×7 room with several exits. A shared wall alone never counts as a route. Ties break reproducibly.
