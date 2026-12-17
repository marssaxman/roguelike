"""Choose room uses and furniture after the maze has placed the stairs."""

from collections import deque
from dataclasses import dataclass

from numpy.random import Generator

from art_ids import FloorMaterial, SpriteId, WallMaterial
from components.appearance import Appearance
from entity import Fixture
import entity_factories
from maze.basemap import BaseMap, Position, Tile

CARDINAL = ((0, -1), (1, 0), (0, 1), (-1, 0))


@dataclass(frozen=True)
class RoomStyle:
    floor: FloorMaterial
    wall: WallMaterial


@dataclass(frozen=True)
class RoomRecipe:
    style: RoomStyle
    furniture: tuple[Fixture, ...]


RECIPES = {
    "kitchen": RoomRecipe(
        style=RoomStyle(floor=FloorMaterial.WARM_STONE_1, wall=WallMaterial.WARM_BRICK_1),
        furniture=(
            Fixture(name="Kitchen oven", appearance=Appearance(SpriteId.KITCHEN_OVEN)),
            Fixture(name="Kitchen counter", appearance=Appearance(SpriteId.KITCHEN_COUNTER)),
        ),
    ),
    "pantry": RoomRecipe(
        style=RoomStyle(floor=FloorMaterial.WARM_STONE_1, wall=WallMaterial.WARM_BRICK_1),
        furniture=(entity_factories.pantry_cupboard,),
    ),
}


@dataclass(frozen=True)
class RoomPlan:
    role: str
    furniture: tuple[Position, ...]


def plan_kitchen_neighborhood(
    base_map: BaseMap, start: Position, rng: Generator
) -> dict[int, RoomPlan]:
    """Find a kitchen and a directly connected pantry near the entrance."""
    rooms = {room.id: room for room in base_map.rooms}
    start_id = next(room.id for room in rooms.values() if start in room.tiles())
    stair_id = next((room.id for room in rooms.values() if base_map.exit in room.tiles()), None)
    distances = {start_id: 0}
    previous: dict[int, int | None] = {start_id: None}
    pending = deque([start_id])
    while pending:
        room_id = pending.popleft()
        for neighbor in sorted(rooms[room_id].connection_ids() - distances.keys()):
            distances[neighbor] = distances[room_id] + 1
            previous[neighbor] = room_id
            pending.append(neighbor)

    # Keep the pantry an optional detour from a shortest route to the stairs.
    stair_route = set()
    room_id_on_route = stair_id
    while room_id_on_route is not None:
        stair_route.add(room_id_on_route)
        room_id_on_route = previous.get(room_id_on_route)

    approaches: dict[int, set[Position]] = {room_id: set() for room_id in rooms}
    for wall in base_map.walls:
        doorway = wall.doorway
        if doorway is None:
            continue
        x, y = doorway
        adjacent = {(x + dx, y + dy) for dx, dy in CARDINAL}
        for room_id in (wall.a, wall.b):
            if room_id in rooms:
                approaches[room_id].update(adjacent & rooms[room_id].tiles())

    candidates = sorted(
        (
            room_id for room_id in distances
            if room_id not in (start_id, stair_id) and not rooms[room_id].is_corridor()
        ),
        key=lambda room_id: (distances[room_id], room_id),
    )
    pantry_layouts: dict[int, list[tuple[Position, ...]]] = {}
    for room_id in candidates:
        if room_id in stair_route:
            continue
        layouts = wall_runs(base_map, rooms[room_id].tiles(), approaches[room_id], "pantry")
        if layouts:
            pantry_layouts[room_id] = layouts

    if not pantry_layouts:
        return {}

    plans = {}
    pantry_id = next(iter(pantry_layouts))
    for kitchen_id in candidates:
        pantry_ids = [
            room_id for room_id in rooms[kitchen_id].connection_ids() & pantry_layouts.keys()
            if distances[room_id] > distances[kitchen_id]
        ]
        if not pantry_ids:
            continue
        layouts = wall_runs(base_map, rooms[kitchen_id].tiles(), approaches[kitchen_id], "kitchen")
        if not layouts:
            continue
        pantry_id = min(pantry_ids, key=lambda room_id: (
            len(rooms[room_id].connection_ids()), rooms[room_id].area(), room_id
        ))
        plans[kitchen_id] = RoomPlan("kitchen", layouts[rng.integers(len(layouts))])
        break

    layouts = pantry_layouts[pantry_id]
    plans[pantry_id] = RoomPlan("pantry", layouts[rng.integers(len(layouts))])
    return plans


def wall_runs(
    base_map: BaseMap, tiles: frozenset[Position], approaches: set[Position], role: str
) -> list[tuple[Position, ...]]:
    """Find layouts with clear working faces and connected free tiles."""
    fixture_count = len(RECIPES[role].furniture)
    available = tiles - approaches
    width, height = base_map.shape
    layouts = set()
    for dx, dy in CARDINAL:
        for x, y in available:
            run = tuple(
                (x + offset * abs(dy), y + offset * abs(dx))
                for offset in range(fixture_count)
            )
            if not available.issuperset(run):
                continue
            wall = [(fx + dx, fy + dy) for fx, fy in run]
            if not all(
                0 <= wx < width and 0 <= wy < height and base_map.tiles[wx, wy] == Tile.WALL
                for wx, wy in wall
            ):
                continue
            free = tiles.difference(run)
            front = [(fx - dx, fy - dy) for fx, fy in run]
            if not free.issuperset(front) or not connected(free):
                continue
            layouts.add(run)
            layouts.add(run[::-1])
    # A cupboard can fit against both walls of a corner. Count that layout once.
    return sorted(layouts)


def connected(tiles: frozenset[Position]) -> bool:
    """Test connectivity with cardinal steps, which are always legal moves."""
    start = next(iter(tiles))
    visited = {start}
    pending = deque([start])
    while pending:
        x, y = pending.popleft()
        for dx, dy in CARDINAL:
            position = x + dx, y + dy
            if position in tiles and position not in visited:
                visited.add(position)
                pending.append(position)
    return len(visited) == len(tiles)
