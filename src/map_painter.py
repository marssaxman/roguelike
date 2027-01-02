"""Choose artwork for room materials independently of the renderer."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from art_ids import FloorMaterial, Neighbors, SpriteId, WallMaterial
from maze.basemap import BaseMap, Position, Tile, TileGrid


@dataclass(frozen=True)
class RoomStyle:
    floor: FloorMaterial
    wall: WallMaterial


@dataclass(frozen=True, slots=True)
class MaterialTile:
    material: FloorMaterial | WallMaterial
    neighbors: Neighbors
    center: bool = False


@dataclass(frozen=True, slots=True)
class TerrainCell:
    base: MaterialTile
    right: MaterialTile | None = None
    # Orientation of an architectural door opening. Its fixture supplies live artwork.
    door: SpriteId | None = None


Terrain = dict[Position, TerrainCell]


def paint_terrain(base_map: BaseMap, room_styles: dict[int, RoomStyle]) -> Terrain:
    """Describe each cell's material, optional right half, and door orientation."""
    terrain: Terrain = {}
    room_grid = _paint_floors(base_map, terrain, room_styles)
    _paint_doors(base_map, room_grid, terrain, room_styles)
    _paint_walls(base_map, room_grid, terrain, room_styles)
    return terrain


def _neighbors(tiles: TileGrid, x: int, y: int, *, wall: bool) -> Neighbors:
    width, height = tiles.shape
    result = Neighbors(0)
    if x > 0 and (tiles[x - 1, y] == Tile.WALL) == wall:
        result |= Neighbors.WEST
    if y > 0 and (tiles[x, y - 1] == Tile.WALL) == wall:
        result |= Neighbors.NORTH
    if x + 1 < width and (tiles[x + 1, y] == Tile.WALL) == wall:
        result |= Neighbors.EAST
    if y + 1 < height and (tiles[x, y + 1] == Tile.WALL) == wall:
        result |= Neighbors.SOUTH
    return result


def _paint_floors(base_map: BaseMap, terrain: Terrain, styles: dict[int, RoomStyle]) -> NDArray[np.intp]:
    room_grid = np.zeros(base_map.shape, dtype=np.intp)
    for room in base_map.rooms:
        material = styles[room.id].floor
        tiles = room.tiles()
        if not tiles:
            continue
        xs, ys = zip(*tiles)
        # A half-tile midpoint won't match any square in an even dimension.
        center = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        for x, y in tiles:
            neighbors = _neighbors(base_map.tiles, x, y, wall=False)
            terrain[x, y] = TerrainCell(MaterialTile(material, neighbors, center=(x, y) == center))
            room_grid[x, y] = room.id
    return room_grid


def _paint_doors(
    base_map: BaseMap, room_grid: NDArray[np.intp], terrain: Terrain, styles: dict[int, RoomStyle],
) -> None:
    for wall in base_map.walls:
        doorway = wall.doorway
        if doorway is None:
            continue
        x, y = doorway
        has_door = base_map.tiles[x, y] == Tile.DOOR
        if base_map.tiles[x, y - 1] == Tile.WALL:
            assert base_map.tiles[x, y + 1] == Tile.WALL
            assert base_map.tiles[x - 1, y] != Tile.WALL
            assert base_map.tiles[x + 1, y] != Tile.WALL
            neighbors = Neighbors.WEST | Neighbors.EAST
            left = MaterialTile(styles[room_grid[x - 1, y]].floor, neighbors)
            right = MaterialTile(styles[room_grid[x + 1, y]].floor, neighbors)
            terrain[x, y] = TerrainCell(left, right, SpriteId.DOOR_VERTICAL if has_door else None)
        elif base_map.tiles[x - 1, y] == Tile.WALL:
            assert base_map.tiles[x + 1, y] == Tile.WALL
            assert base_map.tiles[x, y - 1] != Tile.WALL
            assert base_map.tiles[x, y + 1] != Tile.WALL
            neighbors = Neighbors.NORTH | Neighbors.SOUTH
            lower = MaterialTile(styles[room_grid[x, y + 1]].floor, neighbors)
            terrain[x, y] = TerrainCell(lower, door=SpriteId.DOOR_HORIZONTAL if has_door else None)


def _paint_walls(
    base_map: BaseMap, room_grid: NDArray[np.intp], terrain: Terrain, styles: dict[int, RoomStyle],
) -> None:
    width, height = base_map.shape
    tiles = base_map.tiles

    # A wall face belongs to the room immediately below it. Fill this in
    # before inspecting adjacent rooms at corners and junctions.
    wall_rooms = room_grid.copy()
    wall_rooms[:, :-1] = np.where(room_grid[:, :-1], room_grid[:, :-1], room_grid[:, 1:])
    outer = WallMaterial.BRICK_4

    for x, y in np.ndindex(width, height):
        if tiles[x, y] != Tile.WALL:
            continue
        neighbors = _neighbors(tiles, x, y, wall=True)
        lower_room = wall_rooms[x, y]
        left_room = wall_rooms[x - 1, y] if x > 0 else 0
        right_room = wall_rooms[x + 1, y] if x + 1 < width else 0
        if lower_room:
            terrain[x, y] = TerrainCell(MaterialTile(styles[lower_room].wall, neighbors))
        elif left_room or right_room:
            left = MaterialTile(styles[left_room].wall if left_room else outer, neighbors)
            right = MaterialTile(styles[right_room].wall if right_room else outer, neighbors)
            terrain[x, y] = TerrainCell(left, right)
        elif y > 0:
            terrain[x, y] = TerrainCell(MaterialTile(outer, neighbors))
