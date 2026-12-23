"""Headless deterministic production tower benchmark (migration adapter external)."""
from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from enum import Enum
from hashlib import sha256
import argparse
import cProfile
import gc
import gzip
import json
import os
from pathlib import Path
import platform
import resource
import sys
from time import perf_counter
from typing import Any

for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[variable]='1'

# The migration driver adds the explicitly selected source before importing.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import numpy as np
from floor_analysis import analyze_floor
from furnishing.assessment import assess_room
from furnishing import (AllocationDraw, FurnishedFloor, FurnishedRoom, FurnishingFloor, RoomGraph,
                        allocate_activities, analyze_exposure, furnish_assigned_room,
                        occupied_tiles, prepare_floor, room_seed)
from furnishing.activities import ActivityVector
from furnishing_checks import audit, reach
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import Builder
from maze.create import TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,tower

SAMPLE=(6,42,109,17,53,83,131,257,701,20261220)
RoomGenerator=Callable[[FurnishingFloor,int,ActivityVector,int],FurnishedRoom]

def canonical(value: Any) -> Any:
    if isinstance(value,Enum):return value.value
    if is_dataclass(value) and not isinstance(value,type):return canonical(asdict(value))
    if isinstance(value,np.ndarray):return canonical(value.tolist())
    if isinstance(value,np.generic):return canonical(value.item())
    if isinstance(value,dict):return {str(k):canonical(v) for k,v in value.items()}
    if isinstance(value,(set,frozenset)):return [canonical(x) for x in sorted(value)]
    if isinstance(value,(tuple,list)):return [canonical(x) for x in value]
    return value

