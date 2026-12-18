"""The fixed-inventory furnishing experiment on a measured floor."""

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from itertools import combinations
from math import isfinite, pow, prod

from numpy.random import Generator

from floor_analysis import FloorAnalysis, RoomAnalysis, SIDES
from maze.basemap import Position


class Kind(str, Enum):
    RANGE = "range"
    WORKTABLE = "worktable"
    CUPBOARD = "cupboard"
    BOOKCASE = "bookcase"
    DESK = "desk"
    CHAIR = "chair"


SYMBOLS = {
    Kind.RANGE: "R",
    Kind.WORKTABLE: "T",
    Kind.CUPBOARD: "C",
    Kind.BOOKCASE: "B",
    Kind.DESK: "D",
    Kind.CHAIR: "h",
}
WALL_KINDS = frozenset((Kind.RANGE, Kind.CUPBOARD, Kind.BOOKCASE))
INVENTORY = (
    Kind.RANGE, Kind.DESK, Kind.WORKTABLE,
    Kind.CUPBOARD, Kind.CUPBOARD,
    Kind.BOOKCASE, Kind.BOOKCASE, Kind.BOOKCASE,
    Kind.CHAIR, Kind.CHAIR, Kind.CHAIR,
)

# These are starting guesses for the experiment. Each row is the candidate's
# preference towards kinds already placed.
AFFINITIES: Mapping[Kind, Mapping[Kind, float]] = {
    Kind.RANGE: {Kind.WORKTABLE: 4.0},
    Kind.WORKTABLE: {Kind.RANGE: 6.0},
    Kind.CUPBOARD: {Kind.WORKTABLE: 6.0, Kind.RANGE: 3.0},
    Kind.BOOKCASE: {Kind.DESK: 4.0, Kind.BOOKCASE: 1.5, Kind.RANGE: 0.2},
    Kind.DESK: {Kind.BOOKCASE: 4.0, Kind.RANGE: 0.2},
    Kind.CHAIR: {Kind.DESK: 6.0, Kind.WORKTABLE: 6.0},
}


@dataclass(frozen=True)
class Offering:
    id: int
    kind: Kind


@dataclass(frozen=True)
class Site:
    room_id: int
    position: Position
    working_face: Position  # For a passable chair, this is the seat itself.


@dataclass(frozen=True)
class Placement:
    offering: Offering
    site: Site


@dataclass(frozen=True)
class ExperimentFloor:
    analysis: FloorAnalysis
    lane: tuple[Position, ...]
    approaches: frozenset[Position]
    landings: frozenset[Position]
    walkable: frozenset[Position]


@dataclass(frozen=True)
class Draw:
    offering: Offering
    quantile: float


@dataclass(frozen=True)
class Influence:
    source: Placement
    proximity: float
    multiplier: float

    @property
    def factor(self) -> float:
        return pow(self.multiplier, self.proximity)


@dataclass(frozen=True)
class WeightedSite:
    site: Site
    architectural_factors: tuple[tuple[str, float], ...]
    influences: tuple[Influence, ...] = ()

    @property
    def architectural_weight(self) -> float:
        return prod((factor for _, factor in self.architectural_factors), start=1.0)

    @property
    def weight(self) -> float:
        return self.architectural_weight * prod((influence.factor for influence in self.influences), start=1.0)


@dataclass(frozen=True)
class Decision:
    draw: Draw
    selected: WeightedSite | None
    alternative: WeightedSite | None
    candidate_count: int
    total_weight: float
    skip_reason: str | None = None


@dataclass(frozen=True)
class Layout:
    placements: tuple[Placement, ...]
    decisions: tuple[Decision, ...]


@dataclass(frozen=True)
class Comparison:
    control: Layout
    with_affinities: Layout
    affinity_first: bool

    @property
    def layouts(self) -> tuple[Layout, Layout]:
        return (self.with_affinities, self.control) if self.affinity_first else (self.control, self.with_affinities)


@dataclass(frozen=True)
class Separation:
    first: Offering
    second: Offering
    declared_affinity: bool
    steps: int | None
    relation: str
    applied_factor: float | None


