"""Transactional dining, writing and sleeping groups."""
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from math import ceil
from random import Random

from furnishing.model import FurnishingFloor, Kind, Offering, Placement, Site
from furnishing.geometry import BedPose, Pose, RectSite, RoomAccess, SizedOffering, interaction_tiles
from furnishing.catalogue import Candidate, RoomCatalogue
from furnishing.pressure import shifted
from furnishing.spatial import SPATIAL
from maze.basemap import Position
from furnishing.use import has_approach
from floor_analysis import RoomAnalysis

class AssemblyKind(str, Enum):
    DINING_SET = "dining set"
    WRITING_STATION = "writing station"
    SLEEPING = "sleeping"


OfferingKind = Kind | AssemblyKind
ASSEMBLY_PRIMARY = {AssemblyKind.DINING_SET: Kind.WORKTABLE, AssemblyKind.WRITING_STATION: Kind.DESK,
                    AssemblyKind.SLEEPING: Kind.BED}


@dataclass(frozen=True)
class FurnitureAssembly:
    kind: AssemblyKind
    members: tuple[int, ...]


Group = tuple[Placement, ...]


def groups_for(items: Sequence[Placement], assemblies: Sequence[FurnitureAssembly]) -> list[Group]:
    """Keep acquisition order, with the primary first in each group."""
    by_id = {p.offering.id: p for p in items}
    groups = {a.members[0]: tuple(by_id[i] for i in a.members) for a in assemblies}
    attached = {i for a in assemblies for i in a.members[1:]}
    return [groups.get(i, (p,)) for i, p in by_id.items() if i not in attached]


def member_positions(group: Group, candidate: Candidate) -> tuple[Position, ...]:
    primary = group[0].site
    if len(group) == 1:
        return ()
    if isinstance(primary, RectSite) and isinstance(primary.pose, BedPose):
        assert isinstance(candidate.pose, BedPose)
        old = primary.pose.head_neighbors(primary.position)
        new = candidate.pose.head_neighbors(candidate.anchor)
        return tuple(new[old.index(member.site.position)] for member in group[1:])
    x, y = primary.position
    a, b = candidate.anchor
    positions = []
    for member in group[1:]:
        dx, dy = member.site.position[0] - x, member.site.position[1] - y
        if isinstance(primary, RectSite) and primary.pose.width != candidate.pose.width:
            dx, dy = primary.pose.height - 1 - dy, dx
        positions.append((a + dx, b + dy))
    return tuple(positions)


def member_anchors(cat: RoomCatalogue, state: RoomAccess, group: Group, candidate: Candidate) -> int:
    """Intersect the free anchors for each translated member of this pose."""
    free = state.ordinary_mask & cat.unprotected_mask
    anchors = free
    for member, (x, y) in zip(group[1:], member_positions(group, candidate)):
        allowed = free if SPATIAL[member.offering.kind].seat else free & ~cat.bits.encode(state.faces)
        offset = x - candidate.anchor[0] + (y - candidate.anchor[1]) * cat.bits.stride
        anchors &= shifted(allowed, offset)
    return anchors


def members_approachable(state: RoomAccess, candidate: Candidate, positions: tuple[Position, ...]) -> bool:
    """Screen member access before ranking. The transaction verifies the exact faces."""
    clear = state.ordinary_clear - candidate.footprint - set(positions)
    return all(has_approach(point, clear) for point in positions)


def associated_seats(groups: Sequence[Group]) -> set[int]:
    return {p.offering.id for group in groups for p in group[1:] if SPATIAL[p.offering.kind].seat}


