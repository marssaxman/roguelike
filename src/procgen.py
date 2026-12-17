from __future__ import annotations

from typing import Dict, List, Tuple, TYPE_CHECKING

import numpy as np

from art_ids import FloorMaterial, WallMaterial
import entity_factories
from game_map import GameMap
from generation_seeds import GenerationSeeds, Stream
from maze import basemap
from room_plans import RECIPES, RoomPlan, RoomStyle, plan_kitchen_neighborhood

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

    # The tables give prototypes their sampling order. Updating a weight keeps that position.
    entities = list(entity_weighted_chances)
    entity_chance_weights = list(entity_weighted_chances.values())

    # get p-values by dividing each value by the sum of the weights
    total_weight = np.sum(entity_chance_weights)
    entity_probabilities = np.divide(entity_chance_weights, total_weight)
    chosen_indices = rng.choice(
        len(entities), size=number_of_entities, p=entity_probabilities
    )
    return [entities[index] for index in chosen_indices]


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
        number_of_monsters = int(
            rng.integers(
                1, get_max_value_for_floor(max_monsters_by_floor, floor_number),
                endpoint=True,
            )
        )
    number_of_items = int(
        rng.integers(
            0, get_max_value_for_floor(max_items_by_floor, floor_number),
            endpoint=True,
        )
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


def style_rooms(
    base_map: basemap.BaseMap,
    room_plans: dict[int, RoomPlan],
    rng: np.random.Generator,
) -> dict[int, RoomStyle]:
    floor_materials = tuple(FloorMaterial)
    wall_materials = tuple(WallMaterial)
    room_styles = {}
    for room in sorted(base_map.rooms, key=lambda room: room.id):
        # Keep the same RNG draws for rooms whose recipes override the materials.
        floor = floor_materials[rng.integers(len(floor_materials))]
        wall = wall_materials[rng.integers(len(wall_materials))]
        plan = room_plans.get(room.id)
        room_styles[room.id] = (
            RoomStyle(floor, wall) if plan is None else RECIPES[plan.role].style
        )
    return room_styles


def generate_dungeon(
    base_map: basemap.BaseMap,
    engine: Engine,
    floor: int,
    *,
    seeds: GenerationSeeds,
) -> GameMap:
    """Generate a new dungeon map."""
    dungeon = GameMap(engine, base_map)

    if floor == 1 and dungeon.entry_location is not None:
        # The outside door is in a horizontal wall, one tile from the landing.
        x, y = dungeon.entry_location
        if dungeon.in_bounds(x, y + 1) and base_map.tiles[x, y + 1] == basemap.Tile.FLOOR:
            dungeon.starting_location = (x, y + 1)
        else:
            assert y > 0 and base_map.tiles[x, y - 1] == basemap.Tile.FLOOR
            dungeon.starting_location = (x, y - 1)

    if floor == 1 and dungeon.starting_location is not None:
        dungeon.room_plans = plan_kitchen_neighborhood(
            base_map, dungeon.starting_location, seeds.rng(Stream.ROOM_PLANNING, floor=floor),
        )

    dungeon.room_styles = style_rooms(base_map, dungeon.room_plans, seeds.rng(Stream.DECORATION, floor=floor))

    # Get only the non-corridor rooms.
    rooms = sorted((room for room in base_map.rooms if not room.is_corridor()), key=lambda room: room.id)
    # Populate each room with appropriate entities.
    populate_rooms(dungeon, rooms, floor=floor, rng=seeds.rng(Stream.POPULATION, floor=floor))

    return dungeon
