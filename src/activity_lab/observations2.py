"""Independent physical audits and descriptive measurements for experiment two."""

from collections import Counter, defaultdict, deque
from collections.abc import Mapping, Sequence
from math import ceil, exp, fsum, isclose, log, sqrt
from statistics import mean
from typing import Any

from activity_lab.experiment import ACTIVITIES, canonical, fingerprint
from activity_lab.allocation import Allocation
from activity_lab.experiment2 import (
    Case2, Vocabulary, allocate_case, cache_key2, case_from_record, local_seed, local_vector,
    restore_item, total_demand,
)
from activity_lab.observations import journeys, walk
from activity_lab.vocabulary import ALL_ACTIVITIES, CAPACITY_FIELDS, assess_expanded
from floor_analysis import FloorAnalysis
from furnishing import FurnishingFloor, Kind, Placement, occupied_tiles
from furnishing.circulation import endpoints
from furnishing.experimental import EXTRA_KINDS
from furnishing.geometry import RectSite, interaction_tiles, is_flexible_table, required_tiles
from maze.basemap import Position

ORIGINAL_KINDS = tuple(k for k in Kind if k not in EXTRA_KINDS)


def average(values: Sequence[float]) -> float:
    return mean(values) if values else 0.


def entropy(values: Sequence[float]) -> float:
    total = fsum(values)
    return -fsum(v/total*log(v/total) for v in values if v) if total else 0.


def normalized_entropy(values: Sequence[float]) -> float:
    return entropy(values)/log(len(values)) if len(values)>1 else 0.


def similarity(first: Sequence[float], second: Sequence[float]) -> float | None:
    a,b = fsum(first),fsum(second)
    if not a or not b:
        return None
    return 1-.5*fsum(abs(x/a-y/b) for x,y in zip(first,second))


def pairwise_profiles(vectors: Sequence[Sequence[float]]) -> dict[str, float]:
    measured = []
    excluded = both_empty = 0
    for i,first in enumerate(vectors):
        for second in vectors[i+1:]:
            value = similarity(first,second)
            if value is None:
                excluded += 1
                both_empty += int(not any(first) and not any(second))
            else:
                measured.append(value)
    return {"similarity":average(measured),"pairs":len(measured),"excluded_empty":excluded,"both_empty":both_empty}


def graph(analysis: FloorAnalysis) -> dict[int, tuple[int,...]]:
    return {rid:tuple(sorted({o.neighbor for o in room.openings if o.neighbor is not None}))
            for rid,room in analysis.rooms.items()}


def graph_component(adjacency: Mapping[int,Sequence[int]], start: int, excluded: set[int]) -> set[int]:
    reached = {start}
    pending = deque([start])
    while pending:
        r = pending.popleft()
        for n in adjacency[r]:
            if n not in reached and n not in excluded:
                reached.add(n)
                pending.append(n)
    return reached


def betweenness(analysis: FloorAnalysis) -> dict[int,float]:
    """Brandes dependency accumulation; normalized over directed pairs of other rooms."""
    adjacency = graph(analysis)
    result = dict.fromkeys(adjacency,0.)
    for source in sorted(adjacency):
        predecessors: dict[int,list[int]] = defaultdict(list)
        paths = dict.fromkeys(adjacency,0)
        paths[source] = 1
        distances = {source:0}
        stack = []
        queue = deque([source])
        while queue:
            r = queue.popleft()
            stack.append(r)
            for n in adjacency[r]:
                if n not in distances:
                    distances[n] = distances[r]+1
                    queue.append(n)
                if distances[n] == distances[r]+1:
                    paths[n] += paths[r]
                    predecessors[n].append(r)
        dependency = dict.fromkeys(adjacency,0.)
        for r in reversed(stack):
            for p in predecessors[r]:
                dependency[p] += paths[p]/paths[r]*(1+dependency[r])
            if r != source:
                result[r] += dependency[r]
    denominator = (len(adjacency)-1)*(len(adjacency)-2)
    return {r:v/denominator if denominator else 0. for r,v in result.items()}


def relative_geometry(floor: FurnishingFloor, rid: int) -> tuple[Any,...]:
    room = floor.analysis.rooms[rid]
    x,y = room.bounds[0]
    def rel(p: Position) -> Position:
        return p[0]-x,p[1]-y
    return (tuple(sorted(rel(p) for p in room.tiles)),
            tuple(sorted((rel(o.position),rel(o.approach),o.kind) for o in room.openings)),
            rel(floor.analysis.arrival) if floor.analysis.arrival in room.tiles else None,
            rel(floor.analysis.destination) if floor.analysis.destination in room.tiles else None)


