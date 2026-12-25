"""Coordinate-based evaluation, independent of the placement weights."""
from __future__ import annotations

from collections import Counter, deque
from collections.abc import Sequence
from itertools import combinations
from math import hypot
from typing import Any

from floor_analysis import RoomAnalysis, SIDES
from furnishing import (
    FurnishedFloor, FurnishedRoom, FurnishingFloor, Kind, Placement, RectSite,
    interaction_tiles, occupied_tiles,
)
from furnishing.activities import ACTIVITIES
from furnishing.assessment import assess_activities
from furnishing.catalogue import AFFINITY
from furnishing.geometry import poses_for, size_of
from furnishing_checks import audit, reach
from maze.basemap import Position

Row = dict[str, Any]
TABLE = Kind.WORKTABLE
LARGE = {TABLE, Kind.BED, Kind.BATHTUB, Kind.SETTEE}


def neighbors(p: Position) -> set[Position]:
    x, y = p
    return {(x-1, y), (x+1, y), (x, y-1), (x, y+1)}


def distance(a: Position, b: Position) -> int:
    return abs(a[0]-b[0]) + abs(a[1]-b[1])


def connected_area(cells: set[Position]) -> int:
    largest = 0
    while cells:
        group = reach(min(cells), cells)
        largest = max(largest, len(group))
        cells -= group
    return largest


def route_costs(clear: set[Position], required: set[Position]) -> dict[Position, dict[Position, int]]:
    routes = {}
    for start in sorted(required):
        distances = {start: 0}
        queue = deque([start])
        while queue:
            p = queue.popleft()
            for q in neighbors(p) & clear:
                if q not in distances:
                    distances[q] = distances[p] + 1
                    queue.append(q)
        assert len(distances) == len(clear)
        routes[start] = distances
    return routes


def cut_cells(clear: set[Position], required: set[Position]) -> set[Position]:
    """Internal articulation points which disconnect two required positions.

    Only cells on a spanning route can be cuts. Use a coordinate flood for
    each such cell rather than the placement engine's bitboard.
    """
    if len(required) < 2:
        return set()
    start = min(required)
    parent = {start: start}
    queue = deque([start])
    while queue:
        p = queue.popleft()
        for q in neighbors(p) & clear:
            if q not in parent:
                parent[q] = p
                queue.append(q)
    path = set()
    for end in required:
        while end != start and end not in path:
            path.add(end)
            end = parent[end]
    return {p for p in path - required if not required <= reach(start, clear - {p})}


def navigation(tiles: set[Position], clear: set[Position], required: set[Position]) -> Row:
    before = route_costs(tiles, required)
    after = route_costs(clear, required)
    links = list(combinations(sorted(required), 2))
    lengths = [after[p][q] for p, q in links]
    baseline = [before[p][q] for p, q in links]
    cuts = cut_cells(clear, required)
    prior = cut_cells(tiles, required)
    # Open 2x2 footprints are counted once by their NW corner. The union of
    # their cells gives a maneuvering area, independent of total clear area.
    wide = set()
    for x, y in clear:
        square = {(x, y), (x+1, y), (x, y+1), (x+1, y+1)}
        if square <= clear:
            wide.update(square)
    degree = Counter(len(neighbors(p) & clear) for p in clear)
    loops = sum(n * k for n, k in degree.items()) // 2 - len(clear) + 1
    return {
        "links": len(links), "steps": sum(lengths), "base_steps": sum(baseline),
        "worst_detour": max((a-b for a, b in zip(lengths, baseline)), default=0),
        "cuts": len(cuts), "new_cuts": len(cuts-prior), "loops": loops,
        "dead_ends": sum(len(neighbors(p) & clear) == 1 for p in clear-required),
        "wide": len(wide), "largest_wide": connected_area(wide),
    }


def occupied_groups(room: FurnishedRoom) -> dict[int, int]:
    groups = {p.offering.id: p.offering.id for p in room.placements}
    for group in room.assemblies:
        for identity in group.members:
            groups[identity] = group.members[0]
    return groups


def edge_distances(item: Placement, clear: set[Position], seats: set[Position]) -> list[float]:
    """Uncapped mean bare depth per side, counting a usable seat only as
    the first tile of a surface's usable approach."""
    foot = occupied_tiles(item.site)
    result = []
    for _, dx, dy in SIDES:
        rays = []
        for x, y in foot:
            q = x+dx, y+dy
            if q in foot:
                continue
            count = 0
            if q in seats:
                count += 1
                q = q[0]+dx, q[1]+dy
            while q in clear:
                count += 1
                q = q[0]+dx, q[1]+dy
            rays.append(count)
        result.append(sum(rays)/len(rays))
    return result