def relocate(state: RoomAccess, others: Sequence[Placement], group: Group, candidate: Candidate,
             positions: tuple[Position, ...]) -> Group | None:
    """Check the whole proposal against a prefix that excludes the moving group."""
    primary = group[0]
    site = state.inspect(primary.offering.kind, candidate.anchor, candidate.pose)
    if not isinstance(site, Site):
        return None
    moved = [Placement(primary.offering, site)]
    if isinstance(site, RectSite) and isinstance(site.pose, BedPose):
        for member, point in zip(group[1:], positions):
            prefix = RoomAccess(state.floor, state.room, [*others, *moved])
            cabinet = _cabinet(prefix, moved[0], member.offering, point)
            if cabinet is None:
                return None
            moved.append(cabinet)
        return tuple(moved)
    clear = state.ordinary_clear - candidate.footprint
    for member, point in zip(group[1:], positions):
        # The fast path bypasses inspect(), but must protect the same ordinary faces.
        if (point not in interaction_tiles(site) or point not in clear
                or point in state.endpoints or point in state.ordinary_faces):
            return None
        # Chairs only remove ordinary floor. Mechanical access is unchanged.
        clear -= {point}
        mask = state.bits.encode(clear)
        if state.bits.component(mask, state.ordinary_root) != mask:
            return None
        moved.append(Placement(member.offering, Site(site.room_id, point, point)))
        if not all(has_approach(p.site.position, clear) for p in moved[1:]):
            return None
    return tuple(moved)


def _cabinet(state: RoomAccess, bed: Placement, offering: Offering, point: Position) -> Placement | None:
    """Spend a head-side tile only if the bed keeps its usable sleeping places."""
    assert isinstance(bed.site, RectSite) and isinstance(bed.site.pose, BedPose)
    if point not in bed.site.pose.head_neighbors(bed.site.position):
        return None
    approaches = (bed.site.interactions & state.ordinary_clear) - state.floor.landings
    width = min(bed.site.pose.width, bed.site.pose.height)
    if not approaches or min(width, len(approaches - {point})) < min(width, len(approaches)):
        return None
    site = state.inspect(Kind.CABINET, point, Pose())
    return Placement(offering, site) if isinstance(site, Site) else None


def requested_cabinets(prestige: float, draw: float) -> int:
    # Interpolate the cumulative probabilities for zero and at most one cabinet.
    t = abs(2 * prestige - 1)
    zero, at_most_one = (.75, .95) if prestige < .5 else (.05, .25)
    if draw < (1-t) * .30 + t * zero:
        return 0
    return 1 if draw < (1-t) * .70 + t * at_most_one else 2


def grow_sleeping(floor: FurnishingFloor, room: RoomAnalysis, placed: Sequence[Placement],
                  bed: Placement, rng: Random, prestige: float = .5) -> list[Placement]:
    """A bed always succeeds. Each optional cabinet must also work independently."""
    assert isinstance(bed.site, RectSite) and isinstance(bed.site.pose, BedPose)
    count = requested_cabinets(prestige, rng.random())
    members = [bed]
    if count:
        options = list(bed.site.pose.head_neighbors(bed.site.position))
        rng.shuffle(options)
        for point in options:
            state = RoomAccess(floor, room, [*placed, *members])
            offering = SizedOffering(bed.offering.id + len(members), Kind.CABINET)
            cabinet = _cabinet(state, bed, offering, point)
            if cabinet is not None:
                members.append(cabinet)
                if len(members) == count + 1:
                    break
    return members


def requested_seats(site: Site, eating: float, quantile: float) -> int:
    if not isinstance(site, RectSite):
        return 1
    perimeter = len(site.interactions)
    return min(10, max(1, ceil(perimeter*(.35+.2*eating/(.5+eating)+.2*quantile))))


def grow_assembly(floor: FurnishingFloor, room: RoomAnalysis, placed: Sequence[Placement],
                  surface: Placement, eating: float, rng: Random) -> list[Placement]:
    """Grow a provisional unit, publishing nothing if its first seat fails."""
    members = [surface]
    requested = requested_seats(surface.site, eating, rng.random())
    for _ in range(requested):
        state = RoomAccess(floor, room, [*placed, *members])
        options = sorted(interaction_tiles(surface.site) & state.ordinary_reached - state.endpoints)
        rng.shuffle(options)
        for point in options:
            site = state.inspect(Kind.CHAIR, point, Pose())
            if not isinstance(site, Site):
                continue
            # Accepted chairs preserve connectivity of the entire remaining
            # ordinary clear set. No second flood is needed for seat approaches.
            reached = state.ordinary_clear - {point}
            if not all(has_approach(p, reached) for p in [*(m.site.position for m in members[1:]), point]):
                continue
            members.append(Placement(SizedOffering(surface.offering.id + len(members), Kind.CHAIR), site))
            break
        else:
            break
    return members if len(members) > 1 else []
