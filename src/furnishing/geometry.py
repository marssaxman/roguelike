"""Furniture dimensions, poses and mechanical and ordinary placement legality."""

from collections import deque
from collections.abc import Sequence, Set
from dataclasses import dataclass
from functools import cached_property
from itertools import product

from furnishing.circulation import endpoints
from furnishing.connectivity import RoomBits
from floor_analysis import RoomAnalysis, SIDES
from furnishing.model import FurnishingFloor, Kind, Offering, Placement, Rejection, Site, WALL_KINDS, _wall_faces
from maze.basemap import Position

TABLE_SIZES = ((1, 1), (1, 2), (1, 3), (1, 4), (1, 6), (1, 8), (2, 3), (2, 4), (2, 6), (2, 8))
SHELF_SIZES = tuple((1, length) for length in (1, 2, 3, 4, 6, 8))
RECTANGULAR_SIZES = {
    Kind.WORKTABLE: TABLE_SIZES, Kind.BOOKCASE: SHELF_SIZES,
    Kind.BED: ((1, 2), (2, 3)), Kind.BATHTUB: ((1, 2), (1, 3)),
    Kind.SETTEE: ((1, 2), (1, 3)), Kind.CHEST: ((1, 1), (1, 2)),
}
DIRECTIONS = {side: (dx, dy) for side, dx, dy in SIDES}


@dataclass(frozen=True)
class SizedOffering(Offering):
    size: tuple[int, int] = (1, 1)

    def __post_init__(self) -> None:
        if self.size not in sizes_for(self.kind):
            raise ValueError(f"Unsupported {self.kind.value} size {self.size}")


def sizes_for(kind: Kind) -> tuple[tuple[int, int], ...]:
    return RECTANGULAR_SIZES.get(kind, ((1, 1),))


def size_of(offering: Offering) -> tuple[int, int]:
    return offering.size if isinstance(offering, SizedOffering) else (1, 1)


def area_of(offering: Offering) -> int:
    w, h = size_of(offering)
    return w * h


@dataclass(frozen=True, order=True)
class Pose:
    width: int = 1
    height: int = 1
    back: str = ""

    @property
    def label(self) -> str:
        return f"{self.width}×{self.height}" + (f" back {self.back}" if self.back else "")

    @cached_property
    def offsets(self) -> frozenset[Position]:
        return frozenset(product(range(self.width), range(self.height)))

    @cached_property
    def perimeter_offsets(self) -> frozenset[Position]:
        return frozenset((x+dx, y+dy) for x,y in self.offsets for _,dx,dy in SIDES) - self.offsets

    @cached_property
    def front_offsets(self) -> frozenset[Position]:
        if not self.back:
            return self.perimeter_offsets
        dx, dy = DIRECTIONS[self.back]
        return frozenset((x-dx,y-dy) for x,y in self.offsets if (x-dx,y-dy) not in self.offsets)

    def footprint(self, anchor: Position) -> frozenset[Position]:
        x,y = anchor
        return frozenset((x+dx,y+dy) for dx,dy in self.offsets)

    def interactions(self, anchor: Position) -> frozenset[Position]:
        x,y = anchor
        return frozenset((x+dx,y+dy) for dx,dy in self.front_offsets)


@dataclass(frozen=True, order=True)
class BedPose(Pose):
    """The back denotes the head of a bed, with access at either side or foot."""

    def head_neighbors(self, anchor: Position) -> tuple[Position, Position]:
        """The two lateral head positions in a consistent rotating order."""
        x, y = anchor
        right, bottom = x + self.width - 1, y + self.height - 1
        if self.back == "north":
            return (x-1, y), (right+1, y)
        if self.back == "east":
            return (right, y-1), (right, bottom+1)
        if self.back == "south":
            return (right+1, bottom), (x-1, bottom)
        return (x, bottom+1), (x, y-1)

    @cached_property
    def front_offsets(self) -> frozenset[Position]:
        dx, dy = DIRECTIONS[self.back]
        head = frozenset((x+dx, y+dy) for x,y in self.offsets) - self.offsets
        return self.perimeter_offsets - head


def wall_backed(pose: Pose) -> bool:
    return bool(pose.back) and not isinstance(pose, BedPose)


def poses_for(offering: Offering) -> tuple[Pose, ...]:
    w,h = size_of(offering)
    if offering.kind is Kind.BED:
        return tuple(BedPose(w,h,side) if dy else BedPose(h,w,side) for side,_,dy in SIDES)
    if offering.kind in (Kind.BOOKCASE, Kind.SETTEE):
        return tuple(Pose(h,w,side) if dy else Pose(w,h,side) for side,_,dy in SIDES)
    if offering.kind in (Kind.WORKTABLE, Kind.BATHTUB, Kind.CHEST):
        return tuple(Pose(x,y) for x,y in sorted({(w,h),(h,w)}))
    return (Pose(),)


