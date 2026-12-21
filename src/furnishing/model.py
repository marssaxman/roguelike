"""Physical furnishing records and measured architectural constraints."""

from collections import deque
from dataclasses import dataclass
from enum import Enum, IntEnum
from functools import cached_property
from math import pow, prod

from floor_analysis import FloorAnalysis, RoomAnalysis, SIDES
from maze.basemap import Position


class Kind(str, Enum):
    RANGE = "range"
    WORKTABLE = "worktable"
    CUPBOARD = "cupboard"
    BOOKCASE = "bookcase"
    DESK = "desk"
    CHAIR = "chair"
    BED = "bed"
    BEDSIDE_STAND = "bedside stand"
    BATHTUB = "bathtub"
    WASHSTAND = "washstand"
    SETTEE = "settee"
    ARMCHAIR = "armchair"
    CHEST = "chest"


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
    BLOCKS_CIRCULATION = 14
    INVALID_CIRCULATION_PREFIX = 15
    NO_ASSEMBLY_SEAT = 16
    ISOLATES_FLOOR = 17


WALL_KINDS = frozenset((Kind.RANGE, Kind.CUPBOARD, Kind.BOOKCASE, Kind.WASHSTAND))


@dataclass(frozen=True)
class Offering:
    id: int
    kind: Kind


@dataclass(frozen=True)
class Site:
    room_id: int
    position: Position
    working_face: Position  # For a passable chair, this is the seat itself.

    # These caches belong to an immutable site, not to the room or candidate
    # history. RectSite supplies its own multi-tile occupied/interaction sets.
    @cached_property
    def occupied(self) -> frozenset[Position]:
        return frozenset((self.position,))

    @cached_property
    def interactions(self) -> frozenset[Position]:
        return frozenset((self.working_face,))

    @cached_property
    def perimeter(self) -> frozenset[Position]:
        return frozenset((x+dx,y+dy) for x,y in self.occupied for _,dx,dy in SIDES) - self.occupied

    @cached_property
    def interaction_slots(self) -> tuple[tuple[Position,Position], ...]:
        return tuple((p,(dx,dy)) for p in sorted(self.interactions) for _,dx,dy in SIDES
                     if (p[0]-dx,p[1]-dy) in self.occupied)

    @cached_property
    def clearance_slots(self) -> tuple[tuple[Position,Position], ...]:
        return tuple((p,(p[0]+dx,p[1]+dy)) for p,(dx,dy) in self.interaction_slots)


@dataclass(frozen=True)
class Placement:
    offering: Offering
    site: Site


@dataclass(frozen=True)
class FurnishingFloor:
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
class SpaceFactors:
    clearance: float = 1.0
    circulation: float = 1.0
    quality: float = 0.0
    conflict: float = 0.0
    shoulder_loss: float = 0.0
    quality_changes: tuple[tuple[int, float, float], ...] = ()
    conflict_changes: tuple[tuple[int, float, float], ...] = ()

    @property
    def total_factor(self) -> float:
        return self.clearance * self.circulation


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
    space: SpaceFactors | None = None

    @property
    def architectural_weight(self) -> float:
        return prod((factor for _, factor in self.architectural_factors), start=1.0)

    @property
    def coarse_weight(self) -> float:
        return self.architectural_weight * prod((influence.factor for influence in self.influences), start=1.0)

    @cached_property
    def spatial_weight(self) -> float:
        return self.coarse_weight * prod((influence.multiplier for influence in self.spatial_influences), start=1.0)

    @property
    def weight(self) -> float:
        weight = self.spatial_weight
        return weight * self.space.total_factor if self.space is not None else weight


@dataclass(frozen=True)
class Decision:
    draw: Draw
    selected: WeightedSite | None
    alternative: WeightedSite | None
    candidate_count: int
    total_weight: float
    skip_reason: str | None = None
    resolved_offering: Offering | None = None
    size_choices: tuple[SizeChoice, ...] = ()

    @property
    def offering(self) -> Offering:
        return self.resolved_offering or self.draw.offering


@dataclass(frozen=True)
class Layout:
    placements: tuple[Placement, ...]
    decisions: tuple[Decision, ...]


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


def prepare_floor(analysis: FloorAnalysis) -> FurnishingFloor:
    """Reserve one tile-wide approach between landings on the measured room route."""
    landings = (frozenset((analysis.arrival, analysis.destination)) if analysis.destination is not None
                else frozenset((analysis.arrival,)))
    approaches = frozenset(edge.approach for room in analysis.rooms.values() for edge in room.openings)
    walkable = frozenset(tile for room in analysis.rooms.values() for tile in room.tiles) | frozenset(
        edge.position for room in analysis.rooms.values() for edge in room.openings if edge.neighbor is not None
    )
    route = analysis.shortest_route
    route_tiles = set(tile for room_id in route for tile in analysis.rooms[room_id].tiles)
    for first, second in zip(route, route[1:]):
        route_tiles.update(edge.position for edge in analysis.rooms[first].openings if edge.neighbor == second)
    distances, previous = _walk(analysis.arrival, frozenset(route_tiles))
    target = analysis.destination
    if target is None:
        # The summit has no upward landing. Use the measured farthest room
        # for exposure and a soft route to its nearest reachable interior tile.
        target = min(analysis.rooms[analysis.destination_room].tiles & distances.keys(),
                     key=lambda point:(distances[point],point))
    lane = [target]
    while lane[-1] != analysis.arrival:
        if lane[-1] not in previous:
            raise ValueError("The measured stair route has no cardinal tile path.")
        lane.append(previous[lane[-1]])

    reachable, _ = _walk(analysis.arrival, walkable)
    if not (approaches | landings).issubset(reachable):
        raise ValueError("The measured floor has unreachable landings or opening approaches.")
    return FurnishingFloor(analysis, tuple(reversed(lane)), approaches, landings, walkable)


def _wall_faces(room: RoomAnalysis) -> dict[Position, set[Position]]:
    directions = {side: (dx, dy) for side, dx, dy in SIDES}
    faces: dict[Position, set[Position]] = {}
    for run in room.wall_runs:
        dx, dy = directions[run.side]
        for x, y in run.tiles:
            faces.setdefault((x, y), set()).add((x - dx, y - dy))
    return faces
