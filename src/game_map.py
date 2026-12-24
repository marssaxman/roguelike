from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator, Optional, Tuple, TYPE_CHECKING
from numpy.typing import NDArray
import time
import numpy as np

from entity import Actor, Fixture, Item
from components.mechanism import DoorMechanism
from maze.basemap import BaseMap, Position, Tile
from furnishing import FurnishedRoom, Placement, occupied_tiles
import graphics

if TYPE_CHECKING:
    from art_pack import ArtPack
    from engine import Engine
    from entity import Entity
    from floor_planner import FloorPlan
    from room_plans import RoomPlan, RoomStyle
    from household.environment import Environment


HIT_EFFECT_DURATION = 0.24
MISS_EFFECT_DURATION = 0.40


@dataclass(frozen=True)
class MapViewport:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    def contains(self, x: int, y: int) -> bool:
        return self.left <= x < self.right and self.top <= y < self.bottom


class GameMap:
    def __init__(
        self,
        engine: Engine,
        base_map: BaseMap,
        entities: Iterable[Entity] = (),
        *, furnished_rooms: dict[int, FurnishedRoom] | None = None,
    ):
        self.engine = engine
        self.base_map = base_map
        shape = base_map.shape
        self.width, self.height = shape
        self.suspended_at = engine.time
        self.clock_offset = engine.time
        self.entities: set[Entity] = set()
        self.door_at: dict[Position, DoorMechanism] = {}
        self.remembered_open_doors: set[Position] = set()
        for entity in entities:
            self.add_entity(entity)
        self.floor_plan: FloorPlan | None = None
        self.room_plans: dict[int, RoomPlan] = {}
        self.room_styles: dict[int, RoomStyle] = {}
        self.furnished_rooms = furnished_rooms if furnished_rooms is not None else {}
        self._derive_terrain_masks()
        self.visible: NDArray[np.bool_] = np.full(shape, fill_value=False, order="F")
        self.explored: NDArray[np.bool_] = np.full(shape, fill_value=False, order="F")
        self.last_animate_time: float | None = None
        self.combat_effects: dict[tuple[int, int, int, int], tuple[float, bool]] = {}
        self.alarm_effects: dict[tuple[Actor, graphics.AlarmEffect], float] = {}

    def _derive_terrain_masks(self) -> None:
        self.household_environment: Environment | None = None
        # Architecture stays traversable for generation and static furniture geometry.
        tiles = self.base_map.tiles
        self.transparent = np.asfortranarray(tiles == Tile.FLOOR)
        self.terrain_walkable = self.transparent | (tiles == Tile.DOOR)
        self.walkable = self.terrain_walkable.copy(order="F")
        self.furniture_at: dict[Position, Placement] = {}
        self.furniture_by_id: dict[tuple[int, int], Placement] = {}
        for room_id, room in self.furnished_rooms.items():
            if room.room_id != room_id:
                raise ValueError("Invalid furnished room identity")
            for item in room.placements:
                identity = room_id, item.offering.id
                if item.site.room_id != room_id or identity in self.furniture_by_id:
                    raise ValueError("Invalid furniture identity")
                self.furniture_by_id[identity] = item
                for point in occupied_tiles(item.site):
                    if (not self.in_bounds(*point) or tiles[point] != Tile.FLOOR
                        or point in self.furniture_at or point in (self.entry_location, self.exit_location)):
                        raise ValueError(f"Invalid furniture footprint at {point}")
                    self.furniture_at[point] = item
                    self.walkable[point] = False
        self.door_at = {e.mechanism.position: e.mechanism for e in self.entities
                        if isinstance(e, Fixture) and isinstance(e.mechanism, DoorMechanism)}
        for door in self.door_at.values():
            door.sync()

    def __getstate__(self) -> dict[str, object]:
        state = vars(self).copy()
        del state["combat_effects"], state["alarm_effects"], state["last_animate_time"]
        for key in ("walkable", "terrain_walkable", "transparent", "visible", "furniture_at",
                    "furniture_by_id", "household_environment", "door_at"):
            state.pop(key, None)
        return state

    def __setstate__(self, state: dict[str, object]) -> None:
        # Older snapshots may include presentation fields from the console map.
        state.pop("terrain_graphics", None)
        state.pop("render_origin", None)
        state.pop("household_warmed", None)
        state.setdefault("floor_plan", None)
        state.setdefault("room_plans", {})
        state.setdefault("room_styles", {})
        state.setdefault("furnished_rooms", {})
        state.setdefault("clock_offset", 0)
        state.setdefault("remembered_open_doors", set())
        vars(self).update(state)
        self.combat_effects = {}
        self.alarm_effects = {}
        self.last_animate_time = None
        self.visible = np.zeros(self.base_map.shape, dtype=np.bool_, order="F")
        self._derive_terrain_masks()

    @property
    def gamemap(self) -> GameMap:
        return self

    @property
    def clock_time(self) -> int:
        """The time against which actors on this floor measure recovery."""
        return self.engine.time if self is getattr(self.engine, "game_map", None) else self.suspended_at

    @property
    def local_time(self) -> int:
        """Elapsed time this floor has actually simulated, excluding suspension."""
        return self.clock_time - self.clock_offset

    def add_entity(self, entity: Entity) -> None:
        if isinstance(entity, Actor):
            if entity.schedule_id < 0:
                self.engine.register_actor(entity, self)
            elif entity is not self.engine.player and hasattr(entity, "parent"):
                # Entity.place can transfer an existing actor between floors.
                entity.next_ready += self.clock_time - entity.gamemap.clock_time
        entity.parent = self
        self.entities.add(entity)
        if isinstance(entity, Fixture) and isinstance(entity.mechanism, DoorMechanism):
            self.door_at[entity.x, entity.y] = entity.mechanism
            if hasattr(self, "transparent"):
                entity.mechanism.sync()

    @property
    def entry_location(self) -> tuple[int, int] | None:
        return self.base_map.entry

    @property
    def exit_location(self) -> tuple[int, int] | None:
        return self.base_map.exit

    @property
    def actors(self) -> Iterator[Actor]:
        """Snapshot living actors in deterministic spatial order."""
        yield from sorted(
            (entity for entity in self.entities if isinstance(entity, Actor) and entity.is_alive),
            key=lambda actor: (actor.x, actor.y, actor.schedule_id),
        )

    @property
    def items(self) -> Iterator[Item]:
        yield from (entity for entity in self.entities if isinstance(entity, Item))

    def get_blocking_entity_at_location(
        self, location_x: int, location_y: int
    ) -> Optional[Entity]:
        for entity in self.entities:
            if (
                entity.blocks_movement
                and entity.x == location_x
                and entity.y == location_y
            ):
                return entity
        return None

    def get_actor_at_location(self, x: int, y: int) -> Optional[Actor]:
        for actor in self.actors:
            if actor.x == x and actor.y == y:
                return actor
        return None

    def get_names_at_location(self, x: int, y: int) -> str:
        """List the names of the entities at this map location."""
        if not self.in_bounds(x, y) or not self.visible[x, y]:
            return ""
        at_location = (e for e in self.entities if e.x == x and e.y == y)
        names = []
        activity_described = False
        for entity in at_location:
            household = entity.household_controller if isinstance(entity, Actor) else None
            name = entity.name
            if isinstance(entity, Fixture) and isinstance(entity.mechanism, DoorMechanism):
                name = "Open door" if entity.mechanism.is_open else "Closed door"
            if household is not None:
                name = f"{name}, {household.observable_activity}"
                activity_described = True
            names.append(name)
        furniture = self.furniture_at.get((x, y))
        if furniture is not None and not activity_described:
            names.append(furniture.offering.kind.value)
        return ", ".join(names).capitalize()

    def refresh_door_visibility(self) -> None:
        if self is getattr(self.engine, "game_map", None) and not self.engine.resolving_player_action:
            self.engine.update_fov()

    def remember_doors(self) -> None:
        for point, door in self.door_at.items():
            if self.visible[point]:
                if door.is_open:
                    self.remembered_open_doors.add(point)
                else:
                    self.remembered_open_doors.discard(point)

    def in_bounds(self, x: int, y: int) -> bool:
        """Return True if x and y are inside of the bounds of this map."""
        return 0 <= x < self.width and 0 <= y < self.height

    def player_sees(self, actor: Actor) -> bool:
        return (self is getattr(self.engine, "game_map", None)
                and actor in self.entities and self.in_bounds(actor.x, actor.y)
                and bool(self.visible[actor.x, actor.y]))

    def player_observes_attack(self, attacker: Actor, target: Actor) -> bool:
        player = self.engine.player
        return (attacker is player or target is player
                or self.player_sees(attacker) and self.player_sees(target))

    def show_attack(self, attacker: Actor, target: Actor, *, hit: bool) -> None:
        dx = max(-1, min(1, attacker.x - target.x))
        dy = max(-1, min(1, attacker.y - target.y))
        self.combat_effects[target.x, target.y, dx, dy] = time.monotonic(), hit

    def show_alarm(self, actor: Actor, effect: graphics.AlarmEffect) -> None:
        if self.player_sees(actor):
            self.alarm_effects[actor, effect] = time.monotonic()

    def prune_alarm_effects(self, now: float | None = None) -> None:
        """Drop lost subjects during turns and also expire effects on redraw."""
        for key, start in list(self.alarm_effects.items()):
            actor, effect = key
            if not actor.is_alive or not self.player_sees(actor) or (now is not None and now - start >= effect.value):
                del self.alarm_effects[key]

    def get_viewport(self, width: int, height: int, *, target: tuple[int, int] | None = None) -> MapViewport:
        """Center on the player, shifting just enough to show a targeting cursor."""
        view_width, view_height = min(width, self.width), min(height, self.height)
        player = self.engine.player
        left = max(0, min(player.x - view_width // 2, self.width - view_width))
        top = max(0, min(player.y - view_height // 2, self.height - view_height))
        if target is not None and view_width and view_height:
            x, y = target
            left = min(max(left, x - view_width + 1), x)
            top = min(max(top, y - view_height + 1), y)
        return MapViewport(left, top, left + view_width, top + view_height)

    def render_entities(self, viewport: MapViewport, now: float, pack: ArtPack) -> Iterator[Entity]:
        elapsed_ms = 0.0
        if self.last_animate_time is not None:
            elapsed_ms = max(0.0, (now - self.last_animate_time) * 1000)
        self.last_animate_time = now
        for entity in sorted(self.entities, key=lambda entity: entity.render_order.value):
            # Doors are drawn over their architectural threshold, beneath actors.
            if isinstance(entity, Fixture) and isinstance(entity.mechanism, DoorMechanism):
                continue
            if self.visible[entity.x, entity.y]:
                if elapsed_ms:
                    graphics.animate(entity.appearance, pack.sprite(entity.appearance.sprite), elapsed_ms)
            elif entity.mobile or not self.explored[entity.x, entity.y]:
                continue
            if viewport.contains(entity.x, entity.y):
                yield entity

    def combat_markers(
        self, viewport: MapViewport, now: float,
    ) -> dict[tuple[int, int], list[graphics.CombatMarker]]:
        markers_by_tile: dict[tuple[int, int], list[graphics.CombatMarker]] = {}
        for key, (started_at, hit) in list(self.combat_effects.items()):
            x, y, dx, dy = key
            age = now - started_at
            duration = HIT_EFFECT_DURATION if hit else MISS_EFFECT_DURATION
            if age >= duration or not self.visible[x, y]:
                del self.combat_effects[key]
                continue
            if viewport.contains(x, y):
                frame = int(age >= duration / 2)
                markers_by_tile.setdefault((x, y), []).append(graphics.CombatMarker(dx, dy, hit, frame))
        return markers_by_tile
