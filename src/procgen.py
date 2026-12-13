from __future__ import annotations

from typing import Dict, Iterator, List, Tuple, TYPE_CHECKING
from dataclasses import dataclass

import tcod
import numpy as np

import entity_factories
from game_map import GameMap
import tile_types
import maze.create
from maze import basemap
import graphics
from room_plans import RECIPES, RoomPlan, plan_kitchen_neighborhood

if TYPE_CHECKING:
    from engine import Engine
    from entity import Entity

max_items_by_floor = [
    (1, 1),
    (4, 2),
 ]

max_monsters_by_floor = [
    (1, 2),
    (4, 3),
    (6, 5),
 ]

item_chances: Dict[int, List[Tuple[Entity, int]]] = {
    0: [
        (entity_factories.health_potion, 35),
        (entity_factories.confusion_scroll, 5),
        (entity_factories.Death_Scroll, 2),
    ],
    2: [(entity_factories.confusion_scroll, 10), (entity_factories.Death_Scroll, 10)],
    3: [(entity_factories.Death_Scroll, 25), (entity_factories.sword, 5)],
    5: [(entity_factories.fireball_scroll, 25), (entity_factories.chain_mail, 15)],
}

enemy_chances: Dict[int, List[Tuple[Entity, int]]] = {
    0:[
        (entity_factories.orc, 80),
        (entity_factories.rat, 100),
        (entity_factories.silly, 0),
        (entity_factories.archer, 50)
    ],
    2:[(entity_factories.troll, 15), (entity_factories.soldier, 15)],
    4:[
        (entity_factories.troll, 20),
        (entity_factories.armored_rat, 60),
        (entity_factories.rat, 40),
        (entity_factories.orc, 30)
    ],
    5:[(entity_factories.troll, 60),
        (entity_factories.giant, 5),
        (entity_factories.soldier, 30),
        (entity_factories.rat, 0),
        (entity_factories.orc, 0)
    ],
    7:[(entity_factories.giant, 10)]
}


def get_max_value_for_floor(
    weighted_chances_by_floor: List[Tuple[int, int]], floor: int
 ) -> int:
    current_value = 0

    for floor_minimum, value in weighted_chances_by_floor:
        if floor_minimum > floor:
            break
        else:
            current_value = value
    return current_value
def get_entities_at_random(
    weighted_chances_by_floor: Dict[int, List[Tuple[Entity, int]]],
    number_of_entities: int,
    floor: int,
    rng: np.random.Generator
 ) -> List[Entity]:
    entity_weighted_chances = {}
    for key, values in weighted_chances_by_floor.items():
        if key > floor:
            break
        else:
            for value in values:
                entity = value[0]
                weighted_chance = value[1]

                entity_weighted_chances[entity] = weighted_chance

    entities = list(entity_weighted_chances.keys())
    entity_chance_weights = list(entity_weighted_chances.values())

    # get p-values by dividing each value by the sum of the weights
    total_weight = np.sum(entity_chance_weights)
    entity_probabilities = np.divide(entity_chance_weights, total_weight)
    chosen_entities = rng.choice(
        entities, size=number_of_entities, p=entity_probabilities
    )
    return chosen_entities.tolist()


def place_entities(
    room: basemap.Room,
    dungeon: GameMap,
    floor_number: int,
    rng: np.random.Generator,
    *,
    spawn_monsters: bool = True,
) -> None:
    number_of_monsters = 0
    if spawn_monsters:
        number_of_monsters = rng.integers(
            1, get_max_value_for_floor(max_monsters_by_floor, floor_number),
            endpoint=True,
        )
    number_of_items = rng.integers(
        0, get_max_value_for_floor(max_items_by_floor, floor_number),
        endpoint=True
    )
    monsters: List[Entity] = get_entities_at_random(
        enemy_chances, number_of_monsters, floor_number, rng
    )
    items: List[Entity] = get_entities_at_random(
        item_chances, number_of_items, floor_number, rng
    )
    for entity in monsters + items:
        x, y = room.random_location(rng)
        if (x, y) == dungeon.starting_location:
            continue
        if not any(entity.x == x and entity.y == y for entity in dungeon.entities):
            entity.spawn(dungeon, x, y)