def _walk(
    start: Position, walkable: frozenset[Position],
) -> tuple[dict[Position, int], dict[Position, Position]]:
    """Cardinal flood fill, retaining predecessors for a reproducible path."""
    if start not in walkable:
        return {}, {}
    distances = {start: 0}
    previous = {}
    pending = deque([start])
    while pending:
        x, y = position = pending.popleft()
        for _, dx, dy in SIDES:
            neighbor = x + dx, y + dy
            if neighbor in walkable and neighbor not in distances:
                distances[neighbor] = distances[position] + 1
                previous[neighbor] = position
                pending.append(neighbor)
    return distances, previous


def prepare_floor(analysis: FloorAnalysis) -> ExperimentFloor:
    """Reserve one tile-wide approach between landings on the measured room route."""
    if analysis.destination is None:
        raise ValueError("The furnishing experiment requires an upward landing.")
    landings = frozenset((analysis.arrival, analysis.destination))
    approaches = frozenset(edge.approach for room in analysis.rooms.values() for edge in room.openings)
    walkable = frozenset(tile for room in analysis.rooms.values() for tile in room.tiles) | frozenset(
        edge.position for room in analysis.rooms.values() for edge in room.openings if edge.neighbor is not None
    )
    route = analysis.shortest_route
    route_tiles = set(tile for room_id in route for tile in analysis.rooms[room_id].tiles)
    for first, second in zip(route, route[1:]):
        route_tiles.update(edge.position for edge in analysis.rooms[first].openings if edge.neighbor == second)
    _, previous = _walk(analysis.arrival, frozenset(route_tiles))
    lane = [analysis.destination]
    while lane[-1] != analysis.arrival:
        if lane[-1] not in previous:
            raise ValueError("The measured stair route has no cardinal tile path.")
        lane.append(previous[lane[-1]])

    reachable, _ = _walk(analysis.arrival, walkable)
    if not (approaches | landings).issubset(reachable):
        raise ValueError("The measured floor has unreachable landings or opening approaches.")
    return ExperimentFloor(analysis, tuple(reversed(lane)), approaches, landings, walkable)


def _wall_faces(room: RoomAnalysis) -> dict[Position, set[Position]]:
    directions = {side: (dx, dy) for side, dx, dy in SIDES}
    faces: dict[Position, set[Position]] = {}
    for run in room.wall_runs:
        dx, dy = directions[run.side]
        for x, y in run.tiles:
            faces.setdefault((x, y), set()).add((x - dx, y - dy))
    return faces


def legal_sites(floor: ExperimentFloor, kind: Kind, placed: Sequence[Placement]) -> tuple[Site, ...]:
    """Enumerate unique sites, preserving local approaches and all working faces."""
    occupied = {item.site.position for item in placed}
    blockers = {item.site.position for item in placed if item.offering.kind is not Kind.CHAIR}
    protected = floor.landings | floor.approaches | frozenset(floor.lane)
    sites: list[Site] = []
    for room_id, room in sorted(floor.analysis.rooms.items()):
        free = room.tiles - blockers
        required = (floor.landings | floor.approaches) & room.tiles
        required |= frozenset(item.site.working_face for item in placed if item.site.room_id == room_id)
        if not required or not required.issubset(free):
            continue
        start = min(required)
        current, _ = _walk(start, free)
        if not required.issubset(current):
            continue
        candidates = room.tiles - occupied - floor.landings
        if kind is Kind.CHAIR:
            sites.extend(Site(room_id, position, position) for position in sorted(candidates & current.keys()))
            continue
        wall_faces = _wall_faces(room) if kind in WALL_KINDS else None
        for position in sorted(candidates - protected - required):
            if wall_faces is not None:
                faces = wall_faces.get(position, set())
            else:
                x, y = position
                faces = {(x + dx, y + dy) for _, dx, dy in SIDES}
            remaining = free - {position}
            if not faces.intersection(remaining):
                continue
            reachable, _ = _walk(start, remaining)
            available = faces.intersection(reachable)
            if required.issubset(reachable) and available:
                sites.append(Site(room_id, position, min(available)))
    return tuple(sites)


