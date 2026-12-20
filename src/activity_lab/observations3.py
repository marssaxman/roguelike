"""Independent room-graph and furnished-tile journey observations."""
from collections.abc import Mapping, Sequence
from statistics import mean, median
from typing import Any

from activity_lab.observations import opportunities, walk
from activity_lab.allocation import Allocation
from activity_lab.experiment2 import Case2
from activity_lab.observations2 import measure_case, audit_case, graph_component
from activity_lab.experiment3 import case_from, graph_input, plan_case
from activity_lab.planning3 import GraphAnalysis, RoomGraph, RELATIONSHIPS
from activity_lab.presentation2 import placements
from activity_lab.vocabulary import ALL_ACTIVITIES, CAPACITY_FIELDS
from furnishing import FurnishingFloor, Kind, occupied_tiles
from maze.basemap import Position


def weighted(values: Sequence[float], weights: Sequence[float]) -> float | None:
    total = sum(weights)
    return sum(v*w for v,w in zip(values,weights))/total if total else None


def trace(end: Position, previous: Mapping[Position,Position]) -> list[Position]:
    path = [end]
    while path[-1] in previous:
        path.append(previous[path[-1]])
    return list(reversed(path))


def independent(floor: FurnishingFloor, record: dict[str,Any], graph: RoomGraph, analysis: GraphAnalysis,
                diagnostic: bool = False, *,
                verified_allocation: tuple[Case2,Allocation[int,str]] | None = None) -> dict[str,Any]:
    if verified_allocation is None:
        case = case_from(record)
        allocation,evidence,_ = plan_case(graph,analysis,case)
        from activity_lab.experiment import canonical
        if canonical(evidence)!=record['plan']:
            raise AssertionError('Planning evidence differs on replay')
        local_case = case.base
    else:
        local_case,allocation = verified_allocation
    audit = audit_case(floor,record,case=local_case,allocation=allocation)
    if any(audit[k] for k in ('local_failures','isolated_unoccupied','floor_isolated_unoccupied','floor_missing_endpoints')):
        raise AssertionError('Continuity audit failed')
    # Use the original independent measurements and across-seed comparison.
    centrality = {r:float(analysis.betweenness[i])*len(graph.areas)/max(1,len(graph.areas)-2) for i,r in enumerate(analysis.rooms)}
    metrics = measure_case(floor,record,centrality,audit=audit)
    rows = record['rooms']
    rs = analysis.rooms
    index = {r:i for i,r in enumerate(rs)}
    ex = analysis.exposure.tolist()
    cap = {r:[rows[str(r)]['realized'][f] for f in CAPACITY_FIELDS] for r in rs}
    intent = {r:rows[str(r)]['intended'] for r in rs}
    private = {r for r in rs if cap[r][4] or cap[r][5]}
    bed = {r for r in rs if cap[r][4]}
    tub = {r for r in rs if rows[str(r)]['realized']['accessible_bathtubs']}
    endpoints = {graph.arrival,graph.stair}
    groups = {'arrival':{graph.arrival},'stair':{graph.stair},'endpoints':endpoints,
        'mandatory_transit':{r for r in rs if analysis.stair_probability[index[r]]==1}-endpoints,
        'dead_end':{r for r in rs if len(graph.neighbors[r])==1}-endpoints,
        'optional':{r for r in rs if analysis.stair_probability[index[r]]==0},
        'high_betweenness_junction':{r for r in rs if len(graph.neighbors[r])>=3 and analysis.betweenness[index[r]]>=sorted(analysis.betweenness)[-max(1,len(rs)//4)]}}
    metrics['architecture_exposure'] = {'intended':[weighted(ex,[intent[r][i] for r in rs]) for i in range(8)],
        'realized':[weighted(ex,[cap[r][i] for r in rs]) for i in range(8)],'groups':{
            name:{'room_count':len(ids),'capacities':[sum(cap[r][i] for r in ids) for i in range(8)],
                  'intended':[sum(intent[r][i] for r in ids) for i in range(8)],
                  'rooms_with_capacity':[sum(cap[r][i]>0 for r in ids) for i in range(8)],
                  'tubs':sum(rows[str(r)]['realized']['accessible_bathtubs'] for r in ids)} for name,ids in groups.items()}}
    physical = placements(record)
    clear = floor.walkable-{p for item in physical for p in occupied_tiles(item.site)}
    owner = {p:r for r,room in floor.analysis.rooms.items() for p in room.tiles}
    def sequence(path: Sequence[Position]) -> list[int]:
        result: list[int] = []
        for p in path:
            r = owner.get(p)
            if r is not None and (not result or result[-1]!=r):
                result.append(r)
        return result
    def restricted(excluded: set[int]) -> frozenset[Position]:
        return frozenset(p for p in clear if owner.get(p) not in excluded)
    arrival = floor.analysis.arrival
    distances,previous = walk((arrival,),clear)
    destinations: list[dict[str,Any]] = []
    for r in rs:
        if r==graph.arrival:
            continue
        # Destinations are room interior (upstairs exact landing measured separately).
        possible = floor.analysis.rooms[r].tiles & distances.keys()
        if not possible:
            raise AssertionError('No ordinary arrival path')
        target = min(possible,key=lambda p:(distances[p],p))
        path = trace(target,previous)
        through = set(sequence(path))-{graph.arrival,r}
        avoid_dist,_ = walk((arrival,),restricted(private-{graph.arrival,r}))
        choices = floor.analysis.rooms[r].tiles & avoid_dist.keys()
        alternate = min((avoid_dist[p] for p in choices),default=None)
        destinations.append({'room':r,'steps':distances[target],'private_intermediate':sorted(through&private),
            'bed_intermediate':sorted(through&bed),'tub_intermediate':sorted(through&tub),
            'avoiding_steps':alternate,'detour':alternate-distances[target] if alternate is not None else None,
            'requires_transit': alternate is None})
    stair_target = floor.analysis.destination
    assert stair_target is not None
    stair_path = trace(stair_target,previous)
    stair_seq = sequence(stair_path)
    stair_rooms = set(stair_seq)
    avoid_dist,_ = walk((arrival,),restricted(private-endpoints))
    metrics['interruption'] = {'destinations':destinations,'required':sum(d['requires_transit'] for d in destinations),
        'required_fraction':sum(d['requires_transit'] for d in destinations)/max(1,len(destinations)),
        'shortest_crossings':sum(bool(d['private_intermediate']) for d in destinations),
        'stair':{'rooms':stair_seq,'path':stair_path,'steps':distances[stair_target],'avoiding_steps':avoid_dist.get(stair_target),
            'detour':avoid_dist[stair_target]-distances[stair_target] if stair_target in avoid_dist else None,
            'private_including_endpoints':sorted(stair_rooms&private),'private_intermediate':sorted(stair_rooms&private-endpoints),
            'bed_rooms':sorted(stair_rooms&bed),'tub_rooms':sorted(stair_rooms&tub),
            'private_endpoints':sorted(endpoints&private)}}
    if diagnostic:
        private_objects = [p for p in physical if p.offering.kind in (Kind.BED,Kind.BATHTUB) and p.site.room_id not in endpoints]
        metrics['interruption']['near_private_on_stair'] = [{'room':p.site.room_id,'kind':p.offering.kind.value,
            'minimum_manhattan_tiles':min(abs(x-u)+abs(y-v) for x,y in stair_path for u,v in occupied_tiles(p.site))}
            for p in private_objects if p.site.room_id in stair_rooms]
    # Identify actual usable positions. A double bed supplies two capacity units,
    # with a shared set of standing approaches. Distances select closest opportunity.
    facilities: dict[str,list[tuple[int,frozenset[Position],int]]] = {
        a:[(r,ps,1) for r,_,ps in group] for a,group in opportunities(floor,record,clear).items()}
    for name in ALL_ACTIVITIES[4:]:
        facilities[name] = [(r,frozenset(tuple(p) for p in o['positions']) & clear,o['capacity'])
                            for r in rs for o in rows[str(r)]['realized']['expanded_opportunities'][name]]
    journey_results = []
    for source,dest in RELATIONSHIPS:
        sources,targets = facilities[source],facilities[dest]
        trips: list[dict[str,Any]] = []
        for r,approaches,capacity in sources:
            d,prev = walk(approaches,clear)
            candidates = [(d[p],s,p) for s,ps,_ in targets for p in ps if p in d]
            if not candidates:
                continue
            steps,s,end = min(candidates)
            path = trace(end,prev)
            intermediate = set(sequence(path))-{r,s}
            # Avoid private intervening rooms while retaining the selected destination.
            alternative,_ = walk(approaches,restricted(private-{r,s}))
            alternatives = [alternative[p] for dest_room,ps,_ in targets if dest_room==s for p in ps if p in alternative]
            alt = min(alternatives,default=None)
            trips.append({'source_room':r,'destination_room':s,'capacity':capacity,'steps':steps,
                'graph_steps':int(analysis.distances[index[r],index[s]]),'intervening':sorted(intermediate),
                'private_intervening':sorted(intermediate&private),'bed_intervening':sorted(intermediate&bed),
                'tub_intervening':sorted(intermediate&tub),'avoid_steps':alt,'detour':alt-steps if alt is not None else None})
        journey_results.append({'source':source,'target':dest,'source_capacity':sum(c for _,_,c in sources),
            'target_capacity':sum(c for _,_,c in targets),'missing_source':not sources,'missing_target':not targets,
            'unreachable_capacity':sum(c for _,_,c in sources)-sum(t['capacity'] for t in trips),
            'mean_steps':weighted([t['steps'] for t in trips],[t['capacity'] for t in trips]),
            'mean_graph_steps':weighted([t['graph_steps'] for t in trips],[t['capacity'] for t in trips]),
            'relations':[sum(t['capacity'] for t in trips if (t['graph_steps']==i if i<2 else t['graph_steps']>=2)) for i in range(3)],
            'intrusive_capacity':sum(t['capacity'] for t in trips if t['private_intervening']),
            'unavoidable_capacity':sum(t['capacity'] for t in trips if t['avoid_steps'] is None),'trips':trips})
    metrics['household_journeys'] = journey_results
    # Planned relation distance is a separate descriptive mass-weighted all-pairs measure.
    metrics['planned_relationships'] = [{'source':a,'target':b,'mean_graph_distance':float(sum(
        intent[r][ALL_ACTIVITIES.index(a)]*intent[s][ALL_ACTIVITIES.index(b)]*analysis.distances[index[r],index[s]] for r in rs for s in rs)/
        (record['totals'][a]*record['totals'][b]))} for a,b in RELATIONSHIPS]
    return metrics
