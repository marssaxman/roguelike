"""Geometry shared by the whole tower."""

from dataclasses import dataclass

from .basemap import BaseMap, Position


@dataclass(frozen=True)
class TowerMap:
    """A connected tower with its entry on each floor and a door on the perimeter."""

    levels: list[BaseMap]  # Ordered from the ground floor upward.
    exterior_door: Position  # Wall tile adjacent to levels[0].entry.