def relative_placements(floor: FurnishingFloor, rid: int, placements: Sequence[Placement]) -> tuple[tuple[Any,...],frozenset[tuple[int,int,str]]]:
    x,y = floor.analysis.rooms[rid].bounds[0]
    signatures = []
    cells: set[tuple[int,int,str]] = set()
    for p in placements:
        kind = p.offering.kind
        site = p.site
        pose = site.pose if isinstance(site,RectSite) else None
        face = (site.working_face[0]-x,site.working_face[1]-y) if not isinstance(site,RectSite) and kind is not Kind.CHAIR else None
        signatures.append((kind.value,site.position[0]-x,site.position[1]-y,
                           pose.width if pose else 1,pose.height if pose else 1,pose.back if pose else "",face))
        cells.update((px-x,py-y,kind.value) for px,py in occupied_tiles(site))
    return tuple(sorted(signatures)),frozenset(cells)


def arrangement_comparison(entries: Sequence[tuple[tuple[Any,...],tuple[Any,...],frozenset[tuple[int,int,str]]]]) -> dict[str,int]:
    pairs = duplicates = near = empty = 0
    groups: dict[tuple[Any,...],list[tuple[tuple[Any,...],frozenset[tuple[int,int,str]]]]] = defaultdict(list)
    for geom,sig,cells in entries:
        groups[geom].append((sig,cells))
    for group in groups.values():
        for i,(a,tiles_a) in enumerate(group):
            for b,tiles_b in group[i+1:]:
                pairs += 1
                duplicates += a==b
                union = tiles_a | tiles_b
                if union:
                    near += len(tiles_a & tiles_b)/len(union)>=.85
                else:
                    empty += 1
    return {"geometry_pairs":pairs,"exact_duplicates":duplicates,"near_tile_kind_pairs":near,"both_empty":empty}


def audit_case(floor: FurnishingFloor, record: Mapping[str,Any], *, case: Case2 | None = None,
               allocation: Allocation[int,str] | None = None) -> dict[str,Any]:
    case = case if case is not None else case_from_record(record)
    areas = {rid:len(r.tiles) for rid,r in sorted(floor.analysis.rooms.items())}
    if fingerprint(floor)!=record["floor_fingerprint"]:
        raise AssertionError("Measured architecture fingerprint differs.")
    allocation = allocation if allocation is not None else allocate_case(areas,case)
    if canonical(allocation.draws)!=record["draws"] or canonical(allocation.quantities)!=record["quantities"]:
        raise AssertionError("Allocation draw evidence differs.")
    totals = total_demand(areas,case.vocabulary)
    if totals!=record["totals"]:
        raise AssertionError("Demand totals differ.")
    for i,(activity,total) in enumerate(totals.items()):
        assigned = fsum(r["intended"][i] for r in record["rooms"].values())
        if not isclose(assigned,total,rel_tol=1e-12,abs_tol=1e-12):
            raise AssertionError("Demand is not conserved.")
    occupied: set[Position] = set()
    mechanical_blockers: set[Position] = set()
    failures = []
    inaccessible = 0
    for rid,room in floor.analysis.rooms.items():
        saved = record["rooms"][str(rid)]
        intended = local_vector(allocation.matrix[rid],case.vocabulary)
        seed = local_seed(case,rid)
        if list(intended)!=saved["intended"] or seed!=saved["room_seed"]:
            raise AssertionError("Saved room provenance differs.")
        if cache_key2(record["floor_fingerprint"],rid,intended,seed)!=saved["cache_key"]:
            raise AssertionError("Room cache key differs.")
        placements = [restore_item(x) for x in saved["placements"]]
        if len({p.offering.id for p in placements})!=len(placements):
            raise AssertionError("Duplicate furnishing identity in room.")
        local: set[Position] = set()
        blockers: set[Position] = set()
        required = endpoints(floor,room)
        for p in placements:
            cells = occupied_tiles(p.site)
            if p.site.room_id!=rid or not cells<=room.tiles or cells & (local|occupied|required):
                raise AssertionError("Illegal footprint in recorded layout.")
            local.update(cells)
            if p.offering.kind is not Kind.CHAIR:
                blockers.update(cells)
        if len(local)!=saved["occupied"]:
            raise AssertionError("Recorded footprint count differs.")
        free = room.tiles-blockers
        ordinary_clear = room.tiles-local
        root = (min(required),) if required else ()
        mechanically_reached = walk(root,free)[0].keys()
        ordinary_reached = walk(root,ordinary_clear)[0].keys()
        isolated = (room.tiles-local)-mechanically_reached
        inaccessible += len(isolated)
        missing = required-ordinary_reached
        missing_faces = [p.offering.id for p in placements
                         if not required_tiles(p.site)<=mechanically_reached
                         or (is_flexible_table(p.site) and not (interaction_tiles(p.site)-floor.landings)&mechanically_reached)]
        if isolated or missing or missing_faces or free-mechanically_reached:
            failures.append({"room":rid,"isolated":sorted(isolated),"missing_endpoints":sorted(missing),
                             "missing_working_faces":missing_faces})
        actual = assess_expanded(floor,rid,placements)
        if actual!=saved["realized"]:
            raise AssertionError("Independent realized opportunity evidence differs.")
        for options in actual["expanded_opportunities"].values():
            for option in options:
                if not {tuple(p) for p in option["positions"]} <= ordinary_reached-floor.landings:
                    raise AssertionError("A reported new opportunity has no ordinary access.")
        occupied.update(local)
        mechanical_blockers.update(blockers)
    root = (floor.analysis.arrival,)
    free = floor.walkable-mechanical_blockers
    clear = floor.walkable-occupied
    reached = walk(root,free)[0].keys()
    ordinary_reached_floor = walk(root,clear)[0].keys()
    missing = (floor.landings|floor.approaches)-ordinary_reached_floor
    global_isolated = clear-reached
    return {"local_failures":failures,"isolated_unoccupied":inaccessible,"floor_isolated_unoccupied":len(global_isolated),
            "floor_missing_endpoints":sorted(missing),"floor_mechanical_reachable":len(reached),
            "floor_ordinary_reachable":len(ordinary_reached_floor)}


