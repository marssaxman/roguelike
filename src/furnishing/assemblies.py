"""Transactional dining and writing acquisitions."""
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from math import ceil
from random import Random

from furnishing.model import FurnishingFloor, Kind, Placement, Site
from furnishing.geometry import Pose, RectSite, RoomAccess, SizedOffering, interaction_tiles
from furnishing.use import chair_approachable
from floor_analysis import RoomAnalysis

class AssemblyKind(str, Enum):
    DINING_SET = "dining set"
    WRITING_STATION = "writing station"


OfferingKind = Kind | AssemblyKind
ASSEMBLY_PRIMARY = {AssemblyKind.DINING_SET: Kind.WORKTABLE, AssemblyKind.WRITING_STATION: Kind.DESK}


@dataclass(frozen=True)
class FurnitureAssembly:
    kind: AssemblyKind
    members: tuple[int, ...]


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
            if not all(chair_approachable(p, reached) for p in [*(m.site.position for m in members[1:]), point]):
                continue
            members.append(Placement(SizedOffering(surface.offering.id + len(members), Kind.CHAIR), site))
            break
        else:
            break
    return members if len(members) > 1 else []
