"""Independent measurements of completed floors and actual usable journeys."""

from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict
from math import fsum, isclose
from statistics import median
from typing import Any

from activity_lab.allocation import Allocation, Condition
from activity_lab.experiment import (
    ACTIVITIES, Case, allocate_floor, canonical, fingerprint, intended_metrics, restore_placement,
    room_seed, vector,
)
from floor_analysis import SIDES
from furnishing import FurnishingFloor, Kind, Placement, assess_activities, occupied_tiles
from furnishing.circulation import endpoints, ordinary_network
from furnishing.geometry import interaction_tiles, is_flexible_table, required_tiles
from maze.basemap import Position

CAPACITY_FIELDS = ("cooking_stations", "dining_seats", "reading_seats", "writing_seats")


def neighbors(point: Position) -> Iterable[Position]:
    x, y = point
    return ((x+dx, y+dy) for _, dx, dy in SIDES)


def walk(starts: Iterable[Position], clear: frozenset[Position]) -> tuple[dict[Position, int], dict[Position, Position]]:
    distances = {p: 0 for p in sorted(set(starts) & clear)}
    previous: dict[Position, Position] = {}
    queue = deque(distances)
    while queue:
        point = queue.popleft()
        for target in neighbors(point):
            if target in clear and target not in distances:
                distances[target] = distances[point] + 1
                previous[target] = point
                queue.append(target)
    return distances, previous