def concentration(rooms: Mapping[str,Any], areas: Mapping[int,int]) -> dict[str,Any]:
    rows = [rooms[str(r)]["intended"] for r in areas]
    values = [tuple(row)+tuple(0. for _ in range(8-len(row))) for row in rows]
    loads = [fsum(row) for row in values]
    per_activity = {}
    for i,a in enumerate(ALL_ACTIVITIES):
        quantities = [row[i] for row in values]
        total = fsum(quantities)
        per_activity[a] = {"total":total,"entropy":normalized_entropy(quantities),
                           "effective_rooms":exp(entropy(quantities)) if total else 0.,
                           "represented_rooms":sum(q>0 for q in quantities)}
    densities = [load/area for load,area in zip(loads,areas.values())]
    avg = average(densities)
    return {"per_activity":per_activity,"zero_demand_rooms":sum(load==0 for load in loads),
            "represented_activities_per_room":average([float(sum(v>0 for v in row)) for row in values]),
            "mean_total_intensity":average(loads),"mean_room_density":avg,
            "room_density_sd":sqrt(average([(v-avg)**2 for v in densities])),
            "max_room_density":max(densities,default=0.)}


def exposure(floor: FurnishingFloor, record: Mapping[str,Any], centrality: Mapping[int,float],
             placed: Mapping[int,Sequence[Placement]]) -> dict[str,Any]:
    analysis = floor.analysis
    rooms = record["rooms"]
    adj = graph(analysis)
    threshold = sorted(centrality.values())[-max(1,ceil(len(centrality)/4))]
    groups = {
        "dead_ends":[r.id for r in analysis.rooms.values() if r.degree==1],
        "through_route":[r.id for r in analysis.rooms.values() if r.on_shortest_route],
        "junctions":[r.id for r in analysis.rooms.values() if r.degree>=3],
        "mandatory_journey":[r.id for r in analysis.rooms.values() if r.cuts_journey],
        "optional_rooms":[r.id for r in analysis.rooms.values() if not r.on_shortest_route],
        "high_betweenness":[rid for rid,b in centrality.items() if b>=threshold],
    }
    def intentions(rid: int) -> list[float]:
        v = rooms[str(rid)]["intended"]
        return v[4:6] if len(v)==8 else [0.,0.]
    def capacities(rid: int) -> list[int]:
        r = rooms[str(rid)]["realized"]
        return [r["sleeping_places"],r["bathing_facilities"]]
    by_group = {name:{"rooms":len(ids),"intended":[fsum(intentions(r)[i] for r in ids) for i in range(2)],
                      "capacities":[sum(capacities(r)[i] for r in ids) for i in range(2)]}
                for name,ids in groups.items()}
    private = {r for r in analysis.rooms if any(capacities(r))}
    communal = {r for r in private if rooms[str(r)]["realized"]["comfortable_seats"]+
                rooms[str(r)]["realized"]["dining_seats"]>=2}
    arrival = analysis.arrival_room
    avoid = private-{arrival}
    without_private = graph_component(adj,arrival,avoid)
    required_transit = set(analysis.rooms)-without_private-private
    occupied = {p for items in placed.values() for item in items for p in occupied_tiles(item.site)}
    distances,previous = walk((analysis.arrival,),floor.walkable-occupied)
    owner = {p:rid for rid,room in analysis.rooms.items() for p in room.tiles}
    def room_sequence(target: Position) -> list[int]:
        seq: list[int] = []
        path = [target]
        while path[-1] in previous:
            path.append(previous[path[-1]])
        for p in reversed(path):
            rid = owner.get(p)
            if rid is not None and (not seq or seq[-1]!=rid):
                seq.append(rid)
        return seq
    crossing = 0
    for rid,room in analysis.rooms.items():
        possible = room.tiles & distances.keys()
        if rid!=arrival and possible:
            sequence = room_sequence(min(possible,key=lambda p:(distances[p],p)))
            crossing += bool(set(sequence[1:-1]) & private)
    stairs = room_sequence(analysis.destination) if analysis.destination in distances and analysis.destination is not None else []
    return {"groups":by_group,"private_rooms":len(private),"private_communal_rooms":len(communal),
            "arrival_private":arrival in private,"other_rooms_requiring_private_transit":len(required_transit),
            "shortest_arrival_paths_crossing_private":crossing,"stair_route_rooms":stairs,
            "private_rooms_on_actual_stair_route":len(set(stairs[1:-1])&private),
            "private_mean_depth":average([float(analysis.rooms[r].from_arrival or 0) for r in private]),
            "private_mean_betweenness":average([centrality[r] for r in private])}


