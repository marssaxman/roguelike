"""Geometry-only placement checks for the prototype furnishings."""

from collections import deque

from floor_analysis import RoomAnalysis, SIDES
from maze.basemap import Position


KITCHEN_FIXTURES = 2
PANTRY_FIXTURES = 1


def wall_layouts(room: RoomAnalysis, fixture_count: int) -> list[tuple[Position, ...]]:
    """Find wall arrangements with clear working faces and connected free tiles."""
    directions = {name: (dx, dy) for name, dx, dy in SIDES}
    layouts = set()
    for wall in room.wall_runs:
        dx, dy = directions[wall.side]
        for start in range(len(wall.tiles) - fixture_count + 1):
            run = wall.tiles[start:start + fixture_count]
            free = room.tiles.difference(run)
            front = [(x - dx, y - dy) for x, y in run]
            if free.issuperset(front) and connected(free):
                layouts.add(run)
                layouts.add(run[::-1])
    # A cupboard can fit against both walls of a corner. Count it once.
    return sorted(layouts)


def connected(tiles: frozenset[Position]) -> bool:
    """Test connectivity with cardinal steps, which are always legal moves."""
    start = next(iter(tiles))
    visited = {start}
    pending = deque([start])
    while pending:
        x, y = pending.popleft()
        for _, dx, dy in SIDES:
            position = x + dx, y + dy
            if position in tiles and position not in visited:
                visited.add(position)
                pending.append(position)
    return len(visited) == len(tiles)
