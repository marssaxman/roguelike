"""Plan a tower's household, then cast and place its residents on furnished floors."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray
import tcod.path

from art_ids import SpriteId
from components.appearance import Appearance
from components.equipment import Equipment
from components.fighter import Fighter
from components.inventory import Inventory
from components.level import Level
from entity import Actor, CreatureKind
from generation_seeds import GenerationSeeds, Stream
from household.ai import HouseholdAI
from household.casting import (
    Category, CastAppearance, HOUSE_CAT, HUMANOID_CATEGORIES, ResidentIdentity, Role, cast_role,
)
from household.environment import UNREACHABLE, adjacent, environment
from household.motivation import CAT, CAT_PERSONALITY, HUMANOID, PROFILES, Capability, Characteristics, Personality
from maze.basemap import Position, Tile

if TYPE_CHECKING:
    from game_map import GameMap
    from numpy.random import Generator

AREA_PER_RESIDENT = 115
MAX_HUMANOIDS = 12
MAX_CATS_PER_FLOOR = 4
CAT_AREA = 250

# Relative weights around floors 2, 5 and 8, in HUMANOID_CATEGORIES order.
FLOOR_WEIGHTS = (
    (30, 20, 10, 20, 12, 3, 3, 2),
    (25, 15, 10, 10, 18, 10, 7, 5),
    (25, 10, 5, 5, 12, 20, 8, 15),
)


@dataclass(frozen=True)
class HouseholdProfile:
    sociability: float
    extravagance: float
    pretension: float
    intellectual: float
    occult: float
    fondness_for_cats: float

    @classmethod
    def generate(cls, seeds: GenerationSeeds) -> HouseholdProfile:
        return cls(*(float(value) for value in seeds.rng(Stream.HOUSEHOLD_PROFILE).beta(2, 2, size=6)))

    @property
    def desired_cats(self) -> int:
        return int(round(12 * self.fondness_for_cats ** 2.3))

    @property
    def density(self) -> float:
        return .85 + .15 * (self.sociability + self.extravagance)

    def category_weights(self, floor: int) -> tuple[float, ...]:
        interests = (
            self.extravagance, self.extravagance, .7 * self.intellectual + .3 * self.extravagance,
            (self.extravagance + self.sociability) / 2, self.sociability,
            .75 * self.pretension + .25 * self.sociability,
            .75 * self.intellectual + .25 * self.sociability,
            .75 * self.occult + .25 * self.sociability,
        )
        return tuple(float(np.interp(floor, (2, 5, 8), base)) * 2 ** (3 * (interest - .5))
                     for base, interest in zip(zip(*FLOOR_WEIGHTS), interests))


@dataclass
class ResidentialSpace:
    area: int
    points: list[Position]
    weights: list[float]


def residential_space(floor: GameMap, *, occupied: set[Position] | None = None) -> ResidentialSpace:
    """Reachable, unfurnished room cells away from circulation bottlenecks."""
    env = environment(floor)
    reserved = {p for p in (floor.entry_location, floor.exit_location) if p is not None}
    reserved.update(wall.doorway for wall in floor.base_map.walls if wall.doorway is not None)
    # Exclude door, stair and arrival approaches, including an exterior door.
    reserved.update((int(x), int(y)) for x, y in np.argwhere(floor.base_map.tiles == Tile.DOOR))
    reserved.update(p for point in tuple(reserved) for p in adjacent(point))
    if occupied is None:
        occupied = {(entity.x, entity.y) for entity in floor.entities}
    cost = np.array(floor.walkable, dtype=np.int8)
    finder = tcod.path.Pathfinder(tcod.path.SimpleGraph(cost=cost, cardinal=1, diagonal=1))
    if floor.entry_location is None:
        return ResidentialSpace(0, [], [])
    finder.add_root(floor.entry_location)
    finder.resolve()
    distances = finder.distance
    useful_rooms = {env.room_at.get(op.position) for op in env.opportunities}
    area = 0
    points, weights = [], []
    for room in sorted(floor.base_map.rooms, key=lambda r: r.id):
        if room.is_corridor():
            continue
        for point in sorted(room.tiles()):
            if point in reserved or not cost[point] or distances[point] == UNREACHABLE:
                continue
            area += 1
            if point in occupied:
                continue
            clear = sum(bool(floor.in_bounds(*p) and cost[p]) for p in adjacent(point))
            points.append(point)
            weights.append(1. + .75 * (room.id in useful_rooms) + .35 * (clear >= 3))
    return ResidentialSpace(area, points, weights)


def create_resident(floor: GameMap, position: Position, role: Role, appearance: CastAppearance,
                    characteristics: Characteristics, personality: Personality, rng: Generator) -> Actor:
    identity = ResidentIdentity(role, appearance.species)
    actor = Actor(name=identity.name, appearance=Appearance(appearance.sprite), ai_cls=HouseholdAI,
                  equipment=Equipment(), fighter=Fighter(hp=10, base_defense=0, base_power=0),
                  inventory=Inventory(capacity=0), level=Level(xp_given=0),
                  can_operate_doors=characteristics is not CAT,
                  protected=True, can_report=Capability.WARN in characteristics.capabilities)
    actor.household_identity = identity
    if characteristics is CAT:
        actor.creature_kind = CreatureKind.CAT
        actor.hostile_kind = CreatureKind.RAT
    actor.place(*position, floor)
    assert isinstance(actor.ai, HouseholdAI)
    actor.ai.configure(characteristics, personality, rng)
    return actor


def humanoid_count(space: ResidentialSpace, profile: HouseholdProfile, rng: Generator) -> int:
    if space.area < 24:
        return 0
    return min(MAX_HUMANOIDS, len(space.points),
               max(1, round(space.area / AREA_PER_RESIDENT * profile.density * rng.uniform(.9, 1.1))))


def allocate_cats(spaces: dict[int, ResidentialSpace], humanoids: dict[int, int],
                  total: int, rng: Generator) -> dict[int, int]:
    counts = dict.fromkeys(spaces, 0)
    capacities = {number: min(MAX_CATS_PER_FLOOR, max(1, space.area // CAT_AREA),
                              len(space.points) - humanoids[number]) if space.area >= 150 else 0
                  for number, space in spaces.items()}
    for _ in range(total):
        floors = [number for number in spaces if counts[number] < capacities[number]]
        if not floors:
            break
        weights = [spaces[number].area for number in floors]
        number = floors[int(rng.choice(len(floors), p=[w / sum(weights) for w in weights]))]
        counts[number] += 1
    return counts


def reachable_count(cost: NDArray[np.int8], entry: Position) -> int:
    finder = tcod.path.Pathfinder(tcod.path.SimpleGraph(cost=cost, cardinal=1, diagonal=1))
    finder.add_root(entry)
    finder.resolve()
    return int(np.count_nonzero(finder.distance < UNREACHABLE))


def populate_floor(floor: GameMap, number: int, space: ResidentialSpace, categories: list[Category],
                   cats: int, seeds: GenerationSeeds) -> None:
    casting = seeds.rng(Stream.HOUSEHOLD, floor=number, key=(2,))
    placement = seeds.rng(Stream.HOUSEHOLD, floor=number, key=(3,))
    used: set[SpriteId] = set()
    counts: dict[Role, int] = {}
    # Residents may move later. At initialization, keep all previously reachable
    # ordinary cells connected even if every new resident stands still.
    entry = floor.entry_location
    cost = np.array(floor.walkable, dtype=np.int8)
    reachable = reachable_count(cost, entry) if entry is not None else 0
    for index, category in enumerate(categories + [Category.ANIMAL] * cats):
        while space.points:
            point_index = int(placement.choice(len(space.points), p=np.asarray(space.weights) / sum(space.weights)))
            position = space.points.pop(point_index)
            space.weights.pop(point_index)
            if entry is None:
                break
            cost[position] = 0
            remaining = reachable_count(cost, entry)
            if remaining == reachable - 1:
                reachable = remaining
                break
            cost[position] = 1
        else:
            break
        if category == Category.ANIMAL:
            role, appearance = Role.CAT, HOUSE_CAT
            characteristics, personality = CAT, CAT_PERSONALITY
        else:
            role, appearance = cast_role(category, casting, used, counts)
            characteristics = HUMANOID
            personality_rng = seeds.rng(Stream.HOUSEHOLD, floor=number, key=(4, index))
            personality = PROFILES[int(personality_rng.integers(len(PROFILES)))]
        create_resident(floor, position, role, appearance, characteristics, personality,
                        seeds.rng(Stream.HOUSEHOLD, floor=number, key=(5, index)))


def populate_households(tower: list[GameMap], seeds: GenerationSeeds, profile: HouseholdProfile,
                        demo: int | None = None) -> None:
    spaces = {number: residential_space(floor) for number, floor in enumerate(tower, 1)
              if floor.exit_location is not None and environment(floor).opportunities}
    humanoids = {number: humanoid_count(space, profile, seeds.rng(Stream.HOUSEHOLD, floor=number, key=(1,)))
                 for number, space in spaces.items()}
    cats = allocate_cats(spaces, humanoids, profile.desired_cats, seeds.rng(Stream.HOUSEHOLD_CATS))
    for number, floor in enumerate(tower, 1):
        if number == demo:
            space = spaces.get(number) or residential_space(floor)
            populate_floor(floor, number, space, list(HUMANOID_CATEGORIES)[:max(0, len(space.points) - 1)], 1, seeds)
        elif number in spaces:
            weights = profile.category_weights(number)
            rng = seeds.rng(Stream.HOUSEHOLD, floor=number, key=(6,))
            categories: list[Category] = [HUMANOID_CATEGORIES[int(index)] for index in
                          rng.choice(len(HUMANOID_CATEGORIES), size=humanoids[number],
                                     p=[weight / sum(weights) for weight in weights])]
            populate_floor(floor, number, spaces[number], categories, cats[number], seeds)
