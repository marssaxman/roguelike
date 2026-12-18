"""Describe the rooms and routes of a floor before assigning their roles."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from maze.basemap import BaseMap, Position, Tile


SIDES = (("north", 0, -1), ("east", 1, 0), ("south", 0, 1), ("west", -1, 0))


@dataclass(frozen=True)
class Opening:
    neighbor: int | None  # None is the exterior door.
    position: Position
    approach: Position
    side: str
    kind: str


@dataclass(frozen=True)
class WallRun:
    side: str
    tiles: tuple[Position, ...]  # Interior floor tiles along this face.


@dataclass(frozen=True)
class RoomAnalysis:
    id: int
    tiles: frozenset[Position]
    bounds: tuple[Position, Position]  # Inclusive upper left and lower right.
    openings: tuple[Opening, ...]
    shared_walls_only: tuple[int, ...]
    exterior_wall_tiles: int
    wall_runs: tuple[WallRun, ...]
    from_arrival: int | None
    from_destination: int | None
    on_shortest_route: bool
    cuts_floor: bool
    cuts_journey: bool

    @property
    def size(self) -> Position:
        (left, top), (right, bottom) = self.bounds
        return right - left + 1, bottom - top + 1

    @property
    def degree(self) -> int:
        return sum(opening.neighbor is not None for opening in self.openings)


@dataclass(frozen=True)
class FloorAnalysis:
    arrival: Position
    destination: Position | None  # At the summit the destination is the whole far room.
    arrival_room: int
    destination_room: int
    rooms: dict[int, RoomAnalysis]
    shortest_route: tuple[int, ...]


def _tile_at(base_map: BaseMap, position: Position) -> Tile:
    x, y = position
    width, height = base_map.shape
    return base_map.tiles[position] if 0 <= x < width and 0 <= y < height else Tile.VOID


def _search(
    graph: dict[int, tuple[int, ...]], start: int, *, omit: int | None = None,
) -> tuple[dict[int, int], dict[int, int]]:
    distances = {start: 0}
    previous = {}
    pending = deque([start])
    while pending:
        room = pending.popleft()
        for neighbor in graph[room]:
            if neighbor != omit and neighbor not in distances:
                distances[neighbor] = distances[room] + 1
                previous[neighbor] = room
                pending.append(neighbor)
    return distances, previous


def _opening(
    base_map: BaseMap, tiles: frozenset[Position], position: Position, neighbor: int | None,
) -> Opening:
    kind = "exterior door" if neighbor is None else "door" if _tile_at(base_map, position) == Tile.DOOR else "passage"
    x, y = position
    for side, dx, dy in SIDES:
        approach = x - dx, y - dy
        if approach in tiles:
            return Opening(neighbor, position, approach, side, kind)
    raise ValueError(f"Opening at {position} has no approach in its room.")


def _wall_runs(
    base_map: BaseMap, tiles: frozenset[Position], reserved: set[Position],
) -> tuple[int, tuple[WallRun, ...]]:
    exterior = set()
    runs = []
    for side, dx, dy in SIDES:
        candidates = set()
        for x, y in tiles:
            wall = x + dx, y + dy
            if _tile_at(base_map, wall) != Tile.WALL:
                continue
            if _tile_at(base_map, (x + 2 * dx, y + 2 * dy)) == Tile.VOID:
                exterior.add(wall)
            if (x, y) not in reserved:
                candidates.add((x, y))

        # Run along the wall, starting at each gap or corner.
        step_x, step_y = abs(dy), abs(dx)
        for x, y in sorted(candidates):
            if (x - step_x, y - step_y) in candidates:
                continue
            run = []
            while (x, y) in candidates:
                run.append((x, y))
                x += step_x
                y += step_y
            runs.append(WallRun(side, tuple(run)))
    return len(exterior), tuple(runs)


def analyze_floor(base_map: BaseMap, *, exterior_door: Position | None = None) -> FloorAnalysis:
    """Measure a floor using actual openings. With no up stair, measure to the farthest room."""
    arrival, destination = base_map.entry, base_map.exit
    rooms = {room.id: room for room in sorted(base_map.rooms, key=lambda room: room.id)}
    tiles = {room_id: room.tiles() for room_id, room in rooms.items()}
    room_at = {point: room_id for room_id, room_tiles in tiles.items() for point in room_tiles}
    if arrival is None or arrival not in room_at:
        raise ValueError(f"Arrival {arrival} is not inside a room.")
    if destination is not None and destination not in room_at:
        raise ValueError(f"Destination {destination} is not inside a room.")
    arrival_room = room_at[arrival]

    openings: dict[int, list[Opening]] = {room_id: [] for room_id in rooms}
    for wall in base_map.walls:
        if wall.doorway is not None:
            openings[wall.a].append(_opening(base_map, tiles[wall.a], wall.doorway, wall.b))
            openings[wall.b].append(_opening(base_map, tiles[wall.b], wall.doorway, wall.a))
    # The exterior door belongs to the floor boundary rather than the room graph.
    if exterior_door is not None:
        opening = _opening(base_map, tiles[arrival_room], exterior_door, None)
        if opening.approach != arrival or _tile_at(base_map, exterior_door) != Tile.WALL:
            raise ValueError(f"Exterior door {exterior_door} does not meet arrival {arrival}.")
        openings[arrival_room].append(opening)

    graph = {
        room_id: tuple(sorted({edge.neighbor for edge in edges if edge.neighbor is not None}))
        for room_id, edges in openings.items()
    }
    arrivals, previous = _search(graph, arrival_room)
    destination_room = room_at[destination] if destination is not None else max(
        arrivals, key=lambda room_id: (arrivals[room_id], -room_id),
    )
    destinations, _ = _search(graph, destination_room)
    route = []
    if destination_room in arrivals:
        room_id = destination_room
        while room_id != arrival_room:
            route.append(room_id)
            room_id = previous[room_id]
        route.append(arrival_room)

    analysis = {}
    for room_id, room in rooms.items():
        room_tiles = tiles[room_id]
        xs, ys = zip(*room_tiles)
        edges = tuple(sorted(openings[room_id], key=lambda edge: (edge.neighbor or 0, edge.position)))
        reserved = {edge.approach for edge in edges} | {arrival}
        if destination is not None:
            reserved.add(destination)
        exterior, runs = _wall_runs(base_map, room_tiles, reserved)

        neighbors = graph[room_id]
        reachable_without_room = _search(graph, neighbors[0], omit=room_id)[0] if neighbors else {}
        cuts_floor = any(neighbor not in reachable_without_room for neighbor in neighbors)
        cuts_journey = (
            cuts_floor and room_id in route[1:-1]
            and destination_room not in _search(graph, arrival_room, omit=room_id)[0]
        )
        from_arrival = arrivals.get(room_id)
        from_destination = destinations.get(room_id)
        analysis[room_id] = RoomAnalysis(
            room_id, room_tiles, ((min(xs), min(ys)), (max(xs), max(ys))), edges,
            tuple(sorted(room.neighbor_ids() - set(neighbors))), exterior, runs,
            from_arrival, from_destination,
            from_arrival is not None and from_destination is not None
            and from_arrival + from_destination == arrivals.get(destination_room),
            cuts_floor, cuts_journey,
        )
    return FloorAnalysis(arrival, destination, arrival_room, destination_room, analysis, tuple(reversed(route)))