def spatial(room: FurnishedRoom, geometry: RoomAnalysis, clear: set[Position],
            available: set[Position]) -> Row:
    items = room.placements
    groups = occupied_groups(room)
    tiles = geometry.tiles
    large = [p for p in items if p.offering.kind in LARGE and len(occupied_tiles(p.site)) >= 3]
    tables = [p for p in items if p.offering.kind == TABLE and len(occupied_tiles(p.site)) >= 3]
    long = [p for p in tables if max(size_of(p.offering)) >= 4]
    contacts = parallel = parallel_near = partitions = 0
    for first, second in combinations(large, 2):
        a, b = occupied_tiles(first.site), occupied_tiles(second.site)
        if groups[first.offering.id] == groups[second.offering.id]:
            continue
        if any(neighbors(p) & b for p in a):
            contacts += 1
    for first, second in combinations(long, 2):
        a, b = occupied_tiles(first.site), occupied_tiles(second.site)
        assert isinstance(first.site, RectSite) and isinstance(second.site, RectSite)
        axis = int(first.site.pose.height > first.site.pose.width)
        if axis != int(second.site.pose.height > second.site.pose.width):
            continue
        overlap = len({p[axis] for p in a} & {p[axis] for p in b})
        if overlap < 3:
            continue
        gap = min(abs(p[1-axis]-q[1-axis]) for p in a for q in b) - 1
        parallel += gap == 0
        parallel_near += gap == 1
    for table in long:
        assert isinstance(table.site, RectSite)
        axis = int(table.site.pose.height > table.site.pose.width)
        # A long slab with <=1 bare tile at each end of the room can
        # screen off a bay. Count the geometric risk, not a proven cut.
        limits = [p[axis] for p in occupied_tiles(table.site)]
        partitions += min(limits) - geometry.bounds[0][axis] <= 1 and geometry.bounds[1][axis] - max(limits) <= 1

    depths = []
    imbalance = []
    for item in large:
        seat = available if item.offering.kind == TABLE else set()
        edges = edge_distances(item, clear, seat)
        if item.offering.kind == Kind.BED:
            assert isinstance(item.site, RectSite)
            back = next(i for i, (side, _, _) in enumerate(SIDES) if side == item.site.pose.back)
            sides = edges[(back+1)%4], edges[(back+3)%4]
            depths.append((sum(sides)+edges[(back+2)%4])/3)
            imbalance.append(abs(sides[0]-sides[1]))
        elif item.offering.kind != Kind.SETTEE:
            depths.append(sum(edges)/4)
            imbalance.append((abs(edges[0]-edges[2])+abs(edges[1]-edges[3]))/2)

    occupied = set(tiles) - clear
    # Center of mass relative to the centroid of the actual room. Report
    # separately for wall objects and internally oriented pieces.
    cx, cy = (sum(p[i] for p in tiles)/len(tiles) for i in (0, 1))
    def offset(points: set[Position]) -> float | None:
        if not points:
            return None
        x, y = (sum(p[i] for p in points)/len(points) for i in (0, 1))
        return hypot(x-cx, y-cy) / hypot(*geometry.size)
    internal = {p for item in items if item.offering.kind in (TABLE, Kind.DESK, Kind.ARMCHAIR)
                for p in occupied_tiles(item.site)}
    # Concentration in the busiest sliding 5x5 window versus the room's
    # typical occupancy. Exclude windows with fewer than 12 interior tiles.
    windows = []
    for x, y in tiles:
        patch = {(x+dx, y+dy) for dx in range(-2, 3) for dy in range(-2, 3)} & tiles
        if len(patch) >= 12:
            windows.append(len(patch & occupied)/len(patch))
    excess = max(windows, default=0.) - len(occupied)/len(tiles)
    empty = {p for p in clear if not neighbors(p) & occupied}
    adjacency = sum(1 for p, q in combinations(items, 2)
                    if groups[p.offering.id] != groups[q.offering.id]
                    and (p.offering.kind, q.offering.kind) not in AFFINITY
                    and (q.offering.kind, p.offering.kind) not in AFFINITY
                    and p.offering.kind != Kind.CHAIR and q.offering.kind != Kind.CHAIR
                    and any(neighbors(x) & occupied_tiles(q.site) for x in occupied_tiles(p.site)))
    return {"large": len(large), "tables": len(tables), "long": len(long),
            "large_pairs": len(large)*(len(large)-1)//2, "touch": contacts, "unrelated": adjacency,
            "parallel": parallel, "parallel_near": parallel_near, "partitions": partitions,
            "depth": sum(depths), "imbalance": sum(imbalance), "depth_n": len(depths),
            "offset": offset(occupied), "internal_offset": offset(internal),
            "excess": max(0., excess), "remote": len(empty), "largest_remote": connected_area(empty),
            "crowded_open": int(len(tiles)>=49 and excess>.3 and len(empty)>=len(tiles)*.3)}


