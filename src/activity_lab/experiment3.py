"""Experiment-three matching and cached furnishing, outside the planner."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

from numpy.random import default_rng

from activity_lab.allocation import Allocation
from activity_lab.allocation2 import Method
from activity_lab.experiment import architecture, canonical, fingerprint, json_bytes, ENGINE_FINGERPRINT, ENVIRONMENT, ExperimentStream
from activity_lab.experiment2 import (ARCHITECTURES, ALLOCATION_SEEDS, Case2, Vocabulary, cache_key2,
    local_seed, local_vector, total_demand, worker_init, worker_generate, read_record)
from activity_lab.planning3 import RoomGraph, GraphAnalysis, Method3, Settings, Plan, analyze, concentrations, allocate
from floor_analysis import FloorAnalysis
from furnishing.experimental import ExpandedActivityVector
from furnishing import ActivityVector

REVIEW = ((42,8),(6,6),(109,3))
ROOMS = ((42,8,2),(42,8,5),(42,8,1),(6,6,6),(109,3,8),(109,3,29))
REPLICATION = ((42,8),(109,3))
PRESENTATION_SEED = 318034
SETTINGS = Settings()


@dataclass(frozen=True)
class Case3:
    tower_seed: int
    floor: int
    method: Method3
    allocation_seed: int
    furnishing_variant: int = 0
    vocabulary: str = 'V2'

    @property
    def key(self) -> str:
        return f'{self.tower_seed}-{self.floor}-{self.allocation_seed}-{self.furnishing_variant}-V2-{self.method.value}'

    @property
    def base(self) -> Case2:
        return Case2(self.tower_seed,self.floor,Method.F,Vocabulary.V2,self.allocation_seed,self.furnishing_variant)


def cases(replication: bool = False) -> list[Case3]:
    return [Case3(s,f,m,seed,int(replication)) for s,f in (REPLICATION if replication else ARCHITECTURES)
            for seed in (ALLOCATION_SEEDS[:2] if replication else ALLOCATION_SEEDS) for m in Method3]


def case_from(record: dict[str,Any]) -> Case3:
    c = record['case']
    return Case3(c['tower_seed'],c['floor'],Method3(c['method']),c['allocation_seed'],c['furnishing_variant'])


def graph_input(floor: FloorAnalysis) -> RoomGraph:
    return RoomGraph({r:len(room.tiles) for r,room in sorted(floor.rooms.items())},
                     {r:tuple(sorted({o.neighbor for o in room.openings if o.neighbor is not None})) for r,room in sorted(floor.rooms.items())},
                     floor.arrival_room,floor.destination_room)


def rng(case: Case3, stream: int) -> Any:
    return default_rng([stream,case.floor,case.tower_seed,case.allocation_seed])


def plan_case(graph: RoomGraph, analysis: GraphAnalysis, case: Case3, settings: Settings = SETTINGS) -> tuple[Allocation[int,str],dict[str,Any],Plan]:
    totals = total_demand(graph.areas,Vocabulary.V2)
    units = concentrations(totals,rng(case,int(ExperimentStream.STICK_BREAKING)))
    plan = allocate(analysis,totals,units,case.method,rng(case,310),rng(case,311),settings)
    quantities = {a:tuple(u.amount for u in units if u.activity==a) for a in totals}
    allocation = Allocation(plan.matrix,{a:len(q) for a,q in quantities.items()},quantities)
    evidence = {'concentrations':[asdict(u) for u in units],'assignments':plan.assignments,'traffic':plan.traffic,
                'proposals':plan.proposals,'accepted':plan.accepted}
    return allocation,evidence,plan


def graph_record(graph: RoomGraph, analysis: GraphAnalysis) -> dict[str,Any]:
    return {'graph':asdict(graph),'room_order':analysis.rooms,'exposure':analysis.exposure.tolist(),
            'betweenness':analysis.betweenness.tolist(),'stair_probability':analysis.stair_probability.tolist(),
            'distances':analysis.distances.tolist(),'degree':analysis.adjacency.sum(axis=1).tolist(),
            'depth':analysis.distances[analysis.rooms.index(graph.arrival)].tolist(),'seconds':analysis.seconds}


def build_records(selected: list[Case3], cache: Path, workers: int = 6, reuse: bool = True) -> dict[str,Any]:
    start = perf_counter()
    cache.mkdir(parents=True,exist_ok=True)
    floors = {arch:architecture(*arch).floor for arch in sorted({(c.tower_seed,c.floor) for c in selected})}
    hashes = {arch:fingerprint(f) for arch,f in floors.items()}
    graphs = {arch:graph_input(f.analysis) for arch,f in floors.items()}
    analyses = {arch:analyze(g) for arch,g in graphs.items()}
    work: dict[str,tuple[tuple[int,int],int,ActivityVector | ExpandedActivityVector,int]] = {}
    records: dict[str,Any] = {}
    timings = {}
    for case in selected:
        arch = case.tower_seed,case.floor
        graph = graphs[arch]
        planning_start = perf_counter()
        allocation,evidence,plan = plan_case(graph,analyses[arch],case)
        planning_elapsed = perf_counter()-planning_start
        timings[case.key] = {k:getattr(plan,k) for k in ('initial_seconds','optimization_seconds','traffic_seconds','proposals','accepted')}
        timings[case.key]['planning_seconds'] = planning_elapsed
        rooms = {}
        for rid,row in allocation.matrix.items():
            seed = local_seed(case.base,rid)
            vector = local_vector(row,Vocabulary.V2)
            identity = cache_key2(hashes[arch],rid,vector,seed)
            work[identity] = (arch,rid,vector,seed)
            rooms[str(rid)] = {'intended':list(vector),'room_seed':seed,'cache_key':identity}
        records[case.key] = {'case':canonical(asdict(case)), 'totals':total_demand(graph.areas,Vocabulary.V2),
            'floor_fingerprint':hashes[arch],'rooms':rooms,'draws':allocation.draws,'quantities':allocation.quantities,'plan':evidence}
    cached = {}
    if reuse:
        # The previous immutable record is an additional cache source; all keys
        # encode engine, evaluator, exact geometry, vector, local seed and environment.
        root = Path('experiments/activity-2/reveal')
        for file in ('primary.json.gz','replication.json.gz'):
            for record in read_record(root/file)['cases'].values():
                for room in record['rooms'].values():
                    if room['cache_key'] in work:
                        cached[room['cache_key']] = {k:room[k] for k in ('placements','realized','occupied','stop','seconds')}
    for identity in work.keys()-cached.keys():
        path = cache/(identity+'.json')
        if path.exists():
            cached[identity] = read_record(path)
    pending = {k:v for k,v in work.items() if k not in cached}
    print(f'{len(selected)} floors; {len(work)} distinct room inputs; {len(cached)} cached',flush=True)
    with ProcessPoolExecutor(max_workers=workers,initializer=worker_init,initargs=(floors,)) as pool:
        futures = {pool.submit(worker_generate,*args):key for key,args in pending.items()}
        for i,future in enumerate(as_completed(futures),1):
            identity = futures[future]
            result = future.result()
            temporary = cache/(identity+'.tmp')
            temporary.write_bytes(json_bytes(result))
            temporary.replace(cache/(identity+'.json'))
            cached[identity] = result
            if i%100==0 or i==len(pending):
                print(f'Completed {i}/{len(pending)} inputs; {perf_counter()-start:.1f}s',flush=True)
    for key,record in records.items():
        for room in record['rooms'].values():
            room.update(cached[room['cache_key']])
        timings[key]['local_seconds_sum'] = sum(r['seconds'] for r in record['rooms'].values())
    return {'engine_fingerprint':ENGINE_FINGERPRINT,'environment':ENVIRONMENT,'settings':asdict(SETTINGS),
            'graphs':{f'{s}-{f}':graph_record(g,analyses[s,f]) for (s,f),g in graphs.items()},'cases':records,
            'planning_timings':timings,'timing':{'wall_seconds':perf_counter()-start,'unique_rooms':len(work),
            'cached_rooms':len(work)-len(pending),'workers':workers}}
