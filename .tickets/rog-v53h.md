---
id: rog-v53h
status: open
deps: []
links: []
created: 2026-12-11T23:05:16Z
type: bug
priority: 2
parent: rog-bkka
tags: [foundation, maze, tools]
---
# Restore the single-floor maze preview

The single-floor branch of maze_demo.py passes an array to a function expecting a BaseMap.

## Design

Pass the expected object and retain the multi-story preview and entrance markers.

[Design reference](../docs/playtesting.md)

## Acceptance Criteria

Run the demo with -s 42 -x 50 -y 50 --box_size 8, then add --stories 10. Both print complete maps without exceptions.
