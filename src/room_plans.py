"""Realize planned room uses with game fixtures and materials."""

from dataclasses import dataclass

from numpy.random import Generator

from art_ids import FloorMaterial, SpriteId, WallMaterial
from components.appearance import Appearance
from entity import Fixture
import entity_factories
from maze.basemap import Position
from floor_analysis import FloorAnalysis
from floor_planner import FloorPlan
from room_layout import wall_layouts


@dataclass(frozen=True)
class RoomStyle:
    floor: FloorMaterial
    wall: WallMaterial


@dataclass(frozen=True)
class RoomFurnishings:
    style: RoomStyle
    furniture: tuple[Fixture, ...]


FURNISHINGS = {
    "kitchen": RoomFurnishings(
        style=RoomStyle(floor=FloorMaterial.WARM_STONE_1, wall=WallMaterial.WARM_BRICK_1),
        furniture=(
            Fixture(name="Kitchen oven", appearance=Appearance(SpriteId.KITCHEN_OVEN)),
            Fixture(name="Kitchen counter", appearance=Appearance(SpriteId.KITCHEN_COUNTER)),
        ),
    ),
    "pantry": RoomFurnishings(
        style=RoomStyle(floor=FloorMaterial.WARM_STONE_1, wall=WallMaterial.WARM_BRICK_1),
        furniture=(entity_factories.pantry_cupboard,),
    ),
}


@dataclass(frozen=True)
class RoomPlan:
    role: str
    furniture: tuple[Position, ...]


def furnish_kitchen_neighborhood(
    analysis: FloorAnalysis, plan: FloorPlan, rng: Generator,
) -> dict[int, RoomPlan]:
    """Realize the existing kitchen and pantry fixtures in their planned rooms."""
    furnishings = {}
    for room_id, use in sorted(plan.uses.items()):
        role = use.recipe_id
        if role is None or role not in FURNISHINGS:
            continue
        count = len(FURNISHINGS[role].furniture)
        layouts = wall_layouts(analysis.rooms[room_id], count)
        furnishings[room_id] = RoomPlan(role, layouts[rng.integers(len(layouts))])
    return furnishings
