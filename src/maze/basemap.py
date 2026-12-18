from __future__ import annotations

from collections.abc import Iterator
from enum import Enum
import numpy as np
from numpy.typing import NDArray

Position = tuple[int, int]
TileGrid = NDArray[np.object_]


class Tile(Enum):
    VOID = 0,
    WALL = 1,
    FLOOR = 2,
    DOOR = 3,
    DEBUG = 4,


class Room:
    """A game region consisting of a contiguous set of floor tiles."""
    """A room with ID 0 represents the void, which cannot contain anything."""
    id: int
    _tiles: set[Position]
    _neighbor_ids: set[int]
    _connection_ids: set[int]
    neighbors: frozenset[Room] | None
    connections: frozenset[Room] | None

    def __init__(self, id: int) -> None:
        self.id = id
        self._tiles = set()
        self._neighbor_ids = set()
        self._connection_ids = set()
        # Builder will populate these when creating the BaseMap.
        self.neighbors = None
        self.connections = None

    # Public accessors
    def is_empty(self) -> bool:
        return 0 == len(self._tiles) if self.id else True

    def tiles(self) -> frozenset[Position]:
        return frozenset(self._tiles) if self.id else frozenset()

    def neighbor_ids(self) -> frozenset[int]:
        return frozenset(self._neighbor_ids) if self.id else frozenset()

    def connection_ids(self) -> frozenset[int]:
        return frozenset(self._connection_ids) if self.id else frozenset()

    def is_connected(self) -> int:
        return len(self._connection_ids) if self.id else False

    def is_corridor(self) -> bool:
        if not self.id or not self._tiles:
            return False
        first_x, first_y = next(iter(self._tiles))
        corr_h, corr_v = True, True
        for x, y in self._tiles:
            if x != first_x:
                corr_v = False
            if y != first_y:
                corr_h = False
        if corr_h == corr_v:
            return False
        if len(self._tiles) <= 4:
            return False
        return True

    def random_location(self, rng: np.random.Generator) -> Position:
        x, y = rng.choice(sorted(self._tiles))
        return int(x), int(y)

    def area(self) -> int:
        return len(self._tiles)

    # Internal manipulators for use by Builder
    def _add_tile(self, x: int, y: int) -> None:
        if self.id == 0:
            return
        self._tiles.add((x, y))

    def _add_neighbor(self, other_id: int) -> None:
        if self.id == 0:
            return
        assert other_id != self.id
        if other_id != 0:
            self._neighbor_ids.add(other_id)

    def _add_connection(self, other_id: int) -> None:
        if self.id == 0:
            return
        assert other_id != self.id
        if other_id != 0:
            assert other_id in self._neighbor_ids
            self._connection_ids.add(other_id)


class Wall:
    """Boundary between two rooms."""
    _a: int
    _b: int
    _tiles: set[Position]

    def __init__(self, a: int, b: int) -> None:
        self._a = a
        self._b = b
        self._tiles = set()
        self._doorway: Position | None = None

    @property
    def a(self) -> int:
        return self._a

    @property
    def b(self) -> int:
        return self._b

    def tiles(self) -> frozenset[Position]:
        return frozenset(self._tiles)

    def adjoins(self, id: int) -> bool:
        return self._a == id or self._b == id

    def has_doorway(self) -> bool:
        return self._doorway is not None

    @property
    def doorway(self) -> Position | None:
        return self._doorway

    def area(self) -> int:
        return len(self._tiles)

    # Internal manipulators for use by Builder
    def _add_tile(self, x: int, y: int) -> None:
        self._tiles.add((x, y))

    def _place_doorway(self, x: int, y: int) -> None:
        assert self._doorway is None
        assert (x,y) in self._tiles
        self._doorway = (x, y)


class BaseMap:
    def __init__(self, tiles: TileGrid, rooms: list[Room], walls: list[Wall]) -> None:
        self.tiles = tiles
        self.rooms = rooms
        self.walls = walls
        self.entry: Position | None = None  # Interior arrival tile, including on the ground floor.
        self.exit: Position | None = None

    @property
    def shape(self) -> tuple[int, int]:
        width, height = self.tiles.shape
        return int(width), int(height)



