"""Door installation and actor-local navigation costs."""
from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from art_ids import SpriteId
from components.appearance import Appearance
from components.mechanism import DoorMechanism
from entity import Fixture
from maze.basemap import Position, Tile
from perception import sight_field

if TYPE_CHECKING:
    from entity import Actor
    from game_map import GameMap

DOOR_OPERATION_TICKS = 100
CAREFUL_OPERATION_TICKS = 50
CLOSED_DOOR_SOUND_COST = 4
CLOSED_DOOR_MEMORY_TICKS = 3000


def install_doors(floor: GameMap, *, migrating: bool = False) -> None:
    """Install deterministic fixtures in interior openings, preserving special fixtures."""
    fixtures = {(e.x, e.y) for e in floor.entities if isinstance(e, Fixture)}
    for x, y in np.argwhere(floor.base_map.tiles == Tile.DOOR):
        point = int(x), int(y)
        if point in fixtures or point in (floor.entry_location, floor.exit_location):
            continue
        occupied = floor.get_blocking_entity_at_location(*point) is not None
        if occupied and not migrating:
            raise ValueError(f"Occupied generated doorway at {point}")
        vertical = y > 0 and floor.base_map.tiles[x, y - 1] == Tile.WALL
        sprite = SpriteId.DOOR_VERTICAL if vertical else SpriteId.DOOR_HORIZONTAL
        door = DoorMechanism(is_open=occupied)
        fixture = Fixture(x=point[0], y=point[1], name="Door", appearance=Appearance(sprite),
                          mechanism=door, blocks_movement=not occupied)
        floor.add_entity(fixture)


def known_closed(actor: Actor) -> set[Position]:
    """Observed closed doors; unseen doors are optimistic except for animal memory."""
    floor = actor.gamemap
    if not floor.door_at:
        return set()
    visible = floor.visible if actor is floor.engine.player else sight_field(actor)
    closed = set()
    now = floor.local_time
    actor.known_closed_doors = {p: at for p, at in actor.known_closed_doors.items()
                                if now - at < CLOSED_DOOR_MEMORY_TICKS}
    for point, door in floor.door_at.items():
        if visible[point]:
            if door.is_open:
                actor.known_closed_doors.pop(point, None)
            else:
                closed.add(point)
                if not actor.can_operate_doors:
                    actor.known_closed_doors[point] = now
    return closed if actor.can_operate_doors else set(actor.known_closed_doors)


def route_cost(actor: Actor) -> NDArray[np.int8]:
    cost = np.array(actor.gamemap.walkable, dtype=np.int8)
    for point in known_closed(actor):
        if cost[point]:
            cost[point] = 2 if actor.can_operate_doors else 0
    return cost


def blocking_for_routes(actor: Actor) -> set[Position]:
    """Current occupants, excluding operable fixtures whose costs are actor-local."""
    floor = actor.gamemap
    return {(e.x, e.y) for e in floor.entities if e.blocks_movement and e is not actor
            and not (isinstance(e, Fixture) and isinstance(e.mechanism, DoorMechanism))}
