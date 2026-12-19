"""Descriptive endpoint connectivity, interaction usability and detours."""

from collections import Counter
from itertools import combinations
from typing import Any

from floor_analysis import SIDES
from furnishing_circulation import endpoints, ordinary_network
from furnishing_experiment import ExperimentFloor, Kind, Layout, _walk
from furnishing_geometry import occupied_tiles, usable_interactions, walkable_after
from furnishing_use import room_uses
from maze.basemap import Position


def summarize_circulation(floor: ExperimentFloor, layout: Layout) -> dict[str, Any]:
    occupied = {point: item for item in layout.placements for point in occupied_tiles(item.site)}
    mechanical = walkable_after(floor, layout.placements)
    ordinary = floor.walkable - occupied.keys()
    mechanical_reached = frozenset(_walk(floor.analysis.arrival, mechanical)[0])
    ordinary_reached = frozenset(_walk(floor.analysis.arrival, ordinary)[0])
    required = floor.approaches | floor.landings
    room_rows = []
    furnishing_rows = []
    counts: Counter[str] = Counter()
    by_kind: dict[str, Counter[str]] = {kind.value: Counter() for kind in Kind}
    served: set[int] = set()
    for rid, room in sorted(floor.analysis.rooms.items()):
        terminals = endpoints(floor, room)
        clear = room.tiles & ordinary
        network = ordinary_network(terminals, clear)
        pairs = []
        for first, second in combinations(sorted(terminals), 2):
            empty_distance = _walk(first, room.tiles)[0].get(second)
            mechanical_distance = _walk(first, room.tiles & mechanical)[0].get(second)
            distance = _walk(first, clear)[0].get(second)
            pairs.append((first, second, empty_distance, mechanical_distance, distance))
        critical = frozenset(p for p in network.witness - terminals if network.critical(p))
        shoulders = {(x+dx, y+dy) for x,y in network.witness for _,dx,dy in SIDES} & clear - network.witness
        room_rows.append({"room": rid, "endpoints": sorted(terminals),
                          "occupied_endpoints": sorted(terminals & occupied.keys()),
                          "missing": sorted(network.missing), "connected": network.connected,
                          "ordinary_reached": len(network.reached), "global_ordinary_reached": len(clear & ordinary_reached),
                          "pairs": pairs, "witness_length": max(0,len(network.witness)-1),
                          "witness": sorted(network.witness), "critical": sorted(critical),
                          "clear_shoulders": len(shoulders),
                          "lane_occupied": sorted(set(floor.lane) & room.tiles & occupied.keys())})
        counts["rooms"] += 1
        counts["connected_rooms"] += network.connected
        counts["endpoint_pairs"] += len(pairs)
        counts["disconnected_pairs"] += sum(p[4] is None for p in pairs)
        counts["detour_pairs"] += sum(p[4] is not None and p[2] is not None and p[4]>p[2] for p in pairs)
        counts["detour_steps"] += sum(p[4]-p[2] for p in pairs if p[4] is not None and p[2] is not None)
        counts["occupied_endpoints"] += len(terminals & occupied.keys())
        counts["critical_nonendpoint_tiles"] += len(critical)
        counts["clear_route_shoulders"] += len(shoulders)
        local = tuple(item for item in layout.placements if item.site.room_id == rid)
        uses = room_uses(floor, local, occupied, network, ordinary_reached)
        for item in local:
            use = uses[item.offering.id]
            eligible = usable_interactions(floor,item.site,mechanical_reached)
            no_access = use.available == 0
            all_interfere = network.connected and bool(use.standing) and not use.seated and use.standing == use.critical
            if item.offering.kind in (Kind.WORKTABLE,Kind.DESK):
                served.update(occupied[p].offering.id for p in use.seated)
            witness_overlap = use.standing & network.witness
            measures = {"furnishings": 1, "mechanically_usable": int(bool(eligible)),
                        "ordinary_usable": int(not no_access), "no_ordinary_access": int(no_access),
                        "all_use_interferes": int(all_interfere), "undefined_conflict": int(not network.connected),
                        "standing_slots": len(use.standing), "seated_slots": len(use.seated),
                        "critical_slots": len(use.critical), "witness_overlap": len(witness_overlap),
                        "unavailable_mechanical_slots": len(eligible - use.standing - use.seated)}
            counts.update(measures)
            by_kind[item.offering.kind.value].update(measures)
            furnishing_rows.append({"id": item.offering.id, "kind": item.offering.kind.value, "room": rid,
                                    "standing": sorted(use.standing), "seated": sorted(use.seated),
                                    "critical": sorted(use.critical), "witness_overlap": sorted(witness_overlap),
                                    "conflict_defined": network.connected, **measures})
    total = counts["furnishings"]
    return {"counts": dict(counts), "ordinary_usable_fraction": counts["ordinary_usable"]/total if total else None,
            "by_kind": {k: dict(v) for k,v in by_kind.items()}, "rooms": room_rows,
            "furnishings": furnishing_rows, "ordinary_serving_chairs": len(served),
            "mechanical_missing": sorted(required-mechanical_reached),
            "reference_lane_unreachable": sorted(frozenset(floor.lane)-mechanical_reached),
            "ordinary_missing": sorted(required-ordinary_reached),
            "global_ordinary_reached": len(ordinary_reached)}
