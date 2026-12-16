from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator, Optional, Tuple, Any, TYPE_CHECKING
from numpy.typing import NDArray
import time
import numpy as np  # type: ignore

from entity import Actor, Item
from map_painter import paint_terrain
from maze.basemap import BaseMap, Tile
import tile_types
import graphics

if TYPE_CHECKING:
    from engine import Engine
    from entity import Entity
    from room_plans import RoomPlan, RoomStyle


HIT_EFFECT_DURATION = 0.24
MISS_EFFECT_DURATION = 0.40


@dataclass(frozen=True)
class MapViewport:
    left: int
    top: int
    right: int
    bottom: int
    screen_x: int
    screen_y: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    def contains(self, x: int, y: int) -> bool:
        return self.left <= x < self.right and self.top <= y < self.bottom

    def contains_screen(self, x: float, y: float) -> bool:
        return (
            self.screen_x <= x < self.screen_x + self.width
            and self.screen_y <= y < self.screen_y + self.height
        )


class GameMap:
    def __init__(
        self,
        engine: Engine,
        base_map: BaseMap,
        entities: Iterable[Entity] = ()
    ):
        self.engine = engine
        self.base_map = base_map
        shape = base_map.shape
        self.width, self.height = shape
        self.entities = set(entities)
        self.room_plans: dict[int, RoomPlan] = {}
        self.room_styles: dict[int, RoomStyle] = {}
        self.terrain_graphics: NDArray | None = None
        self._derive_terrain_masks()
        self.visible = np.full(shape, fill_value=False, order="F")
        self.explored = np.full(shape, fill_value=False, order="F")
        self.exit_location = base_map.exit
        self.entry_location = base_map.entry
        self.starting_location: Optional[Tuple[int, int]] = None
        self.render_origin = (0, 0)
        self.last_animate_time: float | None = None
        self.combat_effects: dict[tuple[int, int, int, int], tuple[float, bool]] = {}

    def _derive_terrain_masks(self) -> None:
        # An open passage is floor. A door can be crossed but blocks sight.
        tiles = self.base_map.tiles
        self.transparent = np.asfortranarray(tiles == Tile.FLOOR)
        self.walkable = self.transparent | (tiles == Tile.DOOR)

    def __getstate__(self) -> dict[str, Any]:
        state = vars(self).copy()
        del state["combat_effects"], state["terrain_graphics"], state["last_animate_time"]
        del state["walkable"], state["transparent"]
        return state

    def __setstate__(self, state: dict[str, Any]) -> None:
        vars(self).update(state)
        self.combat_effects = {}
        self.terrain_graphics = None
        self.last_animate_time = None
        self._derive_terrain_masks()

    @property
    def gamemap(self) -> GameMap:
        return self

    @property
    def actors(self) -> Iterator[Actor]:
        """Iterate over this map's living actors."""
        yield from (
            entity
            for entity in self.entities
            if isinstance(entity, Actor) and entity.is_alive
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
        names = ", ".join(entity.name for entity in at_location)
        return names.capitalize()

    def in_bounds(self, x: int, y: int) -> bool:
        """Return True if x and y are inside of the bounds of this map."""
        return 0 <= x < self.width and 0 <= y < self.height

    def translate_from_window(self, loc: Tuple[int, int]) -> Tuple[int, int]:
        """
        Given a coordinate in the display window, return the corresponding
        map location.
        """
        window_x, window_y = loc
        origin_x, origin_y = self.render_origin
        return window_x + origin_x, window_y + origin_y

    def translate_to_window(self, loc: Tuple[int, int]) -> Tuple[int, int]:
        """
        Given a coordinate on the map, return the corresponding window
        location.
        """
        map_x, map_y = loc
        origin_x, origin_y = self.render_origin
        return map_x - origin_x, map_y - origin_y

    def show_attack(self, attacker: Actor, target: Actor, *, hit: bool) -> None:
        dx = max(-1, min(1, attacker.x - target.x))
        dy = max(-1, min(1, attacker.y - target.y))
        self.combat_effects[target.x, target.y, dx, dy] = time.monotonic(), hit

    def get_viewport(self, window_shape: Tuple[int, ...]):
        """
        Given the shape of a display window, find the viewable region.

        If the window is larger than the map, we will try to center the
        viewport on the player, until the player is too close to an edge to
        make this work without displaying tiles that would be outside the map.
        """
        x = self.engine.player.x
        y = self.engine.player.y
        view_width = min(window_shape[0], self.width)
        view_height = min(window_shape[1], self.height)
        half_width = int(view_width / 2)
        half_height = int(view_height / 2)
        # Try to center the viewport on the player, but don't scroll off the
        # left or top edges of the map.
        left = max(x - half_width, 0)
        top = max(y - half_height, 0)
        right = left + view_width
        bottom = top + view_height
        # Do not scroll off the bottom or right edges of the map, either.
        if right > self.width:
            left -= (right - self.width)
            right = self.width
            if left < 0:
                left = 0
        if bottom > self.height:
            top -= (bottom - self.height)
            bottom = self.height
            if top < 0:
                top = 0
        # Return the map-coordinates for the viewport.
        return (left, top, right, bottom)


    def prepare_viewport(self, width: int, height: int) -> MapViewport:
        left, top, right, bottom = self.get_viewport((width, height))
        screen_x = (width - (right - left)) // 2
        screen_y = (height - (bottom - top)) // 2
        self.render_origin = left - screen_x, top - screen_y
        return MapViewport(left, top, right, bottom, screen_x, screen_y)

    def render_entities(self, viewport: MapViewport, now: float) -> Iterator[Entity]:
        elapsed_ms = 0.0
        if self.last_animate_time is not None:
            elapsed_ms = max(0.0, (now - self.last_animate_time) * 1000)
        self.last_animate_time = now
        for entity in sorted(self.entities, key=lambda entity: entity.render_order.value):
            if self.visible[entity.x, entity.y]:
                if elapsed_ms:
                    graphics.animate(entity.appearance, elapsed_ms)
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
                position = self.translate_to_window((x, y))
                markers_by_tile.setdefault(position, []).append(graphics.CombatMarker(dx, dy, hit, frame))
        return markers_by_tile

    def render(self, window: NDArray[Any]) -> None:
        """Draw the console map used for renderer comparisons."""
        viewport = self.prepare_viewport(*window.shape)
        world = np.s_[viewport.left:viewport.right, viewport.top:viewport.bottom]
        screen = np.s_[
            viewport.screen_x:viewport.screen_x + viewport.width,
            viewport.screen_y:viewport.screen_y + viewport.height,
        ]
        if self.terrain_graphics is None:
            terrain = paint_terrain(self.base_map, self.room_styles)
            self.terrain_graphics = graphics.console_terrain(terrain, (self.width, self.height))
        terrain_tiles = self.terrain_graphics[world]
        window[:] = tile_types.SHROUD
        window[screen] = np.select(
            [self.visible[world], self.explored[world]],
            [terrain_tiles["light"], terrain_tiles["dark"]],
            default=tile_types.SHROUD,
        )
        now = time.monotonic()
        for entity in self.render_entities(viewport, now):
            appearance = entity.appearance
            glyph = graphics.sprite_glyph(appearance.sprite, appearance.facing, appearance.frame)
            position = self.translate_to_window((entity.x, entity.y))
            window[position]["ch"] = graphics.composite(window[position]["ch"], glyph)

        markers_by_tile = self.combat_markers(viewport, now)
        if markers_by_tile:
            graphics.draw_combat_markers(window, markers_by_tile)
