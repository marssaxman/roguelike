"""Placement preferences shared by acquisition and room rearrangement."""
from dataclasses import dataclass, replace

from furnishing.model import Kind


@dataclass(frozen=True, slots=True)
class Spatial:
    # Without a back, clearance is averaged over all four edges. With a
    # back, the weights apply to the front and to each lateral edge.
    strength: float = .55
    front: float = 1.
    side: float = 0.
    balance: bool = True
    support: float = 0.
    requires_wall: bool = False
    large: bool = False
    shelving: bool = False
    surface: bool = False
    seat: bool = False
    movable: bool = True
    diagnose: bool = True
    quiet: bool = False
    avoid_landings: bool = False
    ordinary_face: bool = False

    @property
    def sensitive(self) -> bool:
        return self.large or self.surface


_wall = Spatial(requires_wall=True, balance=False, diagnose=False)
_storage = Spatial(strength=.22, shelving=True, avoid_landings=True)
SPATIAL = {
    Kind.RANGE: _wall,
    Kind.WORKTABLE: Spatial(strength=1., large=True, surface=True, avoid_landings=True),
    Kind.CUPBOARD: replace(_wall, shelving=True),
    Kind.BOOKCASE: replace(_wall, shelving=True, quiet=True),
    Kind.DESK: Spatial(surface=True, quiet=True),
    Kind.CHAIR: Spatial(strength=0., seat=True, movable=False),
    Kind.BED: Spatial(strength=1., front=.4, side=.3, support=.8, large=True, avoid_landings=True),
    Kind.CABINET: replace(_storage, ordinary_face=True),
    Kind.BATHTUB: Spatial(large=True, avoid_landings=True),
    Kind.WASHSTAND: _wall,
    Kind.SETTEE: replace(_wall, large=True),
    Kind.ARMCHAIR: Spatial(),
    Kind.CHEST: _storage,
    Kind.GUARD_STATION: Spatial(),
}

# Directed attraction in log-weight space. Either direction excuses contact.
AFFINITY = {
    (Kind.RANGE, Kind.WORKTABLE): .9, (Kind.WORKTABLE, Kind.RANGE): 1.1,
    (Kind.CUPBOARD, Kind.RANGE): .6, (Kind.CUPBOARD, Kind.WORKTABLE): .7,
    (Kind.BOOKCASE, Kind.BOOKCASE): .8, (Kind.BOOKCASE, Kind.DESK): .8,
    (Kind.DESK, Kind.BOOKCASE): .8, (Kind.ARMCHAIR, Kind.SETTEE): .6,
    (Kind.SETTEE, Kind.ARMCHAIR): .6, (Kind.ARMCHAIR, Kind.BOOKCASE): .4,
}


def unrelated(a: Kind, b: Kind) -> bool:
    first, second = SPATIAL[a], SPATIAL[b]
    return (not first.seat and not second.seat and not (first.shelving and second.shelving)
            and (a, b) not in AFFINITY and (b, a) not in AFFINITY)