# Create and manipulate a base map for a game level.
# All mutation happens through calls to the builder.
# Returned objects are either copied or immutable.
class Builder:
    _rooms: dict[int, Room]
    _walls: dict[tuple[int, int], Wall]

    def __init__(self, shape: tuple[int, int]) -> None:
        self.map: TileGrid = np.full(shape, Tile.VOID, dtype=object)
        self._rooms = {0: Room(0)}
        self._walls = {}

    # Accessors for array-like properties
    @property
    def shape(self) -> tuple[int, int]:
        return self.width, self.height

    @property
    def width(self) -> int:
        return int(self.map.shape[0])

    @property
    def height(self) -> int:
        return int(self.map.shape[1])


    # Accessors for room graph objects
    def rooms(self) -> Iterator[Room]:
        for k, v in self._rooms.items():
            if k != 0:
                yield v

    def room_ids(self) -> frozenset[int]:
        return frozenset(r.id for r in self.rooms())

    def room(self, id: int) -> Room:
        return self._rooms[id]

    def wall_between(self, a_id: int, b_id: int) -> Wall:
        return self._walls[self._wall_key(a_id, b_id)]

    def walls_around(self, room_id: int) -> Iterator[Wall]:
        for w in self._walls.values():
            if w.adjoins(room_id):
                yield w


    # Mutators
    def place_floor(self, x: int, y: int, room_id: int) -> None:
        # If there was no floor here, place a tile.
        assert self.map[x, y] == Tile.VOID
        if not room_id:
            return
        self.map[x, y] = Tile.FLOOR
        self._get_room(room_id)._add_tile(x, y)

    def place_horz_wall(self, x: int, y: int, above_id: int, below_id: int) -> None:
        self._place_wall(x, y, above_id, below_id)

    def place_vert_wall(self, x: int, y: int, left_id: int, right_id: int) -> None:
        self._place_wall(x, y, left_id, right_id)

    def place_pillar(self, x: int, y: int) -> None:
        assert self.map[x, y] == Tile.VOID
        self.map[x, y] = Tile.WALL

    def open_door(self, x: int, y: int, a_id: int, b_id: int) -> None:
        self._open_wall(x, y, a_id, b_id, Tile.DOOR)

    def open_passage(self, x: int, y: int, a_id: int, b_id: int) -> None:
        self._open_wall(x, y, a_id, b_id, Tile.FLOOR)


    # Retrieve finished copy of contents
    def build(self) -> BaseMap:
        # Resolve inter-object references
        for room in self.rooms():
            n_objs = set()
            for n_id in room.neighbor_ids():
                n_objs.add(self._rooms[n_id])
            room.neighbors = frozenset(n_objs)
            c_objs = set()
            for c_id in room.connection_ids():
                c_objs.add(self._rooms[c_id])
            room.connections = frozenset(c_objs)
        return BaseMap(
            tiles=np.copy(self.map),
            rooms=list(self.rooms()),
            walls=list(self._walls.values())
        )


    # Internal methods
    def _get_room(self, room_id: int) -> Room:
        """This is the only way to create a Room instance."""
        if room_id not in self._rooms:
            self._rooms[room_id] = Room(room_id)
        return self._rooms[room_id]

    def _wall_key(self, a_id: int, b_id: int) -> tuple[int, int]:
        """Sort IDs consistently, so we only create one wall per pair."""
        return min(a_id, b_id), max(a_id, b_id)

    def _get_wall(self, a_id: int, b_id: int) -> Wall:
        """This is the only way to create a Wall instance."""
        # If either wall is the void, return a dummy throwaway wall.
        if a_id == 0 or b_id == 0:
            return Wall(a_id, b_id)
        assert a_id != b_id
        key = self._wall_key(a_id, b_id)
        if key not in self._walls:
            self._walls[key] = Wall(a_id, b_id)
        return self._walls[key]

    def _place_wall(self, x: int, y: int, a_id: int, b_id: int) -> None:
        assert self.map[x, y] == Tile.VOID
        self.map[x, y] = Tile.WALL
        self._get_room(a_id)._add_neighbor(b_id)
        self._get_room(b_id)._add_neighbor(a_id)
        self._get_wall(a_id, b_id)._add_tile(x, y)

    def _open_wall(self, x: int, y: int, a_id: int, b_id: int, tile_type: Tile) -> None:
        assert self.map[x, y] == Tile.WALL
        assert a_id in self._rooms
        assert b_id in self._rooms
        assert a_id in self._rooms[b_id]._neighbor_ids
        assert b_id in self._rooms[a_id]._neighbor_ids
        wall = self._get_wall(a_id, b_id)
        assert (x, y) in wall._tiles
        assert not wall.has_doorway()
        wall._place_doorway(x, y)
        self.map[x, y] = tile_type
        self._get_room(a_id)._add_connection(b_id)
        self._get_room(b_id)._add_connection(a_id)

