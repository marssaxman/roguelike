"""Detailed furnishing assessment for Tower Lab, benchmarks and audits."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from furnishing.activities import ActivityVector, Affordances, collect_affordances
from furnishing.circulation import OrdinaryNetwork, endpoints, ordinary_network
from furnishing.geometry import BedPose, RectSite, occupied_tiles
from furnishing.model import FurnishingFloor, Kind, Placement
from furnishing.use import UseAvailability, ordinary_availability
from maze.basemap import Position

if TYPE_CHECKING:
    from furnishing.floor import FurnishedFloor


@dataclass(frozen=True)
class OrdinaryUse(UseAvailability):
    critical: frozenset[Position] = frozenset()

    @property
    def conflict(self) -> float:
        return len(self.critical) / max(1, len(self.standing))


def ordinary_use(floor: FurnishingFloor, item: Placement, occupied: Mapping[Position, Placement],
                 reachable: frozenset[Position], network: OrdinaryNetwork,
                 critical_cache: dict[Position, bool]) -> OrdinaryUse:
    available = ordinary_availability(floor, item, occupied, reachable)
    critical = set()
    if network.connected:
        for point in available.standing:
            if point not in critical_cache:
                critical_cache[point] = network.critical(point)
            if critical_cache[point]:
                critical.add(point)
    return OrdinaryUse(available.standing, available.seated, frozenset(critical))


def room_uses(floor: FurnishingFloor, items: Sequence[Placement], occupied: Mapping[Position, Placement],
              network: OrdinaryNetwork, reachable: frozenset[Position] | None = None) -> dict[int, OrdinaryUse]:
    if reachable is None:
        reachable = network.reached
    cache: dict[Position, bool] = {}
    return {item.offering.id: ordinary_use(floor, item, occupied,
                                           reachable, network, cache)
            for item in items}


def assess_room_affordances(floor: FurnishingFloor, room_id: int,
                            furnishings: Sequence[Placement]) -> Affordances[OrdinaryUse]:
    """Measure room affordances and conflicts between users and circulation."""
    room = floor.analysis.rooms[room_id]
    local = tuple(p for p in furnishings if p.site.room_id == room_id)
    occupied = {tile: p for p in local for tile in occupied_tiles(p.site)}
    network = ordinary_network(endpoints(floor, room), room.tiles - occupied.keys())
    uses = room_uses(floor, local, occupied, network)
    return collect_affordances(local, uses, network.reached)


@dataclass(frozen=True)
class PhysicalOpportunity:
    furnishing_id: int
    kind: Kind
    positions: frozenset[Position]
    capacity: int


@dataclass(frozen=True)
class RealizedActivities:
    scores: ActivityVector
    cooking_stations: int
    dining_seats: int
    largest_table_group: int
    reading_seats: int
    writing_seats: int
    serving_seats: int
    shared_seats: int
    unassociated_chairs: int
    ordinarily_usable: int
    affordances: Affordances[OrdinaryUse]
    sleeping_places: int
    bathing_facilities: int
    comfortable_seats: int
    storage_facilities: int
    accessible_bathtubs: int
    accessible_washstands: int
    sleeping: tuple[PhysicalOpportunity, ...]
    bathing: tuple[PhysicalOpportunity, ...]
    lounging: tuple[PhysicalOpportunity, ...]
    storage: tuple[PhysicalOpportunity, ...]

    @property
    def capacities(self) -> tuple[int, int, int, int, int, int, int, int]:
        return (self.cooking_stations, self.dining_seats, self.reading_seats,
                self.writing_seats, self.sleeping_places, self.bathing_facilities,
                self.comfortable_seats, self.storage_facilities)


def assess_activities(floor: FurnishingFloor, room_id: int,
                      furnishings: Sequence[Placement]) -> RealizedActivities:
    evidence = assess_room_affordances(floor, room_id, furnishings)
    eating = {p for seats in evidence.tables.values() for p in seats}
    writing = {p for seats in evidence.desks.values() for p in seats}
    reading = {p for seats in evidence.reading.values() for p in seats}
    cooking = sum(bool(targets) for targets in evidence.preparation.values())
    serving = eating | writing
    def accessible(ids: Iterable[int]) -> int:
        return sum(bool(evidence.uses[i].available) for i in ids)

    def score(value: float) -> float:
        return value / (1 + value)
    original_scores = (score(cooking + .25 * accessible(evidence.preparation)),
              score(len(eating)),
              score(len(reading) + .25 * accessible(evidence.reading)),
              score(len(writing) + .25 * accessible(evidence.desks)))
    relationships = [p for group in (evidence.tables, evidence.desks, evidence.reading)
                     for seats in group.values() for p in seats]
    sleeping: list[PhysicalOpportunity] = []
    bathing: list[PhysicalOpportunity] = []
    lounging: list[PhysicalOpportunity] = []
    storage: list[PhysicalOpportunity] = []
    for item in furnishings:
        if item.site.room_id != room_id:
            continue
        positions = evidence.uses[item.offering.id].standing - floor.landings
        if not positions:
            continue
        kind = item.offering.kind
        capacity = 1
        if kind is Kind.BED:
            assert isinstance(item.site, RectSite) and isinstance(item.site.pose, BedPose)
            pose = item.site.pose
            width = pose.width if pose.back in ("north", "south") else pose.height
            capacity = min(width, len(positions))
            group = sleeping
        elif kind in (Kind.BATHTUB, Kind.WASHSTAND):
            group = bathing
        elif kind in (Kind.SETTEE, Kind.ARMCHAIR):
            capacity = len(positions) if kind is Kind.SETTEE else 1
            group = lounging
        elif kind in (Kind.CHEST, Kind.CUPBOARD, Kind.BOOKCASE, Kind.CABINET):
            group = storage
        else:
            continue
        if capacity:
            group.append(PhysicalOpportunity(item.offering.id, kind, positions, capacity))
    sleep_capacity = sum(p.capacity for p in sleeping)
    bath_capacity = sum(p.capacity for p in bathing)
    lounge_capacity = sum(p.capacity for p in lounging)
    storage_capacity = sum(p.capacity for p in storage)
    tubs = sum(p.kind is Kind.BATHTUB for p in bathing)
    washstands = sum(p.kind is Kind.WASHSTAND for p in bathing)
    scores: ActivityVector = (*original_scores, score(sleep_capacity), score(tubs+.5*washstands),
                              score(lounge_capacity), score(storage_capacity))
    return RealizedActivities(scores, cooking, len(eating),
                              max(map(len, evidence.tables.values()), default=0),
                              len(reading), len(writing), len(serving),
                              sum(relationships.count(p) > 1 for p in set(relationships)),
                              len(evidence.chairs - serving - reading),
                              sum(bool(use.available) for use in evidence.uses.values()), evidence,
                              sleep_capacity, bath_capacity, lounge_capacity, storage_capacity,
                              tubs, washstands, tuple(sleeping), tuple(bathing), tuple(lounging), tuple(storage))


def assess_room(furnished: FurnishedFloor, room_id: int) -> RealizedActivities:
    return assess_activities(furnished.architecture, room_id, furnished.rooms[room_id].placements)