def populate_rooms(
    dungeon: GameMap,
    rooms: List[basemap.Room],
    floor: int,
    rng: np.random.Generator,
) -> None:
    """Populate all of these rooms with appropriate entities for the level."""
    # Place stairs first so other entities have to make way for them
    if dungeon.exit_location:
        x, y = dungeon.exit_location
        entity_factories.upward_stairs.spawn(dungeon, x, y)
    else:
        # this must be Bob's lair, at the top of the tower
        populate_lair(dungeon, rooms, rng)
    if dungeon.entry_location:
        x, y = dungeon.entry_location
        if floor > 1:
            entity_factories.downward_stairs.spawn(dungeon, x, y)
        else:
            entity_factories.door_outside.spawn(dungeon, x, y)
    quiet_rooms: set[basemap.Room] = set()
    if floor == 1:
        entrance_rooms = {room for room in rooms if dungeon.starting_location in room.tiles()}
        planned_rooms = {room for room in rooms if room.id in dungeon.room_plans}
        quiet_rooms = entrance_rooms | planned_rooms
        other_rooms = [room for room in rooms if room not in quiet_rooms]
        quiet_target = round((len(rooms) - len(entrance_rooms)) / 3)
        quiet_count = max(0, quiet_target - len(planned_rooms))
        for index in rng.choice(len(other_rooms), size=quiet_count, replace=False):
            quiet_rooms.add(other_rooms[index])

    for room in rooms:
        plan = dungeon.room_plans.get(room.id)
        if plan is None:
            place_entities(room, dungeon, floor, rng, spawn_monsters=room not in quiet_rooms)
            continue
        recipe = RECIPES[plan.role]
        for fixture, position in zip(recipe.furniture, plan.furniture):
            fixture.spawn(dungeon, *position)
        if recipe.supply is not None and plan.supply is not None:
            recipe.supply.spawn(dungeon, *plan.supply)


def populate_lair(
    dungeon: GameMap,
    rooms: List[basemap.Room],
    rng: np.random.Generator
):
    # Take Bob's savings in the room furthest from the stairs.
    # We know there are only three rooms in the lair, so the room which does
    # not have the stairs, and has only one connection, must be the one.
    arrival = dungeon.starting_location or dungeon.entry_location
    for room in rooms:
        if arrival in room.tiles():
            continue
        if room.connections and len(room.connections) > 1:
            continue
        x, y = room.random_location(rng)
        entity_factories.amulet_of_yendor.spawn(dungeon, x, y)
        break


@dataclass
class RoomStyle:
    floor_glyphs: graphics.FloorTiles
    wall_glyphs: graphics.WallTiles


def style_rooms(
    base_map: maze.basemap.BaseMap,
    room_plans: dict[int, RoomPlan],
    rng: np.random.Generator,
):
    room_styles: Dict[int, RoomStyle] = dict()
    for room in base_map.rooms:
        floor_style = rng.integers(0, len(graphics.FLOORS))
        floor_glyphs = graphics.FLOORS[floor_style]
        wall_style = rng.integers(0, len(graphics.WALLS))
        wall_glyphs = graphics.WALLS[wall_style]
        plan = room_plans.get(room.id)
        if plan is not None:
            recipe = RECIPES[plan.role]
            floor_glyphs = recipe.floor_tiles
            wall_glyphs = recipe.wall_tiles
        room_styles[room.id] = RoomStyle(
            floor_glyphs=floor_glyphs,
            wall_glyphs=wall_glyphs
        )
    return room_styles

