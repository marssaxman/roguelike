"""Opt-in local clearance, circulation and clear-patch preferences."""

from collections import defaultdict
from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass, replace
from itertools import product
from statistics import mean

from floor_analysis import RoomAnalysis, SIDES
from furnishing_experiment import ExperimentFloor, Kind, Placement, SpaceFactors, UseChange
from furnishing_circulation import ordinary_network
from furnishing_use import room_uses
from furnishing_geometry import RectSite, RoomAccess, aligned_ends, interaction_tiles, occupied_tiles
from maze.basemap import Position

DIRECTIONS = tuple((dx, dy) for _, dx, dy in SIDES)


@dataclass(frozen=True)
class SpaceRules:
    clearance: bool = False
    circulation: bool = False
    openness: bool = False

    @property
    def enabled(self) -> bool:
        return self.clearance or self.circulation or self.openness


def shifted(point: Position, direction: Position) -> Position:
    return point[0] + direction[0], point[1] + direction[1]


def perimeter(item: Placement) -> frozenset[Position]:
    cells = occupied_tiles(item.site)
    return frozenset(shifted(p, d) for p in cells for d in DIRECTIONS) - cells


def slots(item: Placement) -> tuple[tuple[Position, Position], ...]:
    if item.offering.kind is Kind.CHAIR:
        return ()
    cells = occupied_tiles(item.site)
    return tuple((p, d) for p in sorted(interaction_tiles(item.site)) for d in DIRECTIONS
                 if (p[0] - d[0], p[1] - d[1]) in cells)


def seat_directions(point: Position, items: Sequence[Placement]) -> tuple[Position, ...]:
    return tuple(d for other in items if other.offering.kind in (Kind.DESK, Kind.WORKTABLE)
                 for p, d in slots(other) if p == point)


def clear_behind(point: Position, direction: Position, occupied: Mapping[Position, Placement],
                 reached: Set[Position]) -> bool:
    behind = shifted(point, direction)
    return behind in reached and behind not in occupied


def clearance_quality(item: Placement, items: Sequence[Placement], occupied: Mapping[Position, Placement],
                      reached: Set[Position], room: RoomAnalysis, landings: Set[Position]) -> float:
    kind = item.offering.kind
    if kind is Kind.CHAIR:
        point = item.site.position
        normals = seat_directions(point, items)
        if normals:
            return float(any(clear_behind(point, d, occupied, reached) for d in normals))
        return sum(clear_behind(point, d, occupied, reached) for d in DIRECTIONS) / 4
    qualities = []
    for point, direction in slots(item):
        occupant = occupied.get(point)
        immediate = (point in reached and (kind is not Kind.WORKTABLE or point not in landings)
                     and (occupant is None or (kind in (Kind.WORKTABLE, Kind.DESK)
                                               and occupant.offering.kind is Kind.CHAIR)))
        behind = immediate and clear_behind(point, direction, occupied, reached)
        qualities.append((2 * immediate + behind) / 3)
    exposed = perimeter(item) & room.tiles
    crowd = sum(other.offering.kind is not Kind.CHAIR and not aligned_ends(item.site, other.site)
                for point in exposed if (other := occupied.get(point)) is not None)
    separation = 1 - crowd / max(1, len(exposed))
    return .8 * mean(qualities) + .2 * separation


def route_conflict(item: Placement, reached: Set[Position], route: Set[Position],
                   landings: Set[Position]) -> float:
    if item.offering.kind is Kind.CHAIR:
        return float(item.site.position in route)
    points = interaction_tiles(item.site) & reached
    if item.offering.kind is Kind.WORKTABLE:
        points -= landings
    return len(points & route) / max(1, len(points))


def clear_patches(cells: Set[Position], size: int = 3) -> tuple[frozenset[Position], ...]:
    return tuple(patch for x, y in sorted(cells)
                 if (patch := frozenset((x + dx, y + dy)
                                        for dx, dy in product(range(size), repeat=2))) <= cells)


