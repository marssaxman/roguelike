"""Reachable standing and seated interaction positions."""

from collections.abc import Mapping, Set
from dataclasses import dataclass

from floor_analysis import SIDES
from furnishing.model import FurnishingFloor, Kind, Placement
from furnishing.spatial import SPATIAL
from furnishing.geometry import interaction_tiles, usable_interactions
from maze.basemap import Position


@dataclass(frozen=True)
class UseAvailability:
    standing: frozenset[Position] = frozenset()
    seated: frozenset[Position] = frozenset()

    @property
    def available(self) -> int:
        return len(self.standing) + len(self.seated)


def has_approach(point: Position, reachable: Set[Position]) -> bool:
    x, y = point
    return any((x + dx, y + dy) in reachable for _, dx, dy in SIDES)


def ordinary_availability(floor: FurnishingFloor, item: Placement, occupied: Mapping[Position, Placement],
                          reachable: frozenset[Position]) -> UseAvailability:
    room = floor.analysis.rooms[item.site.room_id]
    reachable = reachable & room.tiles
    kind = item.offering.kind
    if kind is Kind.CHAIR:
        return UseAvailability(seated=frozenset({item.site.position}) if has_approach(item.site.position, reachable)
                               else frozenset())
    standing = usable_interactions(floor, item.site, reachable)
    seated: frozenset[Position] = frozenset()
    if SPATIAL[kind].surface:
        positions = interaction_tiles(item.site) & room.tiles - floor.landings
        seated = frozenset(p for p in positions if (chair := occupied.get(p)) is not None
                           and chair.offering.kind is Kind.CHAIR and has_approach(p, reachable))
    return UseAvailability(standing, seated)