def check_case(floor: FurnishingFloor, record: Mapping[str, Any]) -> dict[str, Any]:
    """Validate saved allocation and physical evidence using current architecture."""
    case_data = record["case"]
    case = Case(case_data["tower_seed"], case_data["floor"], Condition(case_data["condition"]), case_data["allocation_seed"])
    if fingerprint(floor) != record["floor_fingerprint"]:
        raise ValueError("Measured architecture differs from saved case.")
    allocation = allocate_floor(floor.analysis, case)
    all_occupied: set[Position] = set()
    local_failures = []
    for rid, room in floor.analysis.rooms.items():
        saved = record["rooms"][str(rid)]
        if list(vector(allocation.matrix[rid])) != saved["intended"] or room_seed(case, rid) != saved["room_seed"]:
            raise ValueError("Allocation or room seed differs from saved case.")
        placements = tuple(restore_placement(p) for p in saved["placements"])
        if len({p.offering.id for p in placements}) != len(placements):
            raise ValueError("Duplicate furnishing IDs in a room.")
        local_occupied: set[Position] = set()
        required = endpoints(floor, room)
        for item in placements:
            cells = occupied_tiles(item.site)
            if item.site.room_id != rid or not cells <= room.tiles or cells & (all_occupied | local_occupied | required):
                raise ValueError("Illegal furnishing footprint.")
            local_occupied.update(cells)
        if saved["occupied"] != len(local_occupied):
            raise ValueError("Recorded occupancy differs.")
        if canonical(asdict(assess_activities(floor, rid, placements))) != saved["realized"]:
            raise ValueError("Independent activity evidence differs from saved case.")
        network = ordinary_network(required, room.tiles - local_occupied)
        blockers = {tile for p in placements if p.offering.kind is not Kind.CHAIR for tile in occupied_tiles(p.site)}
        mechanical = walk(required and (min(required),) or (), room.tiles - blockers)[0]
        missing_faces = [p.offering.id for p in placements
                         if not required_tiles(p.site) <= mechanical.keys()
                         or (is_flexible_table(p.site) and not (interaction_tiles(p.site)-floor.landings) & mechanical.keys())]
        if not network.connected or missing_faces or not required <= mechanical.keys():
            local_failures.append({"room": rid, "ordinary_missing": sorted(network.missing), "mechanical_missing": missing_faces})
        all_occupied.update(local_occupied)
    for index, activity in enumerate(ACTIVITIES):
        total = fsum(room["intended"][index] for room in record["rooms"].values())
        if not isclose(total, record["totals"][activity], rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("Activity demand was not conserved.")
    clear = floor.walkable - all_occupied
    reached, _ = walk((floor.analysis.arrival,), clear)
    missing = (floor.approaches | floor.landings) - reached.keys()
    return {"local_failures": local_failures, "floor_missing_endpoints": sorted(missing),
            "walkable_tiles": len(clear), "reachable_tiles": len(reached)}


def opportunities(floor: FurnishingFloor, record: Mapping[str, Any], clear: frozenset[Position]) -> dict[str, list[tuple[int, Position, frozenset[Position]]]]:
    result: dict[str, list[tuple[int, Position, frozenset[Position]]]] = {a: [] for a in ACTIVITIES}
    for rid_text, room in record["rooms"].items():
        rid = int(rid_text)
        affordances = room["realized"]["affordances"]
        placements = {p["offering"]["id"]: p for p in room["placements"]}
        for identity, tables in affordances["preparation"].items():
            if tables:
                point: Position = tuple(placements[int(identity)]["site"]["position"])
                standing = frozenset(tuple(p) for p in affordances["uses"][identity]["standing"]) & clear
                result["cooking"].append((rid, point, standing))
        for activity, group in (("eating", "tables"), ("reading", "reading"), ("writing", "desks")):
            seats = {tuple(p) for ps in affordances[group].values() for p in ps}
            for seat in sorted(seats):
                result[activity].append((rid, seat, frozenset(neighbors(seat)) & clear & floor.analysis.rooms[rid].tiles))
    return result


def journeys(floor: FurnishingFloor, record: Mapping[str, Any], source: str, target: str) -> dict[str, Any]:
    occupied = {tile for room in record["rooms"].values() for p in room["placements"]
                for tile in occupied_tiles(restore_placement(p).site)}
    clear = floor.walkable - occupied
    facilities = opportunities(floor, record, clear)
    starts, ends = facilities[source], facilities[target]
    journeys: list[dict[str, Any]] = []
    owner = {tile: rid for rid, room in floor.analysis.rooms.items() for tile in room.tiles}
    openings = {o.position: o.kind for room in floor.analysis.rooms.values() for o in room.openings}
    for rid, point, positions in starts:
        distances, previous = walk(positions, clear)
        possible = [(distances[p], other, anchor, p) for other, anchor, approaches in ends for p in approaches if p in distances]
        if not possible:
            continue
        distance, destination, anchor, end = min(possible)
        path = [end]
        while path[-1] in previous:
            path.append(previous[path[-1]])
        sequence: list[int] = []
        for tile in reversed(path):
            other_room = owner.get(tile)
            if other_room is not None and (not sequence or sequence[-1] != other_room):
                sequence.append(other_room)
        relation = ("same room" if rid == destination else
                    "neighbor" if any(o.neighbor == destination for o in floor.analysis.rooms[rid].openings) else "remote")
        journeys.append({"source_room": rid, "source": point, "destination_room": destination, "destination": anchor,
                         "steps": distance, "relation": relation, "rooms": sequence,
                         "intervening_rooms": sequence[1:-1],
                         "openings": [openings[p] for p in reversed(path) if p in openings]})
    return {"source": source, "target": target, "sources": len(starts), "targets": len(ends),
            "missing_source": not starts, "missing_target": not ends, "unreachable_sources": len(starts)-len(journeys),
            "median_steps": median([j["steps"] for j in journeys]) if journeys else None,
            "relations": {r: sum(j["relation"]==r for j in journeys) for r in ("same room","neighbor","remote")},
            "journeys": journeys}


def measure(floor: FurnishingFloor, record: Mapping[str, Any]) -> dict[str, Any]:
    audit = check_case(floor, record)
    areas = {i: len(r.tiles) for i,r in sorted(floor.analysis.rooms.items())}
    rows = record["rooms"]
    capacities = {a: sum(rows[str(r)]["realized"][field] for r in areas) for a,field in zip(ACTIVITIES,CAPACITY_FIELDS)}
    group_ids = {
        "through route": [r.id for r in floor.analysis.rooms.values() if r.on_shortest_route],
        "mandatory journey": [r.id for r in floor.analysis.rooms.values() if r.cuts_journey],
        "stairs": sorted({floor.analysis.arrival_room, floor.analysis.destination_room}),
        "junctions (degree ≥ 3)": [r.id for r in floor.analysis.rooms.values() if r.degree >= 3],
        "dead ends (degree 1)": [r.id for r in floor.analysis.rooms.values() if r.degree == 1],
    }
    groups = {name: {"rooms": ids, "tiles": sum(areas[r] for r in ids),
                     "intended": [fsum(rows[str(r)]["intended"][a] for r in ids) for a in range(4)],
                     "capacities": [sum(rows[str(r)]["realized"][f] for r in ids) for f in CAPACITY_FIELDS]}
              for name, ids in group_ids.items()}
    allocation = Allocation({r: dict(zip(ACTIVITIES, rows[str(r)]["intended"])) for r in areas},
                            record["draws"], {a: tuple(v) for a,v in record["quantities"].items()})
    return {"intended": intended_metrics(areas, allocation),
            "empty_rooms": sum(not rows[str(r)]["placements"] for r in areas),
            "sparse_rooms": sum(rows[str(r)]["occupied"]/areas[r] <= .1 for r in areas),
            "coverage": sum(row["occupied"] for row in rows.values())/sum(areas.values()),
            "usable_clear_fraction": sum(row["realized"]["affordances"]["reachable_clear"] for row in rows.values())/sum(areas.values()),
            "capacities": capacities,
            "mean_scores": [fsum(row["realized"]["scores"][i] for row in rows.values())/len(rows) for i in range(4)],
            "intended_without_score": [sum(row["intended"][i]>0 and row["realized"]["scores"][i]==0 for row in rows.values()) for i in range(4)],
            "intended_without_capacity": [sum(row["intended"][i]>0 and row["realized"][f]==0 for row in rows.values()) for i,f in enumerate(CAPACITY_FIELDS)],
            "secondary_capacity_rooms": [sum(row["intended"][i]==0 and row["realized"][f]>0 for row in rows.values()) for i,f in enumerate(CAPACITY_FIELDS)],
            "multiactivity_rooms": sum(sum(row["realized"][f]>0 for f in CAPACITY_FIELDS)>1 for row in rows.values()),
            "activity_groups": groups, "circulation": audit,
            "journeys": [journeys(floor, record, "cooking", "eating"), journeys(floor, record, "reading", "writing")]}