@dataclass(frozen=True)
class RectSite(Site):
    pose: Pose

    @cached_property
    def occupied(self) -> frozenset[Position]:
        return self.pose.footprint(self.position)

    @cached_property
    def interactions(self) -> frozenset[Position]:
        return self.pose.interactions(self.position)

    @cached_property
    def perimeter(self) -> frozenset[Position]:
        x,y = self.position
        return frozenset((x+dx,y+dy) for dx,dy in self.pose.perimeter_offsets)

    @classmethod
    def inspected(cls, room_id: int, anchor: Position, working_face: Position, pose: Pose,
                  footprint: frozenset[Position],
                  interactions: frozenset[Position]) -> "RectSite":
        # Inspection already computed these immutable geometric values.
        # Populate the cached properties without adding serialized fields.
        site = cls(room_id,anchor,working_face,pose)
        site.__dict__["occupied"] = footprint
        site.__dict__["interactions"] = interactions
        return site


def occupied_tiles(site: Site) -> frozenset[Position]:
    return site.occupied


def interaction_tiles(site: Site) -> frozenset[Position]:
    return site.interactions


def required_tiles(site: Site) -> frozenset[Position]:
    if isinstance(site, RectSite):
        return site.interactions if wall_backed(site.pose) else frozenset()
    return frozenset((site.working_face,))


def is_flexible_table(site: Site) -> bool:
    return isinstance(site, RectSite) and not wall_backed(site.pose)


def usable_interactions(floor: FurnishingFloor, site: Site, reachable: set[Position] | frozenset[Position]) -> frozenset[Position]:
    cells = interaction_tiles(site) & reachable & floor.analysis.rooms[site.room_id].tiles
    return cells - floor.landings if is_flexible_table(site) else cells


@dataclass(frozen=True)
class RejectedPose:
    reason: Rejection
    point: Position | None = None
    furnishing: int | None = None


