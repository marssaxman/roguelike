"""Sequential experimental furnishing on a measured floor."""

from collections import Counter, deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import Enum, IntEnum
from itertools import combinations
from math import isfinite, pow, prod
from time import perf_counter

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


class Condition(str, Enum):
    ARCHITECTURE = "architecture"
    AFFINITY = "affinity"
    SPATIAL = "spatial"


class Rejection(IntEnum):
    OUTSIDE_ROOM = 1
    OCCUPIED = 2
    LANDING = 3
    PROTECTED = 4
    WORKING_FACE = 5
    UNREACHABLE_ROOM = 6
    UNREACHABLE_SEAT = 7
    NEEDS_WALL = 8
    NO_FREE_FACE = 9
    BLOCKS_ACCESS = 10
    UNREACHABLE_FACE = 11
    CIRCULATION_ENDPOINT = 12
    FIXED_LANE = 13
    BLOCKS_CIRCULATION = 14
    INVALID_CIRCULATION_PREFIX = 15
    NO_ASSEMBLY_SEAT = 16


DEFAULT_CONDITIONS = (Condition.ARCHITECTURE, Condition.AFFINITY)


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

SPATIAL_TARGETS = {
    Kind.CHAIR: (Kind.DESK, Kind.WORKTABLE),
    Kind.WORKTABLE: (Kind.RANGE,),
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
class SpatialInfluence:
    source: Placement
    multiplier: float
    reason: str


@dataclass(frozen=True)
class UseChange:
    identity: int
    before_standing: int
    after_standing: int
    before_seated: int
    after_seated: int
    before_critical: int
    after_critical: int

    @property
    def lost_available(self) -> bool:
        return self.before_standing + self.before_seated > self.after_standing + self.after_seated

    @property
    def lower_conflict(self) -> bool:
        return (self.after_critical / max(1, self.after_standing)
                < self.before_critical / max(1, self.before_standing))


@dataclass(frozen=True)
class SpaceFactors:
    clearance: float = 1.0
    circulation: float = 1.0
    openness: float = 1.0
    quality: float = 0.0
    conflict: float = 0.0
    shoulder_loss: float = 0.0
    patches_lost: int = 0
    patches_before: int = 0
    architectural_patches: int = 0
    quality_changes: tuple[tuple[int, float, float], ...] = ()
    conflict_changes: tuple[tuple[int, float, float], ...] = ()
    use: float = 1.0
    use_standing: int = 0
    use_seated: int = 0
    use_critical: int = 0
    use_changes: tuple[UseChange, ...] = ()
    use_enabled: bool = False

    @property
    def total_factor(self) -> float:
        return self.factor * self.use

    @property
    def factor(self) -> float:
        return self.clearance * self.circulation * self.openness


@dataclass(frozen=True)
class SizeChoice:
    size: tuple[int, int]
    prior: float
    poses: int
    anchors: int
    maximum: float
    suitability: float
    expected: float
    probability: float


@dataclass(frozen=True)
class WeightedSite:
    site: Site
    architectural_factors: tuple[tuple[str, float], ...]
    influences: tuple[Influence, ...] = ()
    spatial_influences: tuple[SpatialInfluence, ...] = ()
    spatial_enabled: bool = False
    space: SpaceFactors | None = None

    @property
    def architectural_weight(self) -> float:
        return prod((factor for _, factor in self.architectural_factors), start=1.0)

    @property
    def coarse_weight(self) -> float:
        return self.architectural_weight * prod((influence.factor for influence in self.influences), start=1.0)

    @property
    def spatial_weight(self) -> float:
        return self.coarse_weight * prod((influence.multiplier for influence in self.spatial_influences), start=1.0)

    @property
    def weight(self) -> float:
        weight = self.spatial_weight if self.spatial_enabled else self.coarse_weight
        return weight * self.space.total_factor if self.space is not None else weight


@dataclass(frozen=True)
class SpatialMass:
    preferred_sites: int
    before: float | None
    after: float | None


@dataclass(frozen=True)
class SpatialOpportunity:
    target_kind: Kind
    prior_offered: int
    previously_placed: tuple[int, ...]
    offered_later: int
    possible_targets: tuple[int, ...]
    mass: SpatialMass
    selected_target: int | None
    selected_multiplier: float | None
    status: str


@dataclass(frozen=True)
class Decision:
    draw: Draw
    selected: WeightedSite | None
    alternative: WeightedSite | None
    candidate_count: int
    total_weight: float
    skip_reason: str | None = None
    opportunities: tuple[SpatialOpportunity, ...] = ()
    spatial_mass: SpatialMass | None = None
    resolved_offering: Offering | None = None
    size_choices: tuple[SizeChoice, ...] = ()

    @property
    def offering(self) -> Offering:
        return self.resolved_offering or self.draw.offering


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
class ConditionResult:
    condition: Condition
    layout: Layout
    seconds: float = field(compare=False)


@dataclass(frozen=True)
class MatchedComparison:
    results: tuple[ConditionResult, ...]  # In blind display order.

    @property
    def layouts(self) -> tuple[Layout, ...]:
        return tuple(result.layout for result in self.results)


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


def legal_sites(floor: ExperimentFloor, kind: Kind, placed: Sequence[Placement], *,
                rejected: dict[Position, Rejection] | None = None) -> tuple[Site, ...]:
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
            if rejected is not None:
                rejected.update((p, Rejection.UNREACHABLE_ROOM) for p in room.tiles)
            continue
        start = min(required)
        current, _ = _walk(start, free)
        if not required.issubset(current):
            if rejected is not None:
                rejected.update((p, Rejection.UNREACHABLE_ROOM) for p in room.tiles)
            continue
        candidates = room.tiles - occupied - floor.landings
        if rejected is not None:
            rejected.update((p, Rejection.OCCUPIED) for p in room.tiles & occupied)
            rejected.update((p, Rejection.LANDING) for p in room.tiles & floor.landings)
        if kind is Kind.CHAIR:
            sites.extend(Site(room_id, position, position) for position in sorted(candidates & current.keys()))
            if rejected is not None:
                rejected.update((p, Rejection.UNREACHABLE_SEAT) for p in candidates - current.keys())
            continue
        if rejected is not None:
            rejected.update((p, Rejection.PROTECTED) for p in candidates & protected)
            rejected.update((p, Rejection.WORKING_FACE) for p in candidates & (required - protected))
        wall_faces = _wall_faces(room) if kind in WALL_KINDS else None
        for position in sorted(candidates - protected - required):
            if wall_faces is not None:
                faces = wall_faces.get(position, set())
                if not faces and rejected is not None:
                    rejected[position] = Rejection.NEEDS_WALL
                    continue
            else:
                x, y = position
                faces = {(x + dx, y + dy) for _, dx, dy in SIDES}
            remaining = free - {position}
            if not faces.intersection(remaining):
                if rejected is not None:
                    rejected[position] = Rejection.NO_FREE_FACE
                continue
            reachable, _ = _walk(start, remaining)
            available = faces.intersection(reachable)
            if required.issubset(reachable) and available:
                sites.append(Site(room_id, position, min(available)))
            elif rejected is not None:
                rejected[position] = (Rejection.BLOCKS_ACCESS if not required.issubset(reachable)
                                      else Rejection.UNREACHABLE_FACE)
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


def interior_area(floor: ExperimentFloor) -> int:
    return sum(len(room.tiles) for room in floor.analysis.rooms.values())


def density_inventory(floor: ExperimentFloor, density: float) -> tuple[Kind, ...]:
    """Apportion the rounded target by the original inventory proportions."""
    if not isfinite(density) or not 0 <= density <= 1:
        raise ValueError("Density must be a finite fraction from 0 to 1.")
    target = round(interior_area(floor) * density)
    counts = Counter(INVENTORY)
    allocations = {kind: divmod(target * count, len(INVENTORY)) for kind, count in counts.items()}
    remainder = target - sum(count for count, _ in allocations.values())
    ranked = sorted(allocations, key=lambda kind: -allocations[kind][1])
    extra = set(ranked[:remainder])
    return tuple(kind for kind, (count, _) in allocations.items() for _ in range(count + (kind in extra)))


def prepare_density_draws(
    floor: ExperimentFloor, density: float, rng: Generator, *, reverse: bool = False, shuffled: bool = False,
) -> tuple[Draw, ...]:
    inventory = density_inventory(floor, density)
    offerings = tuple(Offering(index, kind) for index, kind in enumerate(inventory, 1))
    draws = tuple(Draw(offering, float(q)) for offering, q in zip(offerings, rng.random(len(offerings))))
    first: tuple[int, ...] = ()
    if not shuffled and Kind.RANGE in inventory and Kind.DESK in inventory:
        first = (inventory.index(Kind.RANGE), inventory.index(Kind.DESK))
    rest = [index for index in range(len(draws)) if index not in first]
    order = (*first, *(rest[int(index)] for index in rng.permutation(len(rest))))
    ordered = tuple(draws[index] for index in order)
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
    *, site_proximity: Callable[[FloorAnalysis, Site, Site], float] = proximity,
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
            exponent = site_proximity(analysis, site, item.site)
            if exponent > nearest_proximity:
                nearest, nearest_proximity = item, exponent
        if nearest is not None:
            influences.append(Influence(nearest, nearest_proximity, multiplier))
    return tuple(influences)


def _nearby_steps(start: Position, walkable: frozenset[Position], blocked: Position) -> dict[Position, int]:
    """Exact walking distances within the spatial rule's five-step radius."""
    if start not in walkable or start == blocked:
        return {}
    distances = {start: 0}
    pending = deque([start])
    while pending:
        x, y = point = pending.popleft()
        if distances[point] == 5:
            continue
        for _, dx, dy in SIDES:
            neighbor = x + dx, y + dy
            if neighbor != blocked and neighbor in walkable and neighbor not in distances:
                distances[neighbor] = distances[point] + 1
                pending.append(neighbor)
    return distances


def spatial_matches(
    kind: Kind, site: Site, placed: Sequence[Placement], walkable: frozenset[Position],
) -> tuple[SpatialInfluence, ...]:
    """The three experimental physical preferences, for this already-legal site."""
    matches = []
    if kind is Kind.CHAIR:
        x, y = site.position
        for item in placed:
            if item.offering.kind is Kind.DESK and site.position == item.site.working_face:
                matches.append(SpatialInfluence(item, 40.0, "seat at desk working face"))
            elif item.offering.kind is Kind.WORKTABLE and site.room_id == item.site.room_id:
                table_x, table_y = item.site.position
                if abs(table_x - x) + abs(table_y - y) == 1:
                    matches.append(SpatialInfluence(item, 12.0, "usable adjacent seat"))
    elif kind is Kind.WORKTABLE:
        ranges = [item for item in placed if item.offering.kind is Kind.RANGE]
        if ranges:
            distances = _nearby_steps(site.working_face, walkable, site.position)
            for item in ranges:
                steps = distances.get(item.site.working_face)
                if steps is not None:
                    matches.append(SpatialInfluence(item, 8.0 if steps <= 2 else 3.0,
                                                    f"{steps} walking steps between working faces"))
    return tuple(matches)


def strongest_spatial(matches: Sequence[SpatialInfluence]) -> tuple[SpatialInfluence, ...]:
    best: dict[Kind, SpatialInfluence] = {}
    for match in matches:
        kind = match.source.offering.kind
        if kind not in best or match.multiplier > best[kind].multiplier:
            best[kind] = match
    return tuple(best[kind] for kind in sorted(best))


def score_site(floor: ExperimentFloor, kind: Kind, site: Site, placed: Sequence[Placement],
               preferences: Mapping[Kind, Mapping[Kind, float]], matches: Sequence[SpatialInfluence],
               spatial: bool) -> WeightedSite:
    return WeightedSite(site, architectural_factors(floor, kind, site),
                        affinity_influences(floor.analysis, kind, site, placed, preferences),
                        strongest_spatial(matches), spatial)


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


def _record_spatial_opportunities(
    decision: Decision, candidates: Sequence[WeightedSite],
    matches: Sequence[tuple[SpatialInfluence, ...]], earlier: Sequence[Decision], draws: Sequence[Draw],
    targets_by_kind: Mapping[Kind, tuple[Kind, ...]] = SPATIAL_TARGETS,
    initial: Sequence[Placement] = (),
) -> Decision:
    """Measure mass under both weightings of precisely this draw's legal sites."""
    before = [candidate.coarse_weight * (candidate.space.total_factor if candidate.space else 1.0) for candidate in candidates]
    after = [candidate.spatial_weight * (candidate.space.total_factor if candidate.space else 1.0) for candidate in candidates]
    total_before, total_after = sum(before), sum(after)

    def mass(indices: Sequence[int]) -> SpatialMass:
        return SpatialMass(
            len(indices),
            sum(before[index] for index in indices) / total_before if total_before else None,
            sum(after[index] for index in indices) / total_after if total_after else None,
        )

    opportunities = []
    for target_kind in targets_by_kind.get(decision.draw.offering.kind, ()):
        prior = [item for item in earlier if item.draw.offering.kind is target_kind]
        initial_ids = tuple(item.offering.id for item in initial if item.offering.kind is target_kind)
        placed_ids = initial_ids + tuple(item.draw.offering.id for item in prior if item.selected is not None)
        later = sum(draw.offering.kind is target_kind for draw in draws) - len(prior) - (decision.draw.offering.kind is target_kind)
        possible: set[int] = set()
        preferred_indices = []
        for index, influences in enumerate(matches):
            targets = [item.source.offering.id for item in influences if item.source.offering.kind is target_kind]
            if targets:
                preferred_indices.append(index)
                possible.update(targets)
        selected = next((item for item in decision.selected.spatial_influences
                         if item.source.offering.kind is target_kind), None) if decision.selected else None
        if not placed_ids:
            status = "earlier target skipped" if prior else "target offered later" if later else "target absent"
        elif not preferred_indices:
            status = "no legal preferred site"
        else:
            status = "preferred selected" if selected else "preferred missed"
        opportunities.append(SpatialOpportunity(
            target_kind, len(prior) + len(initial_ids), placed_ids, later, tuple(sorted(possible)), mass(preferred_indices),
            selected.source.offering.id if selected else None, selected.multiplier if selected else None, status,
        ))
    union_indices = [index for index, influences in enumerate(matches) if influences]
    return replace(decision, opportunities=tuple(opportunities), spatial_mass=mass(union_indices))


def generate_layout(
    floor: ExperimentFloor, draws: Sequence[Draw], *,
    affinities: Mapping[Kind, Mapping[Kind, float]] | None = None,
    spatial: bool = False, inspect_spatial: bool = False,
    observer: Callable[[Decision, Sequence[WeightedSite], Mapping[Position, Rejection]], None] | None = None,
) -> Layout:
    """Place each offering once, with optional furniture affinities."""
    preferences = affinities if affinities is not None else {}
    for kind, neighbors in preferences.items():
        for neighbor, multiplier in neighbors.items():
            if not isfinite(multiplier) or multiplier <= 0:
                raise ValueError(f"Affinity {kind.value} to {neighbor.value} must be positive and finite.")
    placed: list[Placement] = []
    decisions: list[Decision] = []
    for draw in draws:
        kind = draw.offering.kind
        observe = (spatial or inspect_spatial) and kind in SPATIAL_TARGETS
        rejected: dict[Position, Rejection] | None = {} if observer is not None else None
        sites = legal_sites(floor, kind, placed, rejected=rejected)
        if not sites:
            if kind is Kind.CHAIR:
                reason = "No unoccupied reachable seat outside the landings."
            elif kind in WALL_KINDS:
                reason = "No free wall site with a reachable working face and protected circulation."
            else:
                reason = "No free site with a reachable working face and protected circulation."
            decision = Decision(draw, None, None, 0, 0.0, reason)
            if observe:
                decision = _record_spatial_opportunities(decision, (), (), decisions, draws)
            if observer is not None:
                observer(decision, (), rejected or {})
            decisions.append(decision)
            continue
        walkable = floor.walkable
        if observe:
            walkable = walkable - {item.site.position for item in placed if item.offering.kind is not Kind.CHAIR}
        all_matches = [spatial_matches(kind, site, placed, walkable) if observe else () for site in sites]
        candidates = [
            score_site(floor, kind, site, placed, preferences, matches, spatial)
            for site, matches in zip(sites, all_matches)
        ]
        decision = _select(candidates, draw)
        if observe:
            decision = _record_spatial_opportunities(decision, candidates, all_matches, decisions, draws)
        if observer is not None:
            observer(decision, candidates, rejected or {})
        decisions.append(decision)
        assert decision.selected is not None
        placed.append(Placement(draw.offering, decision.selected.site))
    return Layout(tuple(placed), tuple(decisions))


def compare_layouts(
    floor: ExperimentFloor, rng: Generator, *, reverse: bool = False,
    affinities: Mapping[Kind, Mapping[Kind, float]] = AFFINITIES,
) -> Comparison:
    """Use identical inputs and neutralize only the directed multipliers for the control."""
    pair = compare_conditions(floor, rng, reverse=reverse, affinities=affinities)
    by_condition = {result.condition: result.layout for result in pair.results}
    return Comparison(by_condition[Condition.ARCHITECTURE], by_condition[Condition.AFFINITY],
                      pair.results[0].condition is Condition.AFFINITY)


def compare_conditions(
    floor: ExperimentFloor, rng: Generator, *, conditions: Sequence[Condition] = DEFAULT_CONDITIONS,
    reverse: bool = False, affinities: Mapping[Kind, Mapping[Kind, float]] = AFFINITIES,
    density: float | None = None, shuffled: bool = False,
) -> MatchedComparison:
    """Share the offered sequence and quantiles, then independently place each condition."""
    ordered = tuple(condition for condition in Condition if condition in conditions)
    if len(ordered) not in (2, 3) or len(conditions) != len(ordered):
        raise ValueError("Choose two or three distinct comparison conditions.")
    if density is None:
        if shuffled:
            raise ValueError("Fully shuffled offering order is available for density inventories.")
        draws = prepare_draws(rng, reverse=reverse)
    else:
        draws = prepare_density_draws(floor, density, rng, reverse=reverse, shuffled=shuffled)
    display_order: tuple[int, ...]
    if len(ordered) == 2:
        # Preserve the original A/B reveal order and RNG draw.
        display_order = (1, 0) if bool(rng.integers(2)) else (0, 1)
    else:
        display_order = tuple(int(index) for index in rng.permutation(len(ordered)))
    neutral = {kind: {other: 1.0 for other in preferences} for kind, preferences in affinities.items()}
    results = []
    for condition in ordered:
        start = perf_counter()
        layout = generate_layout(floor, draws, affinities=neutral if condition is Condition.ARCHITECTURE else affinities,
                                 spatial=condition is Condition.SPATIAL,
                                 inspect_spatial=Condition.SPATIAL in ordered)
        results.append(ConditionResult(condition, layout, perf_counter() - start))
    return MatchedComparison(tuple(results[index] for index in display_order))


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
