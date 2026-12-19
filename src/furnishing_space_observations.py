"""Descriptive measurements for the fourth furnishing experiment."""

from collections import Counter
from dataclasses import dataclass
from typing import Any

from furnishing_experiment import ExperimentFloor, Kind, Layout, Placement, _walk
from furnishing_geometry import area_of, occupied_tiles, size_of, usable_interactions, walkable_after
from furnishing_rectangle_observations import summarize_rectangles, relationship_summary
from furnishing_space import DIRECTIONS, clear_behind, clear_patches, shifted, slots
from maze.basemap import Position


def largest_rectangle(cells: frozenset[Position]) -> int:
    """Largest completely clear rectangle, using the room's actual tile set."""
    if not cells:
        return 0
    xs, ys = zip(*cells)
    best = 0
    for top in range(min(ys), max(ys) + 1):
        common = set(range(min(xs), max(xs) + 1))
        for bottom in range(top, max(ys) + 1):
            common = {x for x in common if (x, bottom) in cells}
            if not common:
                break
            previous = None
            length = 0
            for x in sorted(common):
                length = length + 1 if previous == x - 1 else 1
                previous = x
                best = max(best, length * (bottom - top + 1))
    return best


@dataclass(frozen=True)
class RoomSpaceSummary:
    room: int
    bounds: tuple[int, int]
    area: int
    clear: int
    reachable: int
    isolated: int
    patches: tuple[int, ...]
    largest_clear_rectangle: int
    clear_shoulders: int
    shoulders: int
    occupied: int


def summarize_space(floor: ExperimentFloor, layout: Layout, initial: tuple[Placement, ...] = (),
                    budget: int | None = None, *, protect_lane: bool = True) -> dict[str, Any]:
    placed = layout.placements
    occupied = {p: item for item in placed for p in occupied_tiles(item.site)}
    walkable = walkable_after(floor, placed)
    reached = set(_walk(floor.analysis.arrival, walkable)[0])
    route = floor.landings | floor.approaches | frozenset(floor.lane)
    rooms = []
    for rid, room in sorted(floor.analysis.rooms.items()):
        clear = room.tiles - occupied.keys()
        shoulders = ({shifted(p, d) for p in route & room.tiles for d in DIRECTIONS} & room.tiles) - route
        rooms.append(RoomSpaceSummary(rid, room.size, len(room.tiles), len(clear),
                                      len(room.tiles & reached),
                                      sum(not any(shifted(p, d) in clear for d in DIRECTIONS) for p in clear),
                                      tuple(len(clear_patches(clear, size)) for size in (2, 3, 4)),
                                      largest_rectangle(clear), len(shoulders & clear), len(shoulders),
                                      len(room.tiles) - len(clear)))
    table_rows = []
    interaction_count = route_interactions = 0
    served: set[int] = set()
    withdrawal: set[int] = set()
    for item in placed:
        if item.offering.kind is Kind.CHAIR:
            continue
        eligible = usable_interactions(floor, item.site, reached)
        interaction_count += len(eligible)
        route_interactions += len(eligible & route)
        if item.offering.kind not in (Kind.WORKTABLE, Kind.DESK):
            continue
        clear_slots = 0
        chairs = set()
        clear_chairs = set()
        for point, direction in slots(item):
            if point not in eligible:
                continue
            occupant = occupied.get(point)
            if occupant is not None and occupant.offering.kind is not Kind.CHAIR:
                continue
            behind = clear_behind(point, direction, occupied, reached)
            clear_slots += behind
            if occupant is not None:
                chairs.add(occupant.offering.id)
                if behind:
                    clear_chairs.add(occupant.offering.id)
        served.update(chairs)
        withdrawal.update(clear_chairs)
        if item.offering.kind is Kind.WORKTABLE:
            table_rows.append({"id": item.offering.id, "size": size_of(item.offering),
                               "room": item.site.room_id, "perimeter": len(slots(item)),
                               "reachable": len(eligible), "clear_behind": clear_slots,
                               "chairs": len(chairs), "clear_chairs": len(clear_chairs),
                               "route_slots": len(eligible & route)})
    chair_penalties = []
    for decision in layout.decisions:
        if decision.offering.kind is Kind.CHAIR and decision.selected:
            weight = decision.selected
            lane_penalty = dict(weight.architectural_factors)["outside through lane and approaches"]
            circulation = weight.space.circulation if weight.space else 1.0
            chair_penalties.append((decision.offering.id, lane_penalty, circulation, lane_penalty * circulation))
    sizes = []
    for d in layout.decisions:
        if not d.size_choices:
            continue
        choice = next((s for s in d.size_choices if s.size == size_of(d.offering)), None)
        sizes.append({"id": d.offering.id, "kind": d.offering.kind.value,
                      "nominal": size_of(d.draw.offering), "selected": size_of(d.offering),
                      "placed": d.selected is not None, "room": d.selected.site.room_id if d.selected else None,
                      "room_bounds": floor.analysis.rooms[d.selected.site.room_id].size if d.selected else None,
                      "maximum": choice.maximum if choice else None, "top_three": choice.suitability if choice else None,
                      "expected": choice.expected if choice else None,
                      "realized": (d.selected.space.total_factor if d.selected.space else 1.) if d.selected else None,
                      "choices": d.size_choices, "reason": d.skip_reason})
    summary = summarize_rectangles(floor, layout, budget, protect_lane=protect_lane)
    nominal = sum(area_of(d.draw.offering) for d in layout.decisions)
    selected = sum(area_of(d.offering) for d in layout.decisions)
    missed = sum(area_of(d.offering) for d in layout.decisions if d.selected is None)
    return {"rectangles": summary, "rooms": tuple(rooms), "tables": table_rows,
            "served_chairs": len(served), "withdrawal_chairs": len(withdrawal),
            "route_interaction_positions": route_interactions, "interaction_positions": interaction_count,
            "chairs_on_route": sum(p.offering.kind is Kind.CHAIR and p.site.position in route for p in placed),
            "chair_lane_factors": chair_penalties, "size_draws": sizes,
            "size_changes": sum(d.offering != d.draw.offering for d in layout.decisions),
            "skips": dict(Counter(d.skip_reason for d in layout.decisions if d.skip_reason)),
            "initial_objects": len(initial), "initial_area": sum(area_of(p.offering) for p in initial),
            "nominal_area": nominal, "selected_area": selected, "missed_area": missed,
            "inventory_gap": budget - nominal if budget is not None else None,
            "new_area": selected - missed,
            "new_objects": sum(d.selected is not None for d in layout.decisions),
            "relationships": relationship_summary(floor, layout)}