def paint_floors(
    base_map: maze.basemap.BaseMap,
    dungeon: GameMap,
    room_styles: Dict[int, RoomStyle],
    rng: np.random.Generator,
):
    """Paint the dungeon with floor tiles appropriate to each room."""
    map_shape = base_map.shape
    out = np.zeros_like(base_map.tiles, dtype=np.uint)
    for room in base_map.rooms:
        glyphs = room_styles[room.id].floor_glyphs
        tiles = base_map.tiles
        WALL = basemap.Tile.WALL
        for x, y in room.tiles():
            left = x > 0 and tiles[x-1, y] != WALL
            above = y > 0 and tiles[x, y-1] != WALL
            right = (x+1) < map_shape[0] and tiles[x+1, y] != WALL
            below = (y+1) < map_shape[1] and tiles[x, y+1] != WALL
            code = glyphs.pick(left=left, above=above, right=right, below=below)
            dungeon.tiles[x,y] = tile_types.floor(code)
            out[x, y] = room.id
    return out

def paint_doors(
    base_map: maze.basemap.BaseMap,
    room_grid,
    dungeon: GameMap,
    room_styles: Dict[int, RoomStyle],
    rng: np.random.Generator,
):
    WALL = basemap.Tile.WALL
    DOOR = basemap.Tile.DOOR
    for wall in base_map.walls:
        if not wall.has_doorway():
            continue
        # Is it a vertical or horizontal door?
        # Every door must have either walls above and below, or left and right.
        x, y = wall.doorway
        if base_map.tiles[x, y-1] == WALL:
            assert base_map.tiles[x, y+1] == WALL
            assert base_map.tiles[x-1, y] != WALL
            assert base_map.tiles[x+1, y] != WALL
            # Vertical door: use adjoining tile left & right
            left_room_id = room_grid[x-1, y]
            left_glyphs = room_styles[left_room_id].floor_glyphs
            right_room_id = room_grid[x+1, y]
            right_glyphs = room_styles[right_room_id].floor_glyphs
            left_code = left_glyphs.pick(left=True, right=True)
            right_code = right_glyphs.pick(left=True, right=True)
            pass_code = graphics.adjoin(left_code, right_code)
            if base_map.tiles[x,y] == DOOR:
                # doorway
                door_code = graphics.composite(pass_code, graphics.DOOR_V)
                dungeon.tiles[x,y] = tile_types.door(door_code)
            else:
                # open passageway
                dungeon.tiles[x,y] = tile_types.floor(pass_code)
        elif base_map.tiles[x-1, y] == WALL:
            assert base_map.tiles[x+1, y] == WALL
            assert base_map.tiles[x, y-1] != WALL
            assert base_map.tiles[x, y+1] != WALL
            # Horizontal door: use lower tile
            below_room_id = room_grid[x, y+1]
            glyphs = room_styles[below_room_id].floor_glyphs
            pass_code = glyphs.pick(above=True, below=True)
            if base_map.tiles[x,y] == DOOR:
                # doorway
                door_code = graphics.composite(pass_code, graphics.DOOR_H)
                dungeon.tiles[x,y] = tile_types.door(door_code)
            else:
                # open passageway
                dungeon.tiles[x,y] = tile_types.floor(pass_code)