def measure_case(floor: FurnishingFloor, record: Mapping[str,Any], centrality: Mapping[int,float], *,
                 audit: Mapping[str,Any] | None = None) -> dict[str,Any]:
    audit = audit if audit is not None else audit_case(floor,record)
    areas = {r:len(room.tiles) for r,room in sorted(floor.analysis.rooms.items())}
    rows = record["rooms"]
    placed = {r:tuple(restore_item(p) for p in rows[str(r)]["placements"]) for r in areas}
    inventories = {r:Counter(p.offering.kind for p in placed[r]) for r in areas}
    full = [tuple(float(inv[k]) for k in Kind) for inv in inventories.values()]
    common = [tuple(float(inv[k]) for k in ORIGINAL_KINDS) for inv in inventories.values()]
    scores = [rows[str(r)]["realized"]["scores"] for r in areas]
    allowed = len(ORIGINAL_KINDS) if record["case"]["vocabulary"] == Vocabulary.V1.value else len(Kind)
    room_signatures = [(relative_geometry(floor,r),*relative_placements(floor,r,placed[r])) for r in areas]
    capacities = [sum(rows[str(r)]["realized"][f] for r in areas) for f in CAPACITY_FIELDS]
    def demand(r: int,i: int) -> float:
        v = rows[str(r)]["intended"]
        return v[i] if i<len(v) else 0.
    return {
        "audit":audit,
        "allocation":concentration(rows,areas),
        "area":sum(areas.values()),"rooms":len(areas),
        "coverage":sum(row["occupied"] for row in rows.values())/sum(areas.values()),
        "reachable_clear_fraction":sum(row["realized"]["affordances"]["reachable_clear"] for row in rows.values())/sum(areas.values()),
        "empty_rooms":sum(not placed[r] for r in areas),
        "sparse_rooms":sum(rows[str(r)]["occupied"]/areas[r]<=.1 for r in areas),
        "counts":{k.value:sum(inv[k] for inv in inventories.values()) for k in Kind},
        "capacities":capacities,
        "mean_scores":[average([row[i] for row in scores]) for i in range(8)],
        "rooms_with_capacity":[sum(rows[str(r)]["realized"][f]>0 for r in areas) for f in CAPACITY_FIELDS],
        "intended_without_capacity":[sum(demand(r,i)>0 and rows[str(r)]["realized"][f]==0 for r in areas) for i,f in enumerate(CAPACITY_FIELDS)],
        "intended_without_score":[sum(demand(r,i)>0 and rows[str(r)]["realized"]["scores"][i]==0 for r in areas) for i in range(8)],
        "secondary_capacity_rooms":[sum(demand(r,i)==0 and rows[str(r)]["realized"][f]>0 for r in areas) for i,f in enumerate(CAPACITY_FIELDS)],
        "multi_activity_rooms":sum(sum(row["realized"][f]>0 for f in CAPACITY_FIELDS)>1 for row in rows.values()),
        "variety":{"mean_richness":average([float(sum(x>0 for x in v)) for v in full]),
                   "mean_inventory_entropy":average([entropy(v)/log(allowed) for v in full]),
                   "mean_common_inventory_entropy":average([normalized_entropy(v) for v in common]),
                   "full_inventory":pairwise_profiles(full),"common_inventory":pairwise_profiles(common),
                   "full_activity":pairwise_profiles(scores),"common_activity":pairwise_profiles([v[:4] for v in scores]),
                   **arrangement_comparison(room_signatures)},
        "exposure":exposure(floor,record,centrality,placed),
        "journeys":[journeys(floor,record,"cooking","eating"),journeys(floor,record,"reading","writing")],
    }