def prepare_draws(rng: Generator, *, reverse: bool = False) -> tuple[Draw, ...]:
    """Match each offering with its own quantile before arranging the sequence."""
    offerings = tuple(Offering(index, kind) for index, kind in enumerate(INVENTORY, 1))
    draws = tuple(Draw(offering, float(quantile)) for offering, quantile in zip(offerings, rng.random(len(offerings))))
    # Establish a range and a desk in either order, then shuffle the remainder.
    first = rng.permutation(2)
    rest = rng.permutation(len(draws) - 2) + 2
    order = (*first, *rest)
    ordered = tuple(draws[int(index)] for index in order)
    return ordered[::-1] if reverse else ordered


def architectural_factors(floor: ExperimentFloor, kind: Kind, site: Site) -> tuple[tuple[str, float], ...]:
    """Positive preferences using measured geometry, independent of furniture kinds."""
    room = floor.analysis.rooms[site.room_id]
    x, y = site.position
    neighbors = {(x + dx, y + dy) for _, dx, dy in SIDES}
    factors = [("base", 1.0)]
    if kind in WALL_KINDS:
        length = max(len(run.tiles) for run in room.wall_runs if site.position in run.tiles)
        factors.append(("wall run length", 1 + 0.25 * min(4, length - 1)))
    if kind is not Kind.CHAIR:
        factors.append(("space around site", 1 + 0.25 * (len(neighbors & room.tiles) - 1)))
    if kind in (Kind.BOOKCASE, Kind.DESK):
        factors.append(("quiet room", 1 / (1 + 0.3 * max(0, room.degree - 1))))
        factors.append(("distance from through lane", 0.7 if neighbors.intersection(floor.lane) else 1.0))
    if kind is Kind.CHAIR:
        factors.append(("outside through lane and approaches",
                        0.25 if site.position in floor.lane or site.position in floor.approaches else 1.0))
    return tuple(factors)


def proximity(analysis: FloorAnalysis, first: Site, second: Site) -> float:
    """Proximity exponent for the experiment's deliberately coarse distance rule."""
    if first.room_id == second.room_id:
        x, y = first.position
        other_x, other_y = second.position
        return 1.0 if abs(x - other_x) + abs(y - other_y) == 1 else 0.6
    return max(
        (0.35 if edge.kind == "passage" else 0.2
         for edge in analysis.rooms[first.room_id].openings if edge.neighbor == second.room_id),
        default=0.0,
    )


def affinity_influences(
    analysis: FloorAnalysis, kind: Kind, site: Site, placed: Sequence[Placement],
    affinities: Mapping[Kind, Mapping[Kind, float]],
) -> tuple[Influence, ...]:
    """Apply only the closest instance of each explicitly preferred kind."""
    influences = []
    preferences = affinities.get(kind, {})
    for other_kind, multiplier in sorted(preferences.items()):
        if multiplier == 1:
            continue
        nearest = None
        nearest_proximity = 0.0
        for item in placed:
            if item.offering.kind is not other_kind:
                continue
            exponent = proximity(analysis, site, item.site)
            if exponent > nearest_proximity:
                nearest, nearest_proximity = item, exponent
        if nearest is not None:
            influences.append(Influence(nearest, nearest_proximity, multiplier))
    return tuple(influences)


def _select(candidates: Sequence[WeightedSite], draw: Draw) -> Decision:
    """Use the preassigned quantile and retain draw-time evidence."""
    total = sum(candidate.weight for candidate in candidates)
    target = draw.quantile * total
    accumulated = 0.0
    selected = candidates[-1]
    for candidate in candidates:
        accumulated += candidate.weight
        if target < accumulated:
            selected = candidate
            break
    alternative = max((candidate for candidate in candidates if candidate != selected),
                      key=lambda candidate: candidate.weight, default=None)
    return Decision(draw, selected, alternative, len(candidates), total)