def evaluate(floor: FurnishingFloor, room: FurnishedRoom) -> Row:
    geometry = floor.analysis.rooms[room.room_id]
    items = room.placements
    realized = assess_activities(floor, room.room_id, items)
    afford = realized.affordances
    occupied = {p for item in items for p in occupied_tiles(item.site)}
    clear = set(geometry.tiles) - occupied
    required = set((floor.approaches | floor.landings) & geometry.tiles)
    assert required and required <= clear
    assert afford.reachable_clear == len(clear)
    by_id = {p.offering.id: p for p in items}
    available = set(afford.chairs)
    # Extra checks beyond the tool audit, including rotational equivalence,
    # unique membership, initial seat semantics and identity conservation.
    members: set[int] = set()
    seats = 0
    lost = 0
    for a in room.assemblies:
        assert not members.intersection(a.members)
        assert len(set(a.members)) == len(a.members)
        members.update(a.members)
        for i in a.members[1:]:
            seats += 1
            lost += by_id[i].site.position not in available
    perimeter = usable = 0
    positions: set[Position] = set()
    comfortable: set[Position] = set()
    beds = bed_usable = 0
    for item in items:
        site = item.site
        pose = site.pose if isinstance(site, RectSite) else None
        if pose:
            assert pose in poses_for(item.offering)
        uses = afford.uses[item.offering.id]
        facing = interaction_tiles(site)
        if item.offering.kind == TABLE and len(occupied_tiles(site)) >= 3:
            perimeter += len(facing)
            usable += uses.available
        if item.offering.kind == Kind.BED:
            beds += len(facing)
            bed_usable += len(uses.standing)
        positions.update(uses.standing)
        comfortable.update(p for p in uses.standing if p not in required and len(neighbors(p) & clear) >= 2
                           and p not in uses.critical)
    # Per-person availability counts each chair once, even with two tables.
    seat_exits = [len(neighbors(p) & clear) for p in available]
    assert all(seat_exits)
    target = [int(v > 0) for v in room.intended]
    return {
        "area": len(geometry.tiles), "size": geometry.size, "degree": geometry.degree,
        "through": geometry.on_shortest_route, "landing": bool(geometry.tiles & floor.landings),
        "count": len(items), "occupied": len(occupied), "clear": len(clear),
        "vacant": int(not items), "capacity": realized.capacities, "scores": realized.scores,
        "intended": target, "satisfied": sum(bool(n) and bool(t) for n, t in zip(realized.capacities, target)),
        "incidental": sum(bool(n) and not t for n, t in zip(realized.capacities, target)),
        "standing": len(positions), "comfortable": len(comfortable), "seated": len(available),
        "seat_choice": sum(n >= 2 for n in seat_exits), "seats": seats, "lost": lost,
        "assemblies": len(room.assemblies), "shared": realized.shared_seats,
        "perimeter": perimeter, "usable": usable, "bed_edge": beds, "bed_usable": bed_usable,
        "working": sum(item.site.working_face in clear for item in items if item.offering.kind != Kind.CHAIR),
        "fixed_faces": sum(item.offering.kind != Kind.CHAIR for item in items),
        **spatial(room, geometry, clear, available), **navigation(set(geometry.tiles), clear, required),
    }


def verify_floor(furnished: FurnishedFloor) -> dict[int, Row]:
    audit(furnished)
    return {rid: evaluate(furnished.architecture, room) for rid, room in furnished.rooms.items()}


def inventory(room: FurnishedRoom) -> tuple[Any, ...]:
    return tuple((p.offering.id, p.offering.kind, size_of(p.offering)) for p in room.placements), room.assemblies