def paint_walls(
    base_map: maze.basemap.BaseMap,
    room_grid,
    dungeon: GameMap,
    room_styles: Dict[int, RoomStyle],
    rng: np.random.Generator,
):
    """
    Paint all the wall tiles on this map.
    Use the style defined by the adjoining room.
    """
    map_shape = room_grid.shape
    assert map_shape == base_map.tiles.shape
    assert map_shape == dungeon.tiles.shape
    WALL = basemap.Tile.WALL
    tiles = base_map.tiles
    # Simplify the wall-painting logic by munging the room grid, in which all
    # wall squares are currently zero. Our quasi-isometric perspective means
    # that horizontal walls take their style from the room below. We will
    # fill each zero square with the value from the row above, and this way we
    # don't have to worry so much about corners and T-pieces.
    smear_grid = np.zeros_like(room_grid)
    for y in range(map_shape[1]):
        for x in range(map_shape[0]):
            if room_grid[x,y]:
                smear_grid[x,y] = room_grid[x,y]
            elif (y+1)<map_shape[1]:
                smear_grid[x,y] = room_grid[x,y+1]
    room_grid = smear_grid
    outer_glyphs = graphics.WALL_BRICK[3]

    for x, y in np.ndindex(map_shape):
        if base_map.tiles[x, y] != WALL:
            continue
        left = x > 0 and tiles[x-1, y] == WALL
        above = y > 0 and tiles[x, y-1] == WALL
        right = (x+1) < map_shape[0] and tiles[x+1, y] == WALL
        below = (y+1) < map_shape[1] and tiles[x, y+1] == WALL

        mono_style = room_grid[x,y]
        left_style = room_grid[x-1,y] if x > 0 else 0
        right_style = room_grid[x+1,y] if (x+1) < map_shape[0] else 0
        if mono_style:
            # associated with a single room
            code = room_styles[mono_style].wall_glyphs.pick(
                left=left, above=above, right=right, below=below
            )
            dungeon.tiles[x,y] = tile_types.wall(code)
        elif left_style and right_style:
            # a wall adjoining two rooms
            l_glyphs = room_styles[left_style].wall_glyphs
            r_glyphs = room_styles[right_style].wall_glyphs
            l_code = l_glyphs.pick(left=left, above=above, right=right, below=below)
            r_code = r_glyphs.pick(left=left, above=above, right=right, below=below)
            wall_code = graphics.adjoin(l_code, r_code)
            dungeon.tiles[x,y] = tile_types.wall(wall_code)
        elif right_style:
            # outer wall on left side of tower
            l_code = outer_glyphs.pick(left=left, above=above, right=right, below=below)
            r_glyphs = room_styles[right_style].wall_glyphs
            r_code = r_glyphs.pick(left=left, above=above, right=right, below=below)
            wall_code = graphics.adjoin(l_code, r_code)
            dungeon.tiles[x,y] = tile_types.wall(wall_code)
        elif left_style:
            # outer wall on right side of tower
            r_code = outer_glyphs.pick(left=left, above=above, right=right, below=below)
            l_glyphs = room_styles[left_style].wall_glyphs
            l_code = l_glyphs.pick(left=left, above=above, right=right, below=below)
            wall_code = graphics.adjoin(l_code, r_code)
            dungeon.tiles[x,y] = tile_types.wall(wall_code)
        elif y > 0:
            #outer wall below tower
            code = outer_glyphs.pick(
                left=left, above=above, right=right, below=below
            )
            dungeon.tiles[x,y] = tile_types.wall(code)



def generate_dungeon(
    base_map: maze.basemap.BaseMap,
    engine: Engine,
    floor: int,
) -> GameMap:
    """Generate a new dungeon map."""
    rng = engine.rng
    map_shape = base_map.shape
    dungeon = GameMap(engine, map_shape)
    dungeon.entry_location = base_map.entry
    dungeon.exit_location = base_map.exit

    if floor == 1 and dungeon.entry_location is not None:
        # The outside door is in a horizontal wall, one tile from the landing.
        x, y = dungeon.entry_location
        if dungeon.in_bounds(x, y + 1) and base_map.tiles[x, y + 1] == basemap.Tile.FLOOR:
            dungeon.starting_location = (x, y + 1)
        else:
            assert y > 0 and base_map.tiles[x, y - 1] == basemap.Tile.FLOOR
            dungeon.starting_location = (x, y - 1)

    if floor == 1 and dungeon.starting_location is not None:
        dungeon.room_plans = plan_kitchen_neighborhood(base_map, dungeon.starting_location)

    room_styles = style_rooms(base_map, dungeon.room_plans, rng=rng)
    room_grid = paint_floors(
        base_map=base_map,
        dungeon=dungeon,
        room_styles=room_styles,
        rng=rng
    )
    paint_doors(
        base_map=base_map,
        room_grid=room_grid,
        dungeon=dungeon,
        room_styles=room_styles,
        rng=rng
    )
    paint_walls(
        base_map=base_map,
        room_grid=room_grid,
        dungeon=dungeon,
        room_styles=room_styles,
        rng=rng
    )

    # Get only the non-corridor rooms.
    rooms = [r for r in base_map.rooms if not r.is_corridor()]
    # Populate each room with appropriate entities.
    populate_rooms(dungeon, rooms, floor=floor, rng=rng)

    return dungeon