def digest(value: Any) -> str:
    return sha256(json.dumps(canonical(value),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def resident_kib() -> int:
    return int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')//1024

def warm_up(generate: RoomGenerator) -> None:
    seeds=GenerationSeeds(42)
    base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
    floor=prepare_floor(analyze_floor(base.levels[7]))
    for rid,vector in allocate_activities(floor.analysis,seeds,8).items():
        generate(floor,rid,vector,room_seed(seeds,8,rid))

def one_tower(seed: int,generate: RoomGenerator=furnish_assigned_room, *,
              reverse: bool=False, verify: bool=True, full_records: bool=False) -> dict[str,Any]:
    """Time generation only. Independent verification and data capture follow."""
    start=perf_counter()
    seeds=GenerationSeeds(seed)
    base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
    architecture_seconds=perf_counter()-start
    raw=[]
    floor_times: list[dict[str,Any]] = []
    order=list(enumerate(base.levels,1))
    if reverse:order.reverse()
    for level,basemap in order:
        begin=perf_counter()
        floor=prepare_floor(analyze_floor(basemap,exterior_door=base.exterior_door if level==1 else None))
        analysis_seconds=perf_counter()-begin
        t=perf_counter();graph=analyze_exposure(RoomGraph.from_floor(floor.analysis));exposure_seconds=perf_counter()-t
        t=perf_counter();assignments=allocate_activities(graph,seeds,level);allocation_seconds=perf_counter()-t
        rooms={};room_times=[]
        for rid in sorted(assignments,reverse=reverse):
            t=perf_counter()
            room=generate(floor,rid,assignments[rid],room_seed(seeds,level,rid))
            elapsed=perf_counter()-t
            rooms[rid]=room
            room_times.append({'id':rid,'seconds':elapsed,'area':len(floor.analysis.rooms[rid].tiles),'objects':len(room.placements)})
        furnished=FurnishedFloor(floor,dict(sorted(rooms.items())))
        floor_times.append({'level':level,'seconds':perf_counter()-begin,'analysis':analysis_seconds,
                            'exposure':exposure_seconds,'allocation':allocation_seconds,
                            'local':sum(r['seconds'] for r in room_times),'rooms':room_times})
        raw.append((level,furnished,graph,assignments))
    elapsed=perf_counter()-start
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss=resident_kib()
    results=[]
    if verify:
        for (level,furnished,graph,assignments),times in zip(raw,floor_times):
            floor=furnished.architecture
            mechanical,ordinary=audit(furnished)
            draws: list[AllocationDraw] = []
            assert allocate_activities(graph,seeds,level,observer=draws.append)==assignments
            records={}
            capacity=[0]*8
            occupied=0;objects=0;vacant=0;inaccessible=0;reachable=0;interior=0
            for rid,record in furnished.rooms.items():
                geometry=floor.analysis.rooms[rid]
                cells={p for item in record.placements for p in occupied_tiles(item.site)}
                clear=geometry.tiles-cells
                endpoints=(floor.landings|floor.approaches)&geometry.tiles
                ordinary_reached=reach(min(endpoints),clear)
                interior+=len(geometry.tiles);occupied+=len(cells);objects+=len(record.placements);vacant+=not cells
                reachable+=len(ordinary_reached);inaccessible+=len(clear-ordinary_reached)
                realized=assess_room(furnished, rid)
                for i,v in enumerate(realized.capacities):capacity[i]+=v
                row={'room':record,'realized':realized}
                records[str(rid)]={'hash':digest(row)}
                if full_records:records[str(rid)]['result']=canonical(row)
            times.update({'architecture_hash':digest(floor),'graph_hash':digest(graph),'allocation_hash':digest((assignments,draws)),
                          'room_records':records,'objects':objects,'occupied':occupied,'vacant':vacant,'interior':interior,
                          'reachable':reachable,'inaccessible':inaccessible,'capacity':capacity,
                          'floor_mechanical':mechanical,'floor_ordinary':ordinary})
            results.append(times)
    else:results=floor_times
    return {'seed':seed,'seconds':elapsed,'architecture':architecture_seconds,'first_floor':architecture_seconds+next(f['seconds'] for f in floor_times if f['level']==1),
            'rss_kib':rss,'peak_rss_kib':peak,'floors':sorted(results,key=lambda f:f['level'])}

def run(generate: RoomGenerator, seeds: list[int], *, reverse: bool=False, full_records: bool=False,
        verify: bool=True) -> dict[str,Any]:
    warm_up(generate)
    baseline=resident_kib()
    results=[]
    for seed in seeds:
        results.append(one_tower(seed,generate,reverse=reverse,verify=verify,full_records=full_records))
        gc.collect()
        results[-1]['rss_after_release_kib']=resident_kib()
    return {'python':platform.python_version(),'numpy':np.__version__,'baseline_rss_kib':baseline,'towers':results}

def write(path: Path,data: Any) -> None:
    payload=json.dumps(canonical(data),separators=(',',':'),sort_keys=True,allow_nan=False).encode()
    path.write_bytes(gzip.compress(payload,mtime=0) if path.suffix=='.gz' else payload+b'\n')

def probe_rooms() -> list[tuple[str, FurnishingFloor, int, ActivityVector, int]]:
    """Fixed-demand controls plus the natural dense assembly workload."""
    probes: list[tuple[str, FurnishingFloor, int, ActivityVector, int]] = []
    for name, width, height in [('tiny',3,3),('typical',7,7),('large',11,11),
                                 ('21x21',21,21),('irregular',11,11),('neck',11,7)]:
        cells = {(x,y) for x in range(1,width+1) for y in range(1,height+1)
                 if (name != 'irregular' or x <= 5 or y >= 7)
                 and (name != 'neck' or x != 6 or y == 4)}
        builder = Builder((width+2,height+2))
        for x,y in sorted(cells):
            builder.place_floor(x,y,1)
        boundary = {(x+dx,y+dy) for x,y in cells for dx,dy in
                    ((1,0),(-1,0),(0,1),(0,-1))} - cells
        for x,y in sorted(boundary):
            builder.place_pillar(x,y)
        base = builder.build()
        base.entry, base.exit = (1,1),(width,height)
        floor = prepare_floor(analyze_floor(base))
        probes.append((name,floor,1,(.5,1.,.5,.5,.5,.3,.5,.3),128))
    seeds = GenerationSeeds(257)
    architecture = tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
    floor = prepare_floor(analyze_floor(architecture.levels[1]))
    vector = allocate_activities(floor.analysis,seeds,2)[11]
    probes.append(('dense-257-2-11',floor,11,vector,room_seed(seeds,2,11)))
    return probes


def scaling(generate: RoomGenerator, repetitions: int = 3) -> list[dict[str,Any]]:
    warm_up(generate)
    results = []
    for name,floor,rid,vector,seed in probe_rooms():
        times = []
        for _ in range(repetitions):
            start = perf_counter()
            record = generate(floor,rid,vector,seed)
            times.append(perf_counter()-start)
        cells = {p for item in record.placements for p in occupied_tiles(item.site)}
        clear = floor.analysis.rooms[rid].tiles-cells
        assert reach(min((floor.landings|floor.approaches)&clear),clear)==clear
        results.append({'name':name,'area':len(floor.analysis.rooms[rid].tiles),'seed':seed,
                        'intended':vector,'seconds':times,'objects':len(record.placements),
                        'occupied':len(cells),'hash':digest(record)})
    return results


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds',type=int,nargs='+',default=list(SAMPLE))
    parser.add_argument('--output',type=Path,default=Path('/tmp/furnishing-benchmark.json'))
    parser.add_argument('--reverse-order',action='store_true')
    parser.add_argument('--full-records',action='store_true')
    parser.add_argument('--timing-only',action='store_true',help='Skip independent audit and fingerprint capture')
    parser.add_argument('--profile-tower',type=int)
    parser.add_argument('--profile-room',action='store_true')
    parser.add_argument('--scaling',action='store_true')
    parser.add_argument('--repetitions',type=int,default=1)
    args=parser.parse_args()
    if args.scaling:
        write(args.output, scaling(furnish_assigned_room, args.repetitions))
    elif args.profile_room:
        _,floor,rid,vector,seed = probe_rooms()[-1]
        profile = cProfile.Profile()
        profile.runcall(furnish_assigned_room,floor,rid,vector,seed)
        profile.dump_stats(str(args.output))
    elif args.profile_tower is not None:
        profile=cProfile.Profile()
        profile.runcall(one_tower,args.profile_tower,verify=False)
        profile.dump_stats(str(args.output))
    else:
        write(args.output,run(furnish_assigned_room,args.seeds * args.repetitions,reverse=args.reverse_order,full_records=args.full_records,verify=not args.timing_only))

if __name__=='__main__':main()
