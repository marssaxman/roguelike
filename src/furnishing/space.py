"""Functional clearance and soft architectural circulation scoring."""

from collections.abc import Mapping, Sequence, Set
from statistics import mean
from functools import lru_cache

from floor_analysis import RoomAnalysis, SIDES
from furnishing.model import FurnishingFloor, Kind, Placement, SpaceFactors
from furnishing.geometry import RoomAccess, aligned_ends, interaction_tiles, occupied_tiles
from maze.basemap import Position

DIRECTIONS = tuple((dx, dy) for _, dx, dy in SIDES)


def shifted(point: Position, direction: Position) -> Position:
    return point[0] + direction[0], point[1] + direction[1]


def perimeter(item: Placement) -> frozenset[Position]:
    return item.site.perimeter


def slots(item: Placement) -> tuple[tuple[Position, Position], ...]:
    return () if item.offering.kind is Kind.CHAIR else item.site.interaction_slots


def seat_directions(point: Position, items: Sequence[Placement]) -> tuple[Position, ...]:
    return tuple(d for other in items if other.offering.kind in (Kind.DESK, Kind.WORKTABLE)
                 for p, d in slots(other) if p == point)


def seat_index(items: Sequence[Placement]) -> dict[Position,tuple[Position,...]]:
    """Reverse index in acquisition and original slot order."""
    directions: dict[Position,list[Position]] = {}
    for item in items:
        if item.offering.kind in (Kind.DESK,Kind.WORKTABLE):
            for point,direction in slots(item):
                directions.setdefault(point,[]).append(direction)
    return {point:tuple(values) for point,values in directions.items()}


def clear_behind(point: Position, direction: Position, occupied: Mapping[Position, Placement],
                 reached: Set[Position]) -> bool:
    behind = shifted(point, direction)
    return behind in reached and behind not in occupied


@lru_cache(maxsize=2048)
def mean_slot_quality(total: int, partial: int, full: int) -> float:
    """Exact original mean of the three possible slot values.

    The largest catalogue perimeter has 20 slots (2×8). Its count
    combinations, and those of every smaller size, fit in 1,770 entries.
    Keep a bounded cache even for explicitly supplied noncatalogue poses.
    statistics.mean sums the actual binary floats exactly before rounding.
    """
    return mean([0.0]*(total-partial-full) + [2/3]*partial + [1.0]*full)


def clearance_quality(item: Placement, items: Sequence[Placement], occupied: Mapping[Position, Placement],
                      reached: Set[Position], room: RoomAnalysis, landings: Set[Position], *,
                      normals: tuple[Position,...] | None = None, exposed: frozenset[Position] | None = None) -> float:
    kind = item.offering.kind
    if kind is Kind.CHAIR:
        point = item.site.position
        if normals is None:
            normals = seat_directions(point, items)
        if normals:
            return float(any(clear_behind(point, d, occupied, reached) for d in normals))
        return sum(clear_behind(point, d, occupied, reached) for d in DIRECTIONS) / 4
    interaction_slots = item.site.clearance_slots
    partial = full = 0
    for point, behind in interaction_slots:
        occupant = occupied.get(point)
        immediate = (point in reached and (kind is not Kind.WORKTABLE or point not in landings)
                     and (occupant is None or (kind in (Kind.WORKTABLE, Kind.DESK)
                                               and occupant.offering.kind is Kind.CHAIR)))
        if immediate:
            if behind in reached and behind not in occupied:
                full += 1
            else:
                partial += 1
    if exposed is None:
        exposed = perimeter(item) & room.tiles
    crowd = sum(other.offering.kind is not Kind.CHAIR and not aligned_ends(item.site, other.site)
                for point in exposed if (other := occupied.get(point)) is not None)
    separation = 1 - crowd / max(1, len(exposed))
    return .8 * mean_slot_quality(len(interaction_slots),partial,full) + .2 * separation


def route_conflict(item: Placement, reached: Set[Position], route: Set[Position],
                   landings: Set[Position]) -> float:
    if item.offering.kind is Kind.CHAIR:
        return float(item.site.position in route)
    points = interaction_tiles(item.site) & reached
    if item.offering.kind is Kind.WORKTABLE:
        points -= landings
    return len(points & route) / max(1, len(points))