class RoomAccess:
    """Fixed requirements and flexible table capabilities for one draw in a room."""

    def __init__(self, floor: FurnishingFloor, room: RoomAnalysis, placed: Sequence[Placement]) -> None:
        self.floor = floor
        self.room = room
        local = [item for item in placed if item.site.room_id == room.id]
        self.occupied = {point: item.offering.id for item in local for point in occupied_tiles(item.site)}
        blockers = {point for item in local if item.offering.kind is not Kind.CHAIR
                    for point in occupied_tiles(item.site)}
        self.free = room.tiles - blockers
        self.endpoints = endpoints(floor, room)
        self.required = self.endpoints
        self.faces = {point: item.offering.id for item in local for point in required_tiles(item.site)}
        self.cabinet_faces = {item.site.working_face for item in local if item.offering.kind is Kind.CABINET}
        self.required |= self.faces.keys()
        self.tables = tuple((item.offering.id, interaction_tiles(item.site) - floor.landings)
                            for item in local if is_flexible_table(item.site))
        self.root = min(self.required) if self.required else None
        self.bits = RoomBits(room.tiles)
        self.free_mask = self.bits.encode(self.free)
        self.root_bit = self.bits.bits.get(self.root,0) if self.root is not None else 0
        reached_mask = self.bits.component(self.free_mask,self.root_bit)
        self.reached = self.free if reached_mask == self.free_mask else self.bits.decode(reached_mask)
        self.valid_mechanical = (self.root is not None and self.required.issubset(self.reached)
                                 and len(self.reached) == len(self.free))
        self.ordinary_clear = room.tiles - self.occupied.keys()
        self.ordinary_mask = self.bits.encode(self.ordinary_clear)
        self.ordinary_root = self.bits.bits[min(self.endpoints)] if self.endpoints else 0
        ordinary_component = self.bits.component(self.ordinary_mask, self.ordinary_root)
        self.ordinary_reached = (self.ordinary_clear if ordinary_component == self.ordinary_mask
                                 else self.bits.decode(ordinary_component))
        self.invalid_ordinary = (self.endpoints | self.ordinary_clear) - self.ordinary_reached
        self.wall_faces = _wall_faces(room)
        self.support: dict[Pose, frozenset[Position]] = {}

    def supported_anchors(self, pose: Pose) -> frozenset[Position]:
        if pose not in self.support:
            length = max(pose.width, pose.height)
            self.support[pose] = frozenset(min(run.tiles[i:i+length])
                for run in self.room.wall_runs if run.side == pose.back
                for i in range(len(run.tiles)-length+1))
        return self.support[pose]

    def _ordinary_failure(self, footprint: frozenset[Position],
                          mechanical: Set[Position] | None = None) -> RejectedPose | None:
        """All bare floor must stay connected even when chairs block travel."""
        if mechanical is None:
            mask = self.ordinary_mask & ~self.bits.encode(footprint)
            component = self.bits.component(mask, self.ordinary_root)
            if component == mask:
                return None
            lost = self.bits.decode(mask & ~component)
        else:
            # With no existing chairs, the mechanical flood used the same graph.
            lost = self.ordinary_clear - footprint - mechanical
        missing = self.endpoints & lost
        if missing:
            return RejectedPose(Rejection.BLOCKS_CIRCULATION, min(missing))
        if lost:
            return RejectedPose(Rejection.ISOLATES_FLOOR, min(lost))
        return None

    def inspect(self, kind: Kind, anchor: Position, pose: Pose) -> Site | RejectedPose:
        footprint = pose.footprint(anchor)
        outside = footprint - self.room.tiles
        if outside:
            return RejectedPose(Rejection.OUTSIDE_ROOM, min(outside))
        collision = footprint.intersection(self.occupied)
        if collision:
            point = min(collision)
            return RejectedPose(Rejection.OCCUPIED, point, self.occupied[point])
        landing = footprint & self.floor.landings
        if landing:
            return RejectedPose(Rejection.LANDING, min(landing))
        if not self.valid_mechanical:
            return RejectedPose(Rejection.UNREACHABLE_ROOM)
        if self.invalid_ordinary:
            return RejectedPose(Rejection.INVALID_CIRCULATION_PREFIX, min(self.invalid_ordinary))
        if footprint & self.endpoints:
            return RejectedPose(Rejection.CIRCULATION_ENDPOINT, min(footprint & self.endpoints))
        if kind is Kind.CHAIR:
            if anchor in self.cabinet_faces:
                return RejectedPose(Rejection.WORKING_FACE, anchor)
            if anchor not in self.reached:
                return RejectedPose(Rejection.UNREACHABLE_SEAT, anchor)
            failure = self._ordinary_failure(footprint)
            if failure:
                return failure
            return Site(self.room.id, anchor, anchor)
        faces = footprint.intersection(self.faces)
        if faces:
            point = min(faces)
            return RejectedPose(Rejection.WORKING_FACE, point, self.faces[point])
        if wall_backed(pose):
            if anchor not in self.supported_anchors(pose):
                dx,dy = DIRECTIONS[pose.back]
                unsupported = [p for p in footprint if (p[0]-dx,p[1]-dy) not in self.wall_faces.get(p,set())]
                return RejectedPose(Rejection.NEEDS_WALL, min(unsupported, default=anchor))
            interactions = pose.interactions(anchor)
            possible = interactions
        elif kind is Kind.CABINET:
            interactions = pose.interactions(anchor)
            possible = interactions - self.floor.landings - self.occupied.keys()
        elif kind in (Kind.WORKTABLE, Kind.BED, Kind.BATHTUB, Kind.CHEST):
            interactions = pose.interactions(anchor)
            possible = interactions - self.floor.landings
        elif kind in WALL_KINDS:
            interactions = pose.interactions(anchor)
            possible = frozenset(self.wall_faces.get(anchor, ()))
            if not possible:
                return RejectedPose(Rejection.NEEDS_WALL, anchor)
        else:
            interactions = pose.interactions(anchor)
            possible = interactions
        remaining = self.free - footprint
        if wall_backed(pose) and not possible.issubset(remaining):
            return RejectedPose(Rejection.NO_FREE_FACE, min(possible-remaining))
        if not possible & remaining:
            return RejectedPose(Rejection.NO_FREE_FACE, min(possible, default=anchor))
        remaining_mask = self.free_mask & ~self.bits.encode(footprint)
        reached_mask = self.bits.component(remaining_mask,self.root_bit)
        # Complete connectivity means the existing remaining set is already
        # the exact component. Decode only on a disconnected candidate, so
        # the original, ordered rejection checks still identify its witness.
        reached = remaining if reached_mask == remaining_mask else self.bits.decode(reached_mask)
        missing = self.required - reached
        if missing:
            point = min(missing)
            return RejectedPose(Rejection.BLOCKS_ACCESS, point, self.faces.get(point))
        for identity, positions in self.tables:
            if not positions & reached:
                return RejectedPose(Rejection.BLOCKS_ACCESS, furnishing=identity)
        available = possible & reached
        if wall_backed(pose) and available != possible:
            return RejectedPose(Rejection.UNREACHABLE_FACE, min(possible-available))
        if not available:
            return RejectedPose(Rejection.UNREACHABLE_FACE, min(possible, default=anchor))
        # With no prior chairs, the mechanical flood already used the all-clear graph.
        mechanical = reached if self.free == self.ordinary_clear else None
        failure = self._ordinary_failure(footprint, mechanical)
        if failure:
            return failure
        if len(reached) != len(remaining):
            return RejectedPose(Rejection.ISOLATES_FLOOR, min(remaining - reached))
        if kind in (Kind.WORKTABLE, Kind.BOOKCASE, Kind.BED, Kind.BATHTUB, Kind.SETTEE, Kind.CHEST):
            return RectSite.inspected(self.room.id, anchor, min(available), pose,
                                      footprint, interactions)
        return Site(self.room.id, anchor, min(available))


def nearby_steps(starts: Sequence[Position], walkable: frozenset[Position],
                 radius: int = 5) -> dict[Position, int]:
    distances = {point: 0 for point in starts if point in walkable}
    queue = deque(distances)
    while queue:
        x,y = point = queue.popleft()
        if distances[point] >= radius:
            continue
        for _,dx,dy in SIDES:
            neighbor = x+dx,y+dy
            if neighbor in walkable and neighbor not in distances:
                distances[neighbor] = distances[point]+1
                queue.append(neighbor)
    return distances
