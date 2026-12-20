"""Independent physical opportunity assessment for the expanded laboratory vocabulary."""

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from furnishing import FurnishingFloor, Kind, Placement, assess_activities
from furnishing.experimental import EXTRA_ACTIVITIES
from furnishing.geometry import BedPose, RectSite
from activity_lab.experiment import ACTIVITIES, canonical
from maze.basemap import Position

ALL_ACTIVITIES = (*ACTIVITIES, *EXTRA_ACTIVITIES)
CAPACITY_FIELDS = (
    "cooking_stations", "dining_seats", "reading_seats", "writing_seats",
    "sleeping_places", "bathing_facilities", "comfortable_seats", "storage_facilities",
)


def assess_expanded(floor: FurnishingFloor, room_id: int, placed: Sequence[Placement]) -> dict[str, Any]:
    """Measure clear ordinary approaches, without inspecting intentions or acquisitions.

    A double bed can offer two sleeping places if two access positions exist.
    Each accessible tub and washstand supplies one facility, recorded separately.
    Each clear settee frontage tile supplies a comfortable seat, and an armchair
    needs one clear approach. A chest, cupboard or bookcase with at least one
    ordinary standing position supplies one accessible storage facility.
    """
    original = assess_activities(floor, room_id, placed)
    result = canonical(asdict(original))
    opportunities: dict[str, list[dict[str, Any]]] = {a: [] for a in EXTRA_ACTIVITIES}

    def add(activity: str, item: Placement, positions: frozenset[Position], capacity: int) -> None:
        if capacity:
            opportunities[activity].append({"id": item.offering.id, "kind": item.offering.kind.value,
                                             "positions": sorted(positions), "capacity": capacity})

    for p in placed:
        if p.site.room_id != room_id:
            continue
        positions = original.affordances.uses[p.offering.id].standing
        # Stair/entry landings are circulation facilities, not usable private or
        # comfortable access positions. No ordinary seat is reclassified.
        positions -= floor.landings
        if not positions:
            continue
        kind = p.offering.kind
        if kind is Kind.BED:
            assert isinstance(p.site, RectSite) and isinstance(p.site.pose, BedPose)
            width = p.site.pose.width if p.site.pose.back in ("north","south") else p.site.pose.height
            add("sleeping",p,positions,min(width,len(positions)))
        elif kind in (Kind.BATHTUB,Kind.WASHSTAND):
            add("bathing",p,positions,1)
        elif kind in (Kind.SETTEE,Kind.ARMCHAIR):
            add("lounging",p,positions,len(positions) if kind is Kind.SETTEE else 1)
        elif kind in (Kind.CHEST,Kind.CUPBOARD,Kind.BOOKCASE):
            add("storage",p,positions,1)
    capacities = [sum(item["capacity"] for item in opportunities[a]) for a in EXTRA_ACTIVITIES]
    tubs = sum(item["kind"] == Kind.BATHTUB.value for item in opportunities["bathing"])
    washstands = sum(item["kind"] == Kind.WASHSTAND.value for item in opportunities["bathing"])

    def score(value: float) -> float:
        return value / (1 + value)

    values = (capacities[0], tubs+.5*washstands, capacities[2], capacities[3])
    result.update(dict(zip(CAPACITY_FIELDS[4:], capacities)))
    result["accessible_bathtubs"] = tubs
    result["accessible_washstands"] = washstands
    result["scores"] = [*original.scores, *(score(x) for x in values)]
    result["expanded_opportunities"] = canonical(opportunities)
    return dict(result)
