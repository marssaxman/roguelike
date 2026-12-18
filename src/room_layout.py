"""Geometry-only placement checks for the prototype furnishings."""

from collections import deque
from collections.abc import Iterator

from floor_analysis import RoomAnalysis, SIDES
from maze.basemap import Position


PROTOTYPE_FIXTURES = {"kitchen": 2, "pantry": 1}


def _wall_layouts(room: RoomAnalysis, fixture_count: int) -> Iterator[tuple[Position, ...]]:
    """Find wall arrangements with clear working faces and connected free tiles."""
    directions = {name: (dx, dy) for name, dx, dy in SIDES}
    for wall in room.wall_runs:
        dx, dy = directions[wall.side]
        for start in range(len(wall.tiles) - fixture_count + 1):
            run = wall.tiles[start:start + fixture_count]
            free = room.tiles.difference(run)
            front = [(x - dx, y - dy) for x, y in run]
            if free.issuperset(front) and connected(free):
                yield run


def prototype_fits(room: RoomAnalysis, recipe_id: str) -> bool:
    """Check the current prototype's footprint where it has actual fixtures."""
    count = PROTOTYPE_FIXTURES.get(recipe_id)
    return count is None or next(_wall_layouts(room, count), None) is not None


def wall_layouts(room: RoomAnalysis, fixture_count: int) -> list[tuple[Position, ...]]:
    """Return unique arrangements in stable order, including both orientations."""
    # A cupboard can fit against both walls of a corner. Count it once.
    return sorted({layout for run in _wall_layouts(room, fixture_count) for layout in (run, run[::-1])})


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
