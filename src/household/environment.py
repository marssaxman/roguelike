"""Turn realized furnishings into usable destinations for inhabitants."""

from collections import deque
from dataclasses import dataclass
from enum import Enum
from functools import cached_property

from floor_analysis import analyze_floor
from furnishing import FurnishedFloor, Kind, RealizedActivities, furnish_floor, occupied_tiles
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import BaseMap, Position
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower


class Activity(str, Enum):
    EAT = "Eat"
    REST = "Rest"
    SLEEP = "Sleep"
    READ = "Read"
    COMPANY = "Company"
    WALK = "Walk"


CARDINAL = ((-1, 0), (0, -1), (0, 1), (1, 0))
STEPS = CARDINAL + ((-1, -1), (-1, 1), (1, -1), (1, 1))
FurnitureId = tuple[int, int]


@dataclass(frozen=True)
class Opportunity:
    activity: Activity
    position: Position
    furnishing: FurnitureId | None = None
    kind: Kind | None = None
    capacity: int = 1
    seated: bool = False
    quality: float = 1.0
    companion: int | None = None

    @property
    def label(self) -> str:
        if self.kind is not None and self.furnishing is not None:
            room, identity = self.furnishing
            return f"{self.kind.value} {room}:{identity}"
        if self.companion is not None:
            return f"inhabitant {self.companion + 1}"
        return self.activity.value


def adjacent(point: Position, directions: tuple[Position, ...]) -> tuple[Position, ...]:
    x, y = point
    return tuple((x + dx, y + dy) for dx, dy in directions)


@dataclass(frozen=True)
class Environment:
    walkable: frozenset[Position]
    seats: frozenset[Position]
    opportunities: tuple[Opportunity, ...]
    room_at: dict[Position, int]

    @cached_property
    def room_destinations(self) -> dict[int, tuple[Position, ...]]:
        rooms: dict[int, list[Position]] = {}
        for p in sorted(self.walkable):
            room = self.room_at.get(p, 0)
            if room:
                rooms.setdefault(room, []).append(p)
        destinations = {}
        for room, points in rooms.items():
            cx = sum(p[0] for p in points) / len(points)
            cy = sum(p[1] for p in points) / len(points)
            destinations[room] = tuple(sorted(points, key=lambda p: ((p[0]-cx)**2+(p[1]-cy)**2, p))[:3])
        return destinations

    @cached_property
    def neighbors(self) -> dict[Position, tuple[Position, ...]]:
        # Ordinary diagonals match the game's movement. A seated actor may
        # leave by a cardinal approach, but a path never transits a chair.
        return {point: tuple(p for p in adjacent(point, STEPS if point in self.walkable else CARDINAL)
                             if p in self.walkable)
                for point in self.walkable | self.seats}

    def near(self, first: Position, second: Position) -> bool:
        room = self.room_at.get(first)
        return (room is not None and room == self.room_at.get(second)
                and abs(first[0] - second[0]) + abs(first[1] - second[1]) <= 2)

    def routes(self, origin: Position, blocked: set[Position]) -> "Routes":
        """One deterministic distance/predecessor field for every candidate."""
        distances = {origin: 0}
        previous: dict[Position, Position] = {}
        pending = deque([origin])
        while pending:
            point = pending.popleft()
            for neighbor in self.neighbors.get(point, ()):
                if neighbor not in distances and neighbor not in blocked:
                    distances[neighbor] = distances[point] + 1
                    previous[neighbor] = point
                    pending.append(neighbor)
        return Routes(origin, distances, previous, self.walkable)


@dataclass(frozen=True)
class Routes:
    origin: Position
    distances: dict[Position, int]
    previous: dict[Position, Position]
    walkable: frozenset[Position]

    def approach(self, target: Opportunity) -> tuple[int, Position] | None:
        if target.position in self.distances:
            return self.distances[target.position], target.position
        if target.seated:
            choices = [(self.distances[p] + 1, p) for p in adjacent(target.position, CARDINAL)
                       if p in self.distances and p in self.walkable]
            return min(choices, default=None)
        return None

    def path(self, target: Opportunity, approach: Position) -> list[Position]:
        point = approach
        path = []
        while point != self.origin:
            path.append(point)
            point = self.previous[point]
        path.reverse()
        if target.position != approach:
            path.append(target.position)
        return path


@dataclass(frozen=True)
class Scene:
    seed: int
    floor: int
    base: BaseMap
    furnished: FurnishedFloor
    realized: dict[int, RealizedActivities]
    environment: Environment


def build_environment(furnished: FurnishedFloor, realized: dict[int, RealizedActivities]) -> Environment:
    architecture = furnished.architecture
    occupied = {p for item in furnished.placements for p in occupied_tiles(item.site)}
    walkable = architecture.walkable - occupied
    room_at = {p: rid for rid, room in architecture.analysis.rooms.items() for p in room.tiles}
    seats: set[Position] = set()
    opportunities = []
    for rid, room in furnished.rooms.items():
        evidence = realized[rid].affordances
        seats.update(evidence.chairs)
        kinds = {p.offering.id: p.offering.kind for p in room.placements}

        def add(activity: Activity, identity: int, positions: tuple[Position, ...], *,
                capacity: int = 1, seated: bool = False, quality: float = 1.) -> None:
            valid = evidence.chairs if seated else walkable - architecture.landings
            for point in sorted(positions):
                if point in valid:
                    opportunities.append(Opportunity(activity, point, (rid, identity), kinds[identity],
                                                     capacity, seated, quality))

        for identity, positions in evidence.tables.items():
            add(Activity.EAT, identity, positions, capacity=len(positions), seated=True)
        for identity, positions in evidence.reading.items():
            capacity = max(1, len(positions))
            add(Activity.READ, identity, positions, capacity=capacity, seated=True)
            # Browsing while standing is a weaker opportunity than settling down to read.
            add(Activity.READ, identity, tuple(evidence.uses[identity].standing), capacity=capacity, quality=.65)
        for identity, kind in kinds.items():
            if kind is Kind.CHAIR:
                add(Activity.REST, identity, tuple(evidence.uses[identity].seated), seated=True, quality=.7)
        for physical in realized[rid].sleeping:
            add(Activity.SLEEP, physical.furnishing_id, tuple(physical.positions), capacity=physical.capacity)
        for physical in realized[rid].lounging:
            add(Activity.REST, physical.furnishing_id, tuple(physical.positions), capacity=physical.capacity)
    return Environment(walkable, frozenset(seats), tuple(opportunities), room_at)


def generate_scene(seed: int, floor: int) -> Scene:
    if not 1 <= floor <= TOWER_STORIES:
        raise ValueError(f"Choose a floor from 1 through {TOWER_STORIES}.")
    seeds = GenerationSeeds(seed)
    geometry = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    base = geometry.levels[floor - 1]
    analysis = analyze_floor(base, exterior_door=geometry.exterior_door if floor == 1 else None)
    furnished = furnish_floor(analysis, seeds, floor)
    realized = {rid: furnished.assess_room(rid) for rid in furnished.rooms}
    return Scene(seed, floor, base, furnished, realized, build_environment(furnished, realized))
