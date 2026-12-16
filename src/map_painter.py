"""Paint a retained floor plan for the tcod console renderer."""
from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from art_ids import SpriteId, WallMaterial
import graphics
from maze.basemap import BaseMap, Tile
import tile_types

if TYPE_CHECKING:
    from room_plans import RoomStyle


def paint_terrain(base_map: BaseMap, room_styles: dict[int, RoomStyle]) -> NDArray:
    """Build the light and dark terrain graphics after loading the tcod tileset."""
    terrain = np.full(base_map.shape, tile_types.DEFAULT, order="F")
    floor_glyphs = {room_id: graphics.FLOORS[style.floor] for room_id, style in room_styles.items()}
    wall_glyphs = {room_id: graphics.WALLS[style.wall] for room_id, style in room_styles.items()}
    room_grid = _paint_floors(base_map, terrain, floor_glyphs)
    _paint_doors(base_map, room_grid, terrain, floor_glyphs)
    _paint_walls(base_map, room_grid, terrain, wall_glyphs)
    return terrain


def _paint_floors(
    base_map: BaseMap,
    terrain: NDArray,
    floor_glyphs: dict[int, graphics.TerrainGlyphs],
) -> NDArray:
    """Paint the dungeon with floor tiles appropriate to each room."""
    map_shape = base_map.shape
    room_grid = np.zeros(map_shape, dtype=np.intp)
    for room in base_map.rooms:
        glyphs = floor_glyphs[room.id]
        tiles = base_map.tiles
        WALL = Tile.WALL
        for x, y in room.tiles():
            left = x > 0 and tiles[x - 1, y] != WALL
            above = y > 0 and tiles[x, y - 1] != WALL
            right = x + 1 < map_shape[0] and tiles[x + 1, y] != WALL
            below = y + 1 < map_shape[1] and tiles[x, y + 1] != WALL
            code = glyphs.pick(left=left, above=above, right=right, below=below)
            terrain[x, y] = tile_types.terrain(code)
            room_grid[x, y] = room.id
    return room_grid


def _paint_doors(
    base_map: BaseMap,
    room_grid: NDArray,
    terrain: NDArray,
    floor_glyphs: dict[int, graphics.TerrainGlyphs],
) -> None:
    WALL = Tile.WALL
    DOOR = Tile.DOOR
    for wall in base_map.walls:
        if not wall.has_doorway():
            continue
        # Is it a vertical or horizontal door?
        # Every door must have either walls above and below, or left and right.
        x, y = wall.doorway
        if base_map.tiles[x, y - 1] == WALL:
            assert base_map.tiles[x, y + 1] == WALL
            assert base_map.tiles[x - 1, y] != WALL
            assert base_map.tiles[x + 1, y] != WALL
            # Vertical door: use adjoining tile left & right
            left_room_id = room_grid[x - 1, y]
            left_glyphs = floor_glyphs[left_room_id]
            right_room_id = room_grid[x + 1, y]
            right_glyphs = floor_glyphs[right_room_id]
            left_code = left_glyphs.pick(left=True, right=True)
            right_code = right_glyphs.pick(left=True, right=True)
            pass_code = graphics.adjoin(left_code, right_code)
            if base_map.tiles[x, y] == DOOR:
                # doorway
                door_code = graphics.composite(pass_code, graphics.sprite_glyph(SpriteId.DOOR_VERTICAL))
                terrain[x, y] = tile_types.terrain(door_code)
            else:
                # open passageway
                terrain[x, y] = tile_types.terrain(pass_code)
        elif base_map.tiles[x - 1, y] == WALL:
            assert base_map.tiles[x + 1, y] == WALL
            assert base_map.tiles[x, y - 1] != WALL
            assert base_map.tiles[x, y + 1] != WALL
            # Horizontal door: use lower tile
            below_room_id = room_grid[x, y + 1]
            glyphs = floor_glyphs[below_room_id]
            pass_code = glyphs.pick(above=True, below=True)
            if base_map.tiles[x, y] == DOOR:
                # doorway
                door_code = graphics.composite(pass_code, graphics.sprite_glyph(SpriteId.DOOR_HORIZONTAL))
                terrain[x, y] = tile_types.terrain(door_code)
            else:
                # open passageway
                terrain[x, y] = tile_types.terrain(pass_code)


def _paint_walls(
    base_map: BaseMap,
    room_grid: NDArray,
    terrain: NDArray,
    wall_glyphs: dict[int, graphics.TerrainGlyphs],
) -> None:
    """
    Paint all the wall tiles on this map.
    Use the style defined by the adjoining room.
    """
    width, height = base_map.shape
    WALL = Tile.WALL
    tiles = base_map.tiles
    # Simplify the wall-painting logic by munging the room grid, in which all
    # wall squares are currently zero. Our quasi-isometric perspective means
    # that horizontal walls take their style from the room below. We will
    # fill each zero square with the value from the row above, and this way we
    # don't have to worry so much about corners and T-pieces.
    smear_grid = np.zeros_like(room_grid)
    for y in range(height):
        for x in range(width):
            if room_grid[x, y]:
                smear_grid[x, y] = room_grid[x, y]
            elif y + 1 < height:
                smear_grid[x, y] = room_grid[x, y + 1]
    room_grid = smear_grid
    outer_glyphs = graphics.WALLS[WallMaterial.BRICK_4]

    for x, y in np.ndindex(width, height):
        if base_map.tiles[x, y] != WALL:
            continue
        left = x > 0 and tiles[x - 1, y] == WALL
        above = y > 0 and tiles[x, y - 1] == WALL
        right = x + 1 < width and tiles[x + 1, y] == WALL
        below = y + 1 < height and tiles[x, y + 1] == WALL

        mono_style = room_grid[x, y]
        left_style = room_grid[x - 1, y] if x > 0 else 0
        right_style = room_grid[x + 1, y] if x + 1 < width else 0
        if mono_style:
            # associated with a single room
            code = wall_glyphs[mono_style].pick(
                left=left, above=above, right=right, below=below
            )
            terrain[x, y] = tile_types.terrain(code)
        elif left_style and right_style:
            # a wall adjoining two rooms
            l_glyphs = wall_glyphs[left_style]
            r_glyphs = wall_glyphs[right_style]
            l_code = l_glyphs.pick(left=left, above=above, right=right, below=below)
            r_code = r_glyphs.pick(left=left, above=above, right=right, below=below)
            wall_code = graphics.adjoin(l_code, r_code)
            terrain[x, y] = tile_types.terrain(wall_code)
        elif right_style:
            # outer wall on left side of tower
            l_code = outer_glyphs.pick(left=left, above=above, right=right, below=below)
            r_glyphs = wall_glyphs[right_style]
            r_code = r_glyphs.pick(left=left, above=above, right=right, below=below)
            wall_code = graphics.adjoin(l_code, r_code)
            terrain[x, y] = tile_types.terrain(wall_code)
        elif left_style:
            # outer wall on right side of tower
            r_code = outer_glyphs.pick(left=left, above=above, right=right, below=below)
            l_glyphs = wall_glyphs[left_style]
            l_code = l_glyphs.pick(left=left, above=above, right=right, below=below)
            wall_code = graphics.adjoin(l_code, r_code)
            terrain[x, y] = tile_types.terrain(wall_code)
        elif y > 0:
            # Outer wall below tower.
            code = outer_glyphs.pick(
                left=left, above=above, right=right, below=below
            )
            terrain[x, y] = tile_types.terrain(code)
