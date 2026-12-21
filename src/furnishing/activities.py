"""Independent room affordances and realized activity assessment."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from floor_analysis import SIDES
from furnishing.circulation import endpoints, ordinary_network
from furnishing.model import FurnishingFloor, Kind, Placement
from furnishing.geometry import BedPose, RectSite, nearby_steps, occupied_tiles
from furnishing.use import OrdinaryUse, room_uses
from maze.basemap import Position

ACTIVITIES = ("cooking", "eating", "reading", "writing", "sleeping", "bathing", "lounging", "storage")
ActivityVector = tuple[float, float, float, float, float, float, float, float]
ActivityDemand = ActivityVector | tuple[float, float, float, float]


def activity_vector(demand: ActivityDemand) -> ActivityVector:
    if len(demand) == 4:
        return (*demand, 0., 0., 0., 0.)
    return demand


@dataclass(frozen=True)
class Affordances:
    uses: dict[int, OrdinaryUse]
    chairs: frozenset[Position]
    preparation: dict[int, tuple[int, ...]]
    reading: dict[int, tuple[Position, ...]]
    tables: dict[int, tuple[Position, ...]]
    desks: dict[int, tuple[Position, ...]]
    reachable_clear: int


def room_affordances(floor: FurnishingFloor, room_id: int,
                     furnishings: Sequence[Placement]) -> Affordances:
    room = floor.analysis.rooms[room_id]
    local = tuple(p for p in furnishings if p.site.room_id == room_id)
    occupied = {tile: p for p in local for tile in occupied_tiles(p.site)}
    network = ordinary_network(endpoints(floor, room), room.tiles - occupied.keys())
    uses = room_uses(floor, local, occupied, network)
    by_kind = {kind: [p.offering.id for p in local if p.offering.kind is kind] for kind in Kind}
    chairs = frozenset(tile for identity in by_kind[Kind.CHAIR] for tile in uses[identity].seated)
    preparation = {}
    for identity in by_kind[Kind.RANGE]:
        distances = nearby_steps(tuple(uses[identity].standing), network.reached)
        preparation[identity] = tuple(t for t in by_kind[Kind.WORKTABLE]
                                      if uses[t].standing & distances.keys())
    reading = {}
    for identity in by_kind[Kind.BOOKCASE]:
        distances = nearby_steps(tuple(uses[identity].standing), network.reached)
        reading[identity] = tuple(sorted((x, y) for x, y in chairs
                                  if any(distances.get((x+dx,y+dy), 6) < 5 for _,dx,dy in SIDES)))
    tables = {identity: tuple(sorted(uses[identity].seated)) for identity in by_kind[Kind.WORKTABLE]}
    desks = {identity: tuple(sorted(uses[identity].seated)) for identity in by_kind[Kind.DESK]}
    return Affordances(uses, chairs, preparation, reading, tables, desks, len(network.reached))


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
    affordances: Affordances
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
    evidence = room_affordances(floor, room_id, furnishings)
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
        elif kind in (Kind.CHEST, Kind.CUPBOARD, Kind.BOOKCASE):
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