class RoomSpace:
    """Pre-placement geometry and scores, reused for each pose of one draw."""

    def __init__(self, state: RoomAccess, placed: Sequence[Placement], rules: SpaceRules) -> None:
        self.room = state.room
        self.rules = rules
        self.floor = state.floor
        self.ordinary = state.ordinary if state.circulation.in_use else None
        self.items = tuple(item for item in placed if item.site.room_id == self.room.id)
        self.occupied = {point: item for item in self.items for point in occupied_tiles(item.site)}
        self.before_use = room_uses(self.floor, self.items, self.occupied, self.ordinary.network) if self.ordinary else {}
        self.landings = state.floor.landings
        self.route = state.soft_route
        self.shoulders = frozenset(shifted(p, d) for p in self.route for d in DIRECTIONS) & self.room.tiles - self.route
        self.before_quality = tuple(clearance_quality(item, self.items, self.occupied, state.reached,
                                  self.room, self.landings) for item in self.items) if rules.clearance else ()
        self.before_conflict = tuple(route_conflict(item, state.reached, self.route, self.landings)
                                     for item in self.items) if rules.circulation else ()
        self.architectural_patches = len(clear_patches(self.room.tiles)) if rules.openness else 0
        self.patches = clear_patches(self.room.tiles - self.occupied.keys()) if rules.openness else ()
        self.incidence: dict[Position, set[int]] = defaultdict(set)
        for index, patch in enumerate(self.patches):
            for point in patch:
                self.incidence[point].add(index)

    def score(self, item: Placement, reached: Set[Position]) -> SpaceFactors:
        footprint = occupied_tiles(item.site)
        occupied = self.occupied | {point: item for point in footprint}
        items = (*self.items, item)
        quality = conflict = shoulder_loss = 0.0
        lost = 0
        clearance = circulation = openness = 1.0
        changes: tuple[tuple[int, float, float], ...] = ()
        conflicts: tuple[tuple[int, float, float], ...] = ()
        if self.rules.clearance:
            quality = clearance_quality(item, items, occupied, reached, self.room, self.landings)
            changes = tuple((prior.offering.id, before, after)
                            for prior, before in zip(self.items, self.before_quality)
                            if (after := clearance_quality(prior, items, occupied, reached,
                                                           self.room, self.landings)) != before)
            degradation = min(1.0, sum(max(0, before - after) for _, before, after in changes))
            clearance = 4 ** (quality - 1) * 2 ** -degradation
        if self.rules.circulation:
            conflict = route_conflict(item, reached, self.route, self.landings)
            conflicts = tuple((prior.offering.id, before, after)
                              for prior, before in zip(self.items, self.before_conflict)
                              if (after := route_conflict(prior, reached, self.route, self.landings)) != before)
            increase = min(1.0, sum(max(0, after - before) for _, before, after in conflicts))
            shoulder_loss = len(footprint & self.shoulders) / max(1, len(self.shoulders))
            circulation = 4 ** -conflict * 2 ** (-increase - shoulder_loss)
        if self.rules.openness:
            lost = len(set().union(*(self.incidence.get(point, set()) for point in footprint)))
            w, h = (item.site.pose.width, item.site.pose.height) if isinstance(item.site, RectSite) else (1, 1)
            normalizer = max(1, min((w + 2) * (h + 2), self.architectural_patches))
            openness = 3 ** (-lost / normalizer)
        result = SpaceFactors(clearance, circulation, openness, quality, conflict, shoulder_loss,
                              lost, len(self.patches), self.architectural_patches, changes, conflicts)
        if self.ordinary is None:
            return result
        after_network = ordinary_network(self.ordinary.network.endpoints, self.ordinary.network.clear - footprint)
        after_uses = room_uses(self.floor, items, occupied, after_network)
        new = after_uses[item.offering.id]
        use_changes = tuple(UseChange(identity, len(before.standing), len(after_uses[identity].standing),
                                     len(before.seated), len(after_uses[identity].seated),
                                     len(before.critical), len(after_uses[identity].critical))
                            for identity, before in self.before_use.items() if before != after_uses[identity])
        degradation = min(1.0, sum(max(0, after_uses[identity].conflict - before.conflict)
                                   for identity, before in self.before_use.items()))
        use = 2 ** (-new.conflict - degradation)
        return replace(result, use=use, use_standing=len(new.standing), use_seated=len(new.seated),
                       use_critical=len(new.critical), use_changes=use_changes, use_enabled=True)


def patch_field(floor: ExperimentFloor, placed: Sequence[Placement]) -> dict[Position, int]:
    occupied = {p for item in placed for p in occupied_tiles(item.site)}
    values = {p: 0 for room in floor.analysis.rooms.values() for p in room.tiles - occupied}
    for room in floor.analysis.rooms.values():
        for patch in clear_patches(room.tiles - occupied):
            for point in patch:
                values[point] += 1
    return values
