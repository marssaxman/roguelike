"""Ordinary interaction opportunities and single-user circulation conflicts."""

from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass

from floor_analysis import SIDES
from furnishing_circulation import OrdinaryNetwork
from furnishing_experiment import ExperimentFloor, Kind, Placement
from furnishing_geometry import interaction_tiles, usable_interactions
from maze.basemap import Position


@dataclass(frozen=True)
class OrdinaryUse:
    standing: frozenset[Position] = frozenset()
    seated: frozenset[Position] = frozenset()
    critical: frozenset[Position] = frozenset()

    @property
    def available(self) -> int:
        return len(self.standing) + len(self.seated)

    @property
    def conflict(self) -> float:
        return len(self.critical) / max(1, len(self.standing))


def chair_approachable(point: Position, reachable: Set[Position]) -> bool:
    x, y = point
    return any((x + dx, y + dy) in reachable for _, dx, dy in SIDES)


def ordinary_use(floor: ExperimentFloor, item: Placement, occupied: Mapping[Position, Placement],
                 reachable: frozenset[Position], network: OrdinaryNetwork,
                 critical_cache: dict[Position, bool]) -> OrdinaryUse:
    room = floor.analysis.rooms[item.site.room_id]
    reachable = reachable & room.tiles
    kind = item.offering.kind
    if kind is Kind.CHAIR:
        return OrdinaryUse(seated=frozenset({item.site.position}) if chair_approachable(item.site.position, reachable)
                           else frozenset())
    standing = usable_interactions(floor, item.site, reachable)
    seated: frozenset[Position] = frozenset()
    if kind in (Kind.WORKTABLE, Kind.DESK):
        positions = interaction_tiles(item.site) & room.tiles - floor.landings
        seated = frozenset(p for p in positions if (chair := occupied.get(p)) is not None
                           and chair.offering.kind is Kind.CHAIR and chair_approachable(p, reachable))
    critical = set()
    if network.connected:
        for point in standing:
            if point not in critical_cache:
                critical_cache[point] = network.critical(point)
            if critical_cache[point]:
                critical.add(point)
    return OrdinaryUse(standing, seated, frozenset(critical))


def room_uses(floor: ExperimentFloor, items: Sequence[Placement], occupied: Mapping[Position, Placement],
              network: OrdinaryNetwork, reachable: frozenset[Position] | None = None) -> dict[int, OrdinaryUse]:
    cache: dict[Position, bool] = {}
    return {item.offering.id: ordinary_use(floor, item, occupied,
                                           network.reached if reachable is None else reachable, network, cache)
            for item in items}