def across_seed_variation(floors: Mapping[tuple[int,int],FurnishingFloor], records: Mapping[str,Any],
                          measurements: Mapping[str,Any]) -> list[dict[str,Any]]:
    groups: dict[tuple[int,int,str,str],list[str]] = defaultdict(list)
    for key,record in records.items():
        c = record["case"]
        if not c["furnishing_variant"]:
            groups[c["tower_seed"],c["floor"],c["vocabulary"],c["method"]].append(key)
    results = []
    for (seed,level,vocab,method),keys in sorted(groups.items()):
        floor = floors[seed,level]
        capacities = [measurements[k]["capacities"] for k in keys]
        coverage = [measurements[k]["coverage"] for k in keys]
        coverage_mean = average(coverage)
        concentrations = [[measurements[k]["allocation"]["per_activity"][a]["effective_rooms"] for a in ALL_ACTIVITIES] for k in keys]
        all_entries = []
        distinct_sets = []
        dominant = []
        for rid in floor.analysis.rooms:
            entries = []
            activity_sets = set()
            leading_sets = set()
            for key in keys:
                room = records[key]["rooms"][str(rid)]
                items = [restore_item(p) for p in room["placements"]]
                entries.append((relative_geometry(floor,rid),*relative_placements(floor,rid,items)))
                activity_sets.add(tuple(i for i,f in enumerate(CAPACITY_FIELDS) if room["realized"][f]))
                scores = room["realized"]["scores"]
                leading_sets.add(tuple(i for i,x in enumerate(scores) if x==max(scores) and x>0))
            all_entries.append(arrangement_comparison(entries))
            distinct_sets.append(float(len(activity_sets)))
            dominant.append(float(len(leading_sets)))
        results.append({"seed":seed,"floor":level,"vocabulary":vocab,"method":method,"allocations":len(keys),
                        "capacity_ranges":[[min(v[i] for v in capacities),max(v[i] for v in capacities)] for i in range(8)],
                        "coverage_range":[min(coverage),max(coverage)],
                        "coverage_sd":sqrt(average([(v-coverage_mean)**2 for v in coverage])),
                        "empty_room_range":[min(measurements[k]["empty_rooms"] for k in keys),
                                            max(measurements[k]["empty_rooms"] for k in keys)],
                        "concentration_ranges":[[min(v[i] for v in concentrations),max(v[i] for v in concentrations)] for i in range(8)],
                        "full_floor_profile":pairwise_profiles(capacities),"common_floor_profile":pairwise_profiles([v[:4] for v in capacities]),
                        "mean_distinct_supported_activity_sets_per_room":average(distinct_sets),
                        "mean_distinct_leading_scores_per_room":average(dominant),
                        "same_room_arrangements":{name:sum(m[name] for m in all_entries) for name in all_entries[0]}})
    return results
