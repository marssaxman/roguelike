"""Provisional residents, independent of monster and loot generation."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from art_ids import SpriteId
from components.appearance import Appearance
from components.equipment import Equipment
from components.fighter import Fighter
from components.inventory import Inventory
from components.level import Level
from entity import Actor
from household.ai import HouseholdAI
from household.environment import environment
from household.motivation import CAT, CAT_PERSONALITY, HUMANOID, PROFILES, Characteristics, Personality

if TYPE_CHECKING:
    from game_map import GameMap
    from numpy.random import Generator

WARMUP_TICKS = 10_000
AREA_PER_RESIDENT = 110
MAX_RESIDENTS = 6


@dataclass(frozen=True)
class Role:
    name: str
    sprite: SpriteId


CAST = (
    Role("Butler", SpriteId.BUTLER), Role("Cook", SpriteId.COOK),
    Role("Goblin scullion", SpriteId.SCULLION), Role("Housekeeper", SpriteId.HOUSEKEEPER),
    Role("House guest", SpriteId.GUEST), Role("Visiting scholar", SpriteId.SCHOLAR),
    Role("Orc guest", SpriteId.ORC_GUEST), Role("Distinguished guest", SpriteId.DISTINGUISHED_GUEST),
)
HOUSE_CAT = Role("House cat", SpriteId.CAT)


def create_resident(floor: GameMap, position: tuple[int, int], role: Role, characteristics: Characteristics,
                    personality: Personality, rng: Generator) -> Actor:
    actor = Actor(name=role.name, appearance=Appearance(role.sprite), ai_cls=HouseholdAI,
                  equipment=Equipment(), fighter=Fighter(hp=10, base_defense=0, base_power=0),
                  inventory=Inventory(capacity=0), level=Level(xp_given=0))
    actor.peaceful = True
    actor.place(*position, floor)
    assert isinstance(actor.ai, HouseholdAI)
    actor.ai.configure(characteristics, personality, rng)
    return actor


def populate_household(floor: GameMap, rng: Generator, *, demo: bool = False) -> None:
    env = environment(floor)
    occupied = {(e.x, e.y) for e in floor.entities}
    points = [p for p in sorted(env.room_at) if floor.walkable[p] and p not in occupied
              and p not in (floor.entry_location, floor.exit_location)]
    if not points or (not env.opportunities and not demo):
        return
    count = min(len(points), len(CAST) + 1 if demo else min(MAX_RESIDENTS, max(1, len(points) // AREA_PER_RESIDENT)))
    roles = [CAST[int(index)] for index in rng.permutation(len(CAST))]
    for index in range(count):
        point = points.pop(int(rng.integers(len(points))))
        if index == 0 and (demo or rng.random() < .30):
            create_resident(floor, point, HOUSE_CAT, CAT, CAT_PERSONALITY, rng)
        else:
            create_resident(floor, point, roles[index % len(roles)], HUMANOID,
                            PROFILES[int(rng.integers(len(PROFILES)))], rng)
    floor.engine.warm_household(floor, WARMUP_TICKS)