def generate_layout(
    floor: ExperimentFloor, draws: Sequence[Draw], *,
    affinities: Mapping[Kind, Mapping[Kind, float]] | None = None,
) -> Layout:
    """Place each offering once, with optional furniture affinities."""
    preferences = affinities if affinities is not None else {}
    for kind, neighbors in preferences.items():
        for neighbor, multiplier in neighbors.items():
            if not isfinite(multiplier) or multiplier <= 0:
                raise ValueError(f"Affinity {kind.value} to {neighbor.value} must be positive and finite.")
    placed: list[Placement] = []
    decisions = []
    for draw in draws:
        kind = draw.offering.kind
        sites = legal_sites(floor, kind, placed)
        if not sites:
            if kind is Kind.CHAIR:
                reason = "No unoccupied reachable seat outside the landings."
            elif kind in WALL_KINDS:
                reason = "No free wall site with a reachable working face and protected circulation."
            else:
                reason = "No free site with a reachable working face and protected circulation."
            decisions.append(Decision(draw, None, None, 0, 0.0, reason))
            continue
        candidates = [
            WeightedSite(
                site, architectural_factors(floor, kind, site),
                affinity_influences(floor.analysis, kind, site, placed, preferences),
            )
            for site in sites
        ]
        decision = _select(candidates, draw)
        decisions.append(decision)
        assert decision.selected is not None
        placed.append(Placement(draw.offering, decision.selected.site))
    return Layout(tuple(placed), tuple(decisions))


def compare_layouts(
    floor: ExperimentFloor, rng: Generator, *, reverse: bool = False,
    affinities: Mapping[Kind, Mapping[Kind, float]] = AFFINITIES,
) -> Comparison:
    """Use identical inputs and neutralize only the directed multipliers for the control."""
    draws = prepare_draws(rng, reverse=reverse)
    affinity_first = bool(rng.integers(2))
    neutral = {kind: {other: 1.0 for other in preferences} for kind, preferences in affinities.items()}
    control = generate_layout(floor, draws, affinities=neutral)
    related = generate_layout(floor, draws, affinities=affinities)
    return Comparison(control, related, affinity_first)


def _room_relation(analysis: FloorAnalysis, first: Site, second: Site) -> str:
    if first.room_id == second.room_id:
        return "same room"
    room = analysis.rooms[first.room_id]
    for edge in room.openings:
        if edge.neighbor == second.room_id:
            return f"across {edge.kind}"
    if second.room_id in room.shared_walls_only:
        return "shared wall"
    return "separate rooms"


def measure_separations(
    floor: ExperimentFloor, layout: Layout, affinities: Mapping[Kind, Mapping[Kind, float]] = AFFINITIES,
) -> tuple[Separation, ...]:
    """Measure all offering pairs, including omitted ones, at their working faces."""
    offerings = sorted((decision.draw.offering for decision in layout.decisions), key=lambda offering: offering.id)
    placed = {item.offering.id: item.site for item in layout.placements}
    walkable = floor.walkable - {item.site.position for item in layout.placements if item.offering.kind is not Kind.CHAIR}
    distances = {offering_id: _walk(site.working_face, walkable)[0] for offering_id, site in placed.items()}
    actual_factors = {
        frozenset((decision.draw.offering.id, influence.source.offering.id)): influence.factor
        for decision in layout.decisions if decision.selected is not None
        for influence in decision.selected.influences
    }
    separations = []
    for first, second in combinations(offerings, 2):
        declared = (affinities.get(first.kind, {}).get(second.kind, 1.0) != 1.0
                    or affinities.get(second.kind, {}).get(first.kind, 1.0) != 1.0)
        first_site, second_site = placed.get(first.id), placed.get(second.id)
        steps = None
        relation = "omitted"
        if first_site is not None and second_site is not None:
            steps = distances[first.id].get(second_site.working_face)
            relation = _room_relation(floor.analysis, first_site, second_site)
        separations.append(Separation(
            first, second, declared, steps, relation, actual_factors.get(frozenset((first.id, second.id))),
        ))
    return tuple(separations)
