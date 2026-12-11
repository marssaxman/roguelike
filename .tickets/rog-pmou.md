---
id: rog-pmou
status: open
deps: [rog-a2nw]
links: []
created: 2026-12-11T23:05:16Z
type: feature
priority: 1
parent: rog-9yk9
tags: [rooms, kitchen, maze]
---
# Repair implausible guest routes without moving walls

A banquet guest should be able to reach the lord's study without crossing a scullery.

## Design

Search the connection graph with staff-only rooms excluded. Check required public destinations and access to private suites from their receiving rooms. Try bounded reassignment or swaps, then fall back to a compatible hall on the offending path.

[Design reference](../docs/castle.md)

## Acceptance Criteria

Test the seven-room example and a deliberately forced scullery between two anchors. Repairs terminate, preserve geometry, leave optional service shortcuts, and report any unmet preference.
