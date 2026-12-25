from __future__ import annotations

from typing import Dict, List, Tuple, TYPE_CHECKING

import numpy as np

from art_ids import FloorMaterial, WallMaterial
import entity_factories
from entity import Actor
from game_map import GameMap
from generation_seeds import GenerationSeeds, Stream
from floor_analysis import FloorAnalysis, analyze_floor
from furnishing import furnish_floor
from household.environment import build_environment
from household.security import add_station, security_prototype
from maze import basemap
from room_plans import RoomStyle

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

# Security entries determine how many positions to fill. The security stream
# chooses the combat archetype independently for each occupied position.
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
    security_rng: np.random.Generator,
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
    cells = eligible_cells(dungeon, room.tiles())
    for entity in monsters + items:
        if not cells:
            break
        x, y = cells.pop(int(rng.integers(len(cells))))
        if isinstance(entity, Actor) and entity.security:
            entity = security_prototype(security_rng)
        entity.spawn(dungeon, x, y)


def eligible_cells(dungeon: GameMap, tiles: frozenset[basemap.Position]) -> list[basemap.Position]:
    reserved = {(entity.x, entity.y) for entity in dungeon.entities}
    return [point for point in sorted(tiles)
            if dungeon.walkable[point] and point not in reserved
            and point not in (dungeon.entry_location, dungeon.exit_location)]


def populate_rooms(
    dungeon: GameMap,
    rooms: List[basemap.Room],
    floor: int,
    seeds: GenerationSeeds,
    *, exterior_door: basemap.Position | None,
    analysis: FloorAnalysis,
) -> None:
    """Populate all of these rooms with appropriate entities for the level."""
    rng = seeds.rng(Stream.POPULATION, floor=floor)
    security_rng = seeds.rng(Stream.SECURITY, floor=floor, key=(4,))
    # Place stairs first so other entities have to make way for them
    if dungeon.exit_location:
        x, y = dungeon.exit_location
        entity_factories.upward_stairs.spawn(dungeon, x, y)
    else:
        # this must be Bob's lair, at the top of the tower
        populate_lair(dungeon, analysis, rng)
    if exterior_door is not None:
        entity_factories.door_outside.spawn(dungeon, *exterior_door)
    elif dungeon.entry_location is not None:
        entity_factories.downward_stairs.spawn(dungeon, *dungeon.entry_location)
    quiet_rooms: set[basemap.Room] = set()
    if floor == 1:
        entrance_rooms = {room for room in rooms if dungeon.entry_location in room.tiles()}
        quiet_rooms = entrance_rooms.copy()
        other_rooms = [room for room in rooms if room not in quiet_rooms]
        quiet_target = round((len(rooms) - len(entrance_rooms)) / 3)
        quiet_count = min(quiet_target, len(other_rooms))
        for index in rng.choice(len(other_rooms), size=quiet_count, replace=False):
            quiet_rooms.add(other_rooms[index])

    for room in rooms:
        place_entities(room, dungeon, floor, rng, security_rng=security_rng, spawn_monsters=room not in quiet_rooms)


def populate_lair(
    dungeon: GameMap,
    analysis: FloorAnalysis,
    rng: np.random.Generator,
) -> None:
    # Bob's savings belong in the farthest room on the summit.
    cells = eligible_cells(dungeon, analysis.rooms[analysis.destination_room].tiles)
    if not cells:
        raise ValueError("No clear floor for Bob's life savings in the summit destination")
    entity_factories.amulet_of_yendor.spawn(dungeon, *cells[int(rng.integers(len(cells)))])

def style_rooms(
    base_map: basemap.BaseMap,
    rng: np.random.Generator,
) -> dict[int, RoomStyle]:
    floor_materials = tuple(FloorMaterial)
    wall_materials = tuple(WallMaterial)
    room_styles = {}
    for room in sorted(base_map.rooms, key=lambda room: room.id):
        floor = floor_materials[rng.integers(len(floor_materials))]
        wall = wall_materials[rng.integers(len(wall_materials))]
        room_styles[room.id] = RoomStyle(floor, wall)
    return room_styles


def generate_dungeon(
    base_map: basemap.BaseMap,
    engine: Engine,
    floor: int,
    *,
    seeds: GenerationSeeds,
    exterior_door: basemap.Position | None = None,
    household_demo: bool = False,
) -> GameMap:
    """Generate a new dungeon map."""
    analysis = analyze_floor(base_map, exterior_door=exterior_door)
    furnished = furnish_floor(analysis, seeds, floor)
    dungeon = GameMap(engine, base_map, furnished_rooms=furnished.rooms)
    dungeon.room_styles = style_rooms(base_map, seeds.rng(Stream.DECORATION, floor=floor))

    # Get only the non-corridor rooms.
    rooms = sorted((room for room in base_map.rooms if not room.is_corridor()), key=lambda room: room.id)
    # Populate each room with appropriate entities.
    populate_rooms(
        dungeon, rooms, floor=floor, seeds=seeds, exterior_door=exterior_door, analysis=analysis,
    )
    if base_map.exit is not None and not household_demo:
        add_station(dungeon, furnished, seeds.rng(Stream.SECURITY, floor=floor))
    if base_map.exit is not None or household_demo:
        dungeon.household_environment = build_environment(dungeon, furnished)

    from doors import install_doors
    install_doors(dungeon)
    return dungeon
