"""Choose room uses and furniture after the maze has placed the stairs."""

from collections import deque
from dataclasses import dataclass

from entity import Fixture, Item
import entity_factories
import graphics
from maze.basemap import BaseMap, Tile


Position = tuple[int, int]
# Prefer the north wall, where the fronts of the furniture read best.
CARDINAL = ((0, -1), (-1, 0), (1, 0), (0, 1))


@dataclass(frozen=True)
class RoomRecipe:
    floor_tiles: graphics.FloorTiles
    wall_tiles: graphics.WallTiles
    furniture: tuple[Fixture, ...]
    supply: Item | None = None


RECIPES = {
    "kitchen": RoomRecipe(
        floor_tiles=graphics.FLOOR_STONE[4],
        wall_tiles=graphics.WALL_BRICK[4],
        furniture=(
            Fixture(name="Kitchen oven", appearance=graphics.kitchen_oven),
            Fixture(name="Kitchen counter", appearance=graphics.kitchen_counter),
        ),
    ),
    "pantry": RoomRecipe(
        floor_tiles=graphics.FLOOR_STONE[4],
        wall_tiles=graphics.WALL_BRICK[4],
        furniture=(Fixture(name="Pantry shelves", appearance=graphics.pantry_shelves),),
        supply=entity_factories.health_potion,
    ),
}


@dataclass(frozen=True)
class RoomPlan:
    role: str
    furniture: tuple[Position, ...]
    supply: Position | None


def plan_kitchen_neighborhood(base_map: BaseMap, start: Position) -> dict[int, RoomPlan]:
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
        if not wall.has_doorway():
            continue
        x, y = wall.doorway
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
    pantry_plans: dict[int, RoomPlan] = {}
    for room_id in candidates:
        if room_id in stair_route:
            continue
        pantry = fit_room(base_map, rooms[room_id].tiles(), approaches[room_id], "pantry")
        if pantry is not None:
            pantry_plans[room_id] = pantry

    for kitchen_id in candidates:
        pantry_ids = [
            room_id for room_id in rooms[kitchen_id].connection_ids() & pantry_plans.keys()
            if distances[room_id] > distances[kitchen_id]
        ]
        if not pantry_ids:
            continue
        kitchen = fit_room(base_map, rooms[kitchen_id].tiles(), approaches[kitchen_id], "kitchen")
        if kitchen is None:
            continue
        pantry_id = min(pantry_ids, key=lambda room_id: (
            len(rooms[room_id].connection_ids()), rooms[room_id].area(), room_id
        ))
        return {kitchen_id: kitchen, pantry_id: pantry_plans[pantry_id]}

    if pantry_plans:
        room_id = next(iter(pantry_plans))
        return {room_id: pantry_plans[room_id]}
    return {}


def fit_room(
    base_map: BaseMap, tiles: frozenset[Position], approaches: set[Position], role: str
) -> RoomPlan | None:
    """Fit a straight wall run while keeping the room's free tiles connected."""
    recipe = RECIPES[role]
    available = tiles - approaches
    anchors = sorted(available, key=lambda tile: (tile[1], tile[0]))
    width, height = base_map.shape
    for dx, dy in CARDINAL:
        for x, y in anchors:
            run = tuple(
                (x + offset * abs(dy), y + offset * abs(dx))
                for offset in range(len(recipe.furniture))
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
            supply = front[0] if recipe.supply is not None else None
            if supply in approaches:
                continue
            return RoomPlan(role, run, supply)
    return None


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
