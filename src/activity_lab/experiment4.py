"""Matched experiment four, with verified reuse of experiment-three controls."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Any

from activity_lab.allocation import Allocation
from activity_lab.experiment import architecture, canonical, fingerprint, ENGINE_FINGERPRINT, ENVIRONMENT, ExperimentStream
from activity_lab.experiment2 import (ARCHITECTURES, ALLOCATION_SEEDS, Vocabulary, cache_key2, local_seed, local_vector,
    total_demand, worker_init, worker_generate, read_record, write_record, EVALUATOR_FINGERPRINT)
from activity_lab.experiment3 import Case3, REPLICATION, SETTINGS, graph_input, graph_record, rng, plan_case
from activity_lab.planning3 import GraphAnalysis, RoomGraph, Method3, analyze, concentrations, Array
from activity_lab.planning4 import distance_kernel, sequential
from furnishing import ActivityVector
from furnishing.experimental import ExpandedActivityVector

METHODS = ('H','H2','H3','J')
# Architectural selection only. Retain six previous identities and add large secluded and stair chambers.
ROOMS = ((42,8,2),(42,8,5),(42,8,1),(42,8,4),(42,7,4),(6,6,6),(109,3,8),(109,3,29))
PRESENTATION_SEED = 318034
ROOT = Path('experiments/activity-4')
HISTORY = Path('experiments/activity-3/reveal')


@dataclass(frozen=True)
class Case4:
    tower_seed: int
    floor: int
    method: str
    allocation_seed: int
    furnishing_variant: int = 0
    vocabulary: str = 'V2'

    @property
    def base(self) -> Case3:
        return Case3(self.tower_seed,self.floor,Method3.H if self.method=='H3' else Method3(self.method),self.allocation_seed,self.furnishing_variant)

    @property
    def key(self) -> str:
        return f'{self.tower_seed}-{self.floor}-{self.allocation_seed}-{self.furnishing_variant}-V2-{self.method}'


def cases(replica: bool = False) -> list[Case4]:
    return [Case4(s,f,m,seed,int(replica)) for s,f in (REPLICATION if replica else ARCHITECTURES)
            for seed in (ALLOCATION_SEEDS[:2] if replica else ALLOCATION_SEEDS) for m in METHODS]


def case_from(record: dict[str,Any]) -> Case4:
    return Case4(**record['case'])


def plan(graph: RoomGraph, analysis: GraphAnalysis, kernel: Array, case: Case4, *,
         diagnostics: bool = True, saturation: float = 1.) -> tuple[Allocation[int,str],dict[str,Any],dict[str,Any],dict[str,Any]]:
    start = perf_counter()
    if case.method != 'H3':
        allocation,evidence,old = plan_case(graph,analysis,case.base)
        elapsed = perf_counter()-start
        timing = {'planning_seconds':elapsed,'initial_seconds':old.initial_seconds,'optimization_seconds':old.optimization_seconds}
        diag = {}
        if case.method=='H2' and diagnostics:
            totals = total_demand(graph.areas,Vocabulary.V2)
            units = concentrations(totals,rng(case.base,int(ExperimentStream.STICK_BREAKING)))
            observed = sequential(analysis,totals,units,rng(case.base,310),analysis.adjacency)
            assert observed.matrix==allocation.matrix and observed.assignments==old.assignments
            diag = {'order':observed.order,'bonuses':observed.bonuses,'without_affinity':observed.without_affinity}
        return allocation,evidence,timing,diag
    totals = total_demand(graph.areas,Vocabulary.V2)
    units = concentrations(totals,rng(case.base,int(ExperimentStream.STICK_BREAKING)))
    result = sequential(analysis,totals,units,rng(case.base,310),kernel,saturation=saturation,diagnostics=diagnostics)
    quantities = {a:tuple(u.amount for u in units if u.activity==a) for a in totals}
    allocation = Allocation(result.matrix,{a:len(v) for a,v in quantities.items()},quantities)
    evidence = {'concentrations':[asdict(u) for u in units],'assignments':result.assignments,'proposals':0,'accepted':0}
    timing = {'planning_seconds':perf_counter()-start,'initial_seconds':result.seconds,'optimization_seconds':0.}
    diag = {'order':result.order,'bonuses':result.bonuses,'without_affinity':result.without_affinity} if diagnostics else {}
    return allocation,evidence,timing,diag


def source_fingerprints() -> dict[str,str]:
    root = Path(__file__).parent
    return {p:sha256((root/p).read_bytes()).hexdigest() for p in ('planning3.py','experiment3.py','planning4.py','experiment4.py')}


def build(selected: list[Case4], cache: Path, workers: int = 6, reuse: bool = True) -> dict[str,Any]:
    start = perf_counter()
    cache.mkdir(parents=True,exist_ok=True)
    floors = {arch:architecture(*arch).floor for arch in sorted({(c.tower_seed,c.floor) for c in selected})}
    hashes = {arch:fingerprint(f) for arch,f in floors.items()}
    graphs = {arch:graph_input(f.analysis) for arch,f in floors.items()}
    analyses = {arch:analyze(g) for arch,g in graphs.items()}
    kernels = {}; kernel_times = {}
    for arch,a in analyses.items():
        tick = perf_counter(); kernels[arch] = distance_kernel(a); kernel_times[arch] = perf_counter()-tick
    historic = {}
    if reuse:
        for name in ('primary','replication'):
            old = read_record(HISTORY/(name+'.json.gz'))
            if old['engine_fingerprint']!=ENGINE_FINGERPRINT or old['environment']!=ENVIRONMENT or old['settings']!=asdict(SETTINGS):
                raise AssertionError('Historical engine, environment or settings changed')
            historic.update(old['cases'])
    records: dict[str,Any] = {}; timing = {}; diagnostics = {}; work: dict[str,tuple[tuple[int,int],int,ActivityVector|ExpandedActivityVector,int]] = {}
    cached = {}; controls = 0
    for case in selected:
        arch = case.tower_seed,case.floor
        allocation,evidence,seconds,diag = plan(graphs[arch],analyses[arch],kernels[arch],case)
        timing[case.key] = seconds; diagnostics[case.key] = diag
        rooms = {}
        for rid,row in allocation.matrix.items():
            seed = local_seed(case.base.base,rid)
            vector = local_vector(row,Vocabulary.V2)
            identity = cache_key2(hashes[arch],rid,vector,seed)
            work[identity] = (arch,rid,vector,seed)
            rooms[str(rid)] = {'intended':list(vector),'room_seed':seed,'cache_key':identity}
        record = canonical({'case':asdict(case),'totals':total_demand(graphs[arch].areas,Vocabulary.V2),
            'floor_fingerprint':hashes[arch],'rooms':rooms,'draws':allocation.draws,'quantities':allocation.quantities,'plan':evidence})
        if case.key in historic:
            before = historic[case.key]
            assert all(record[k]==before[k] for k in record if k!='rooms')
            for room_id,room in rooms.items():
                saved = before["rooms"][room_id]
                assert all(saved[k]==v for k,v in room.items())
            controls += 1
        records[case.key] = record
    # Reuse any exact historical local input, verified with current cache key.
    for old in historic.values():
        for room in old['rooms'].values():
            key = room['cache_key']
            if key in work:
                cached[key] = {k:room[k] for k in ('placements','realized','occupied','stop','seconds')}
    for key in work.keys()-cached.keys():
        if (cache/(key+'.json')).exists():
            cached[key] = read_record(cache/(key+'.json'))
    pending = {k:v for k,v in work.items() if k not in cached}
    print(f'{len(selected)} cases; {len(pending)} local inputs to generate',flush=True)
    with ProcessPoolExecutor(max_workers=workers,initializer=worker_init,initargs=(floors,)) as pool:
        futures = {pool.submit(worker_generate,*args):key for key,args in pending.items()}
        for future in as_completed(futures):
            key = futures[future]; result = future.result(); write_record(cache/(key+'.json'),result); cached[key]=result
    for key,record in records.items():
        for room in record['rooms'].values():
            room.update(cached[room['cache_key']])
        if key in historic and record!=historic[key]:
            raise AssertionError('Historical control physical evidence differs')
        timing[key]['local_seconds_sum'] = sum(r['seconds'] for r in record['rooms'].values())
        timing[key]['new_local_seconds_sum'] = sum(r['seconds'] for r in record['rooms'].values() if r['cache_key'] in pending)
    return {'cases':records,'diagnostics':diagnostics,'planning_timings':timing,'engine_fingerprint':ENGINE_FINGERPRINT,
            'environment':ENVIRONMENT,'evaluator_fingerprint':EVALUATOR_FINGERPRINT,'source_fingerprints':source_fingerprints(),
            'settings':asdict(SETTINGS),'graphs':{f'{s}-{f}':{**graph_record(g,analyses[s,f]),'kernel_seconds':kernel_times[s,f]} for (s,f),g in graphs.items()},
            'timing':{'wall_seconds':perf_counter()-start,'unique_rooms':len(work),'cached_rooms':len(work)-len(pending),'verified_controls':controls,'workers':workers}}
