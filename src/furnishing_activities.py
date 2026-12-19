"""Independent room affordances and realized activity assessment."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from floor_analysis import SIDES
from furnishing_circulation import endpoints, ordinary_network
from furnishing_experiment import ExperimentFloor, Kind, Placement
from furnishing_geometry import occupied_tiles
from furnishing_rectangles import nearby_steps
from furnishing_use import OrdinaryUse, room_uses
from maze.basemap import Position

ACTIVITIES = ("cooking", "eating", "reading", "writing")
ActivityVector = tuple[float, float, float, float]


@dataclass(frozen=True)
class Affordances:
    uses: dict[int, OrdinaryUse]
    chairs: frozenset[Position]
    preparation: dict[int, tuple[int, ...]]
    reading: dict[int, tuple[Position, ...]]
    tables: dict[int, tuple[Position, ...]]
    desks: dict[int, tuple[Position, ...]]
    reachable_clear: int


def room_affordances(floor: ExperimentFloor, room_id: int,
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


def assess_activities(floor: ExperimentFloor, room_id: int,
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
    scores = (score(cooking + .25 * accessible(evidence.preparation)),
              score(len(eating)),
              score(len(reading) + .25 * accessible(evidence.reading)),
              score(len(writing) + .25 * accessible(evidence.desks)))
    relationships = [p for group in (evidence.tables, evidence.desks, evidence.reading)
                     for seats in group.values() for p in seats]
    return RealizedActivities(scores, cooking, len(eating),
                              max(map(len, evidence.tables.values()), default=0),
                              len(reading), len(writing), len(serving),
                              sum(relationships.count(p) > 1 for p in set(relationships)),
                              len(evidence.chairs - serving - reading),
                              sum(bool(use.available) for use in evidence.uses.values()), evidence)