class RoomSpace:
    """Pre-placement geometry and scores, reused for each pose of one draw."""

    def __init__(self, state: RoomAccess, placed: Sequence[Placement]) -> None:
        self.room = state.room
        self.floor = state.floor
        self.items = tuple(item for item in placed if item.site.room_id == self.room.id)
        self.occupied = {point: item for item in self.items for point in occupied_tiles(item.site)}
        self.landings = state.floor.landings
        self.route = state.soft_route
        self.shoulders = frozenset(shifted(p, d) for p in self.route for d in DIRECTIONS) & self.room.tiles - self.route
        self.seats = seat_index(self.items)
        self.exposed = tuple(perimeter(item)&self.room.tiles for item in self.items)
        self.before_quality = tuple(clearance_quality(item, self.items, self.occupied, state.reached,
                                  self.room, self.landings, normals=self.seats.get(item.site.position,()),
                                  exposed=exposed) for item,exposed in zip(self.items,self.exposed))
        self.before_conflict = tuple(route_conflict(item, state.reached, self.route, self.landings)
                                     for item in self.items)
        self.before_reached = frozenset(state.reached)
        # An object's immediate interactions and exposed perimeter are one
        # tile away; withdrawal positions are at most two. Existing chairs
        # may gain a surface relationship only from a cardinally adjacent
        # candidate. Route conflict also depends only on those interactions.
        # Index every prior object within this conservative two-tile bound.
        dependencies: dict[Position,list[int]] = {}
        for index, prior in enumerate(self.items):
            affected = {(x+dx,y+dy) for x,y in occupied_tiles(prior.site)
                        for dx in range(-2,3) for dy in range(-2,3) if abs(dx)+abs(dy)<=2}
            for point in affected & self.room.tiles:
                dependencies.setdefault(point,[]).append(index)
        self.dependencies = {point:tuple(indices) for point,indices in dependencies.items()}

    def affected_indices(self, item: Placement, reached: Set[Position]) -> Sequence[int]:
        footprint = occupied_tiles(item.site)
        expected = self.before_reached if item.offering.kind is Kind.CHAIR else self.before_reached-footprint
        # A successfully inspected candidate preserves complete mechanical
        # connectivity. For other contexts (e.g. an arbitrary diagnostic
        # reachability set), fall back to the complete original evaluation.
        if reached != expected:
            return range(len(self.items))
        return sorted({index for point in footprint for index in self.dependencies.get(point,())})

    def score(self, item: Placement, reached: Set[Position]) -> SpaceFactors:
        footprint = occupied_tiles(item.site)
        occupied = self.occupied | {point: item for point in footprint}
        items = (*self.items, item)
        # A hypothetical surface can add directions to existing chairs. Its
        # directions follow all previously acquired surfaces; no prefix index
        # is mutated during candidate scoring.
        affected = self.affected_indices(item,reached)
        candidate_seats = (
            seat_index((item,)) if item.offering.kind in (Kind.DESK,Kind.WORKTABLE)
            and any(self.items[index].offering.kind is Kind.CHAIR for index in affected)
            else {}
        )
        quality = clearance_quality(item, items, occupied, reached, self.room, self.landings,
                                    normals=self.seats.get(item.site.position,()))
        changes = []
        for index in affected:
            prior = self.items[index]
            before = self.before_quality[index]
            after = clearance_quality(prior, items, occupied, reached,self.room,self.landings,
                                      normals=self.seats.get(prior.site.position,())+candidate_seats.get(prior.site.position,()),
                                      exposed=self.exposed[index])
            if after != before:
                changes.append((prior.offering.id,before,after))
        degradation = min(1.0, sum(max(0, before - after) for _, before, after in changes))
        clearance = 4 ** (quality - 1) * 2 ** -degradation
        conflict = route_conflict(item, reached, self.route, self.landings)
        conflicts = []
        for index in affected:
            prior = self.items[index]
            before = self.before_conflict[index]
            after = route_conflict(prior,reached,self.route,self.landings)
            if after != before:
                conflicts.append((prior.offering.id,before,after))
        increase = min(1.0, sum(max(0, after - before) for _, before, after in conflicts))
        shoulder_loss = len(footprint & self.shoulders) / max(1, len(self.shoulders))
        circulation = 4 ** -conflict * 2 ** (-increase - shoulder_loss)
        return SpaceFactors(clearance, circulation, quality, conflict, shoulder_loss, tuple(changes), tuple(conflicts))
