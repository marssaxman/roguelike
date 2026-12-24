"""Derive household destinations from the actual production furnishings."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np
import tcod.path

from actions import ORDINARY_ACTION_TICKS
from floor_analysis import analyze_floor
from furnishing import FurnishedFloor, Kind, Placement, occupied_tiles
from furnishing.activities import room_affordances
from furnishing.model import prepare_floor
from furnishing.geometry import nearby_steps
import furniture_movement as physical
from doors import route_cost, blocking_for_routes, DOOR_OPERATION_TICKS
from household.motivation import Activity, Capability
from maze.basemap import Position

if TYPE_CHECKING:
    from entity import Actor
    from game_map import GameMap

CARDINAL = ((-1, 0), (0, -1), (0, 1), (1, 0))
UNREACHABLE = np.iinfo(np.int32).max


def adjacent(point: Position) -> tuple[Position, ...]:
    return tuple((point[0] + dx, point[1] + dy) for dx, dy in CARDINAL)


def legal_approaches(floor: GameMap, point: Position) -> tuple[tuple[Position, int], ...]:
    """Static legal steps into a furniture tile, including from other furniture."""
    approaches = []
    for source in adjacent(point):
        if floor.in_bounds(*source):
            ticks = physical.step_ticks(floor, source, point, careful=True, ordinary_ticks=ORDINARY_ACTION_TICKS)
            if ticks is not None:
                approaches.append((source, ticks))
    return tuple(approaches)


@dataclass(frozen=True)
class Opportunity:
    activity: Activity
    capability: Capability
    position: Position
    quality: float = 1.
    furnishing: Placement | None = None
    seat: Placement | None = None

    def valid(self, floor: GameMap) -> bool:
        for item in (self.furnishing, self.seat):
            if item is not None:
                current = floor.furniture_by_id.get((item.site.room_id, item.offering.id))
                if current is not item and current != item:
                    return False
        if self.seat is not None:
            current = floor.furniture_at.get(self.position)
            return (current is self.seat or current == self.seat) and physical.occupiable(floor, self.position)
        return bool(floor.in_bounds(*self.position) and floor.walkable[self.position])


@dataclass(frozen=True)
class Environment:
    opportunities: tuple[Opportunity, ...]
    room_at: dict[Position, int]
    room_destinations: dict[int, tuple[Position, ...]]
    # Rebuilt alongside opportunities when GameMap derives its terrain masks.
    # Base costs are static; occupancy and actor-specific duration are not.
    furniture_approaches: dict[Position, tuple[tuple[Position, int], ...]] = field(default_factory=dict)


def build_environment(floor: GameMap, furnished: FurnishedFloor | None = None) -> Environment:
    room_at = {point: room.id for room in floor.base_map.rooms for point in room.tiles()}
    reserved = {point for point in (floor.entry_location, floor.exit_location) if point is not None}
    destinations = {}
    for room in sorted(floor.base_map.rooms, key=lambda room: room.id):
        points = [p for p in sorted(room.tiles()) if floor.walkable[p] and p not in reserved]
        if points:
            cx = sum(p[0] for p in points) / len(points)
            cy = sum(p[1] for p in points) / len(points)
            destinations[room.id] = tuple(sorted(points, key=lambda p: ((p[0]-cx)**2+(p[1]-cy)**2, p))[:3])
    if not floor.furnished_rooms:
        return Environment((), room_at, destinations)
    if furnished is None:
        furnished = FurnishedFloor(prepare_floor(analyze_floor(floor.base_map)), floor.furnished_rooms)
    approaches = {point: legal_approaches(floor, point) for point, item in floor.furniture_at.items()
                  if physical.profile(item) is not None}
    opportunities = []
    for room_id, furnished_room in sorted(furnished.rooms.items()):
        evidence = room_affordances(furnished.architecture, room_id, furnished_room.placements)
        by_id = {item.offering.id: item for item in furnished_room.placements}
        for identity, positions in sorted(evidence.tables.items()):
            item = by_id[identity]
            for point in positions:
                opportunities.append(Opportunity(Activity.EAT, Capability.DINE, point, 1., item, floor.furniture_at[point]))
            # A pet can eat from the floor near the same assumed meal supply.
            for point in sorted(evidence.uses[identity].standing - reserved):
                opportunities.append(Opportunity(Activity.EAT, Capability.FEED, point, 1., item))
        for identity, positions in sorted(evidence.reading.items()):
            item = by_id[identity]
            for point in positions:
                opportunities.append(Opportunity(Activity.READ, Capability.READ, point, 1., item, floor.furniture_at[point]))
            for point in sorted(evidence.uses[identity].standing - reserved):
                opportunities.append(Opportunity(Activity.READ, Capability.READ, point, .65, item))
        for item in furnished_room.placements:
            kind = item.offering.kind
            if kind is Kind.GUARD_STATION:
                post = item.site.working_face
                if floor.walkable[post]:
                    opportunities.append(Opportunity(Activity.WATCH, Capability.WATCH, post, 1., item))
                    clear = frozenset(p for p in furnished.architecture.analysis.rooms[room_id].tiles
                                      if floor.walkable[p] and p not in reserved)
                    for point in sorted(nearby_steps((post,), clear, radius=2)):
                        if point != post:
                            opportunities.append(Opportunity(Activity.SEEK, Capability.SEEK, point, 1., item))
            if kind not in (Kind.CHAIR, Kind.ARMCHAIR, Kind.SETTEE, Kind.BED):
                continue
            for point in sorted(occupied_tiles(item.site)):
                if not any(floor.walkable[p] for p, _ in approaches[point]):
                    continue
                if kind is Kind.BED:
                    opportunities.append(Opportunity(Activity.SLEEP, Capability.SLEEP, point, 1., item, item))
                else:
                    quality = .7 if kind is Kind.CHAIR else 1.
                    opportunities.append(Opportunity(Activity.REST, Capability.REST, point, quality, item, item))
    # Stable order without relying on object hash order.
    return Environment(tuple(opportunities), room_at, destinations, approaches)


def environment(floor: GameMap) -> Environment:
    if floor.household_environment is None:
        floor.household_environment = build_environment(floor)
    return floor.household_environment


class Routes:
    """A single ordinary production path field, with legal furniture endpoints."""
    def __init__(self, actor: Actor) -> None:
        self.actor = actor
        self.floor = floor = actor.gamemap
        self.origin = actor.x, actor.y
        self.furniture_approaches = environment(floor).furniture_approaches
        self.blocked = blocking_for_routes(actor)
        self.blocked.update(p for p in (floor.entry_location, floor.exit_location) if p is not None and p != self.origin)
        cost = route_cost(actor)
        for point in self.blocked:
            cost[point] = 0
        ordinary = actor.action_duration(ORDINARY_ACTION_TICKS)
        self.finder = tcod.path.Pathfinder(tcod.path.SimpleGraph(cost=cost, cardinal=ordinary, diagonal=ordinary))
        if floor.walkable[self.origin]:
            self.finder.add_root(self.origin)
        else:
            for point in adjacent(self.origin):
                if floor.in_bounds(*point) and cost[point]:
                    ticks = physical.step_ticks(floor, self.origin, point, careful=False, ordinary_ticks=ORDINARY_ACTION_TICKS)
                    if ticks is not None:
                        extra = DOOR_OPERATION_TICKS if cost[point] == 2 else 0
                        opening = actor.action_duration(extra) if extra else 0
                        self.finder.add_root(point, actor.action_duration(ticks) + opening)
        self.finder.resolve()
        self.distances = self.finder.distance
        self.approaches: dict[Position, tuple[int, Position] | None] = {}

    def approach(self, point: Position) -> tuple[int, Position] | None:
        if point not in self.approaches:
            self.approaches[point] = self._approach(point)
        return self.approaches[point]

    def _approach(self, point: Position) -> tuple[int, Position] | None:
        if point == self.origin:
            return 0, point
        if point in self.blocked or not self.floor.in_bounds(*point):
            return None
        if self.floor.walkable[point]:
            distance = int(self.distances[point])
            return (distance, point) if distance < UNREACHABLE else None
        options = []
        approaches = self.furniture_approaches.get(point)
        if approaches is None:
            # A manually supplied environment or a non-catalogued destination.
            approaches = legal_approaches(self.floor, point)
        for p, ticks in approaches:
            if p in self.blocked:
                continue
            distance = 0 if p == self.origin else int(self.distances[p])
            if distance == UNREACHABLE:
                continue
            options.append((distance + self.actor.action_duration(ticks), p))
        return min(options, default=None)

    def path(self, target: Position, approach: Position) -> list[Position]:
        path = [] if approach == self.origin else [(int(x), int(y)) for x, y in self.finder.path_to(approach)]
        if path and path[0] == self.origin:
            path.pop(0)
        if target != approach:
            path.append(target)
        return path
