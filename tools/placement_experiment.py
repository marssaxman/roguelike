#!/usr/bin/env python3
"""Reproducible headless placement experiment. All result data is reveal-only."""
import argparse
from collections import Counter
from dataclasses import asdict
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from time import perf_counter
from typing import Any
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from furnishing import FurnishedFloor, Kind, allocate_activities, furnish_assigned_room, room_seed, RectSite, occupied_tiles
from furnishing.floor import FurnishedRoom
from furnishing.geometry import size_of, interaction_tiles
from furnishing.activities import assess_activities
from furnishing.use import chair_approachable
from generation_seeds import GenerationSeeds, Stream
from maze.create import tower,TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE
from floor_analysis import analyze_floor
from furnishing import prepare_floor, RoomGraph, analyze_exposure
from placement_lab.engine import furnish
from placement_lab.catalogue import Statistics
from placement_lab.cases import Architecture, generated, synthetic, vector_for, SEEDS, REPLICATION, SYNTHETIC, review_selection
from furnishing_checks import audit, reach
from verify_furnishing import digest, canonical
OUT=ROOT/'experiments/placement-1/reveal'

def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(canonical(data),sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    if path.suffix=='.gz': path.write_bytes(gzip.compress(payload,mtime=0))
    else: path.write_bytes(payload+b'\n')

def read(path: Path) -> Any:
    return json.loads(gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes())

def placement_record(item: Any) -> list[Any]:
    site=item.site
    return [item.offering.id,item.offering.kind.value,size_of(item.offering),site.position,site.working_face,
            [site.pose.width,site.pose.height,site.pose.back] if isinstance(site,RectSite) else None]

def metrics(arch: Architecture, record: FurnishedRoom, elapsed: float, stats: Statistics) -> dict[str,Any]:
    floor=arch.floor; room=floor.analysis.rooms[record.room_id]; placed=record.placements
    evaluation=assess_activities(floor,record.room_id,placed)
    cells={p for item in placed for p in occupied_tiles(item.site)}
    free=room.tiles-cells
    endpoints=(floor.landings|floor.approaches)&room.tiles
    ordinary=reach(min(endpoints),free)
    largest=0; remaining=set(free)
    while remaining:
        component=reach(min(remaining),remaining);largest=max(largest,len(component));remaining-=component
    kinds=Counter(p.offering.kind.value for p in placed)
    sizes=Counter(f'{p.offering.kind.value}/{size_of(p.offering)}' for p in placed)
    adjacency=0; table_slots=[]; imbalance=[]; bedside=[]; contacts=[]
    for item in placed:
        perimeter=item.site.perimeter&room.tiles
        if item.offering.kind is Kind.WORKTABLE:
            table_slots.append(len(perimeter&free)/max(1,len(perimeter)))
            side=[]
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                adjacent={(x+dx,y+dy) for x,y in item.site.occupied}-item.site.occupied
                side.append(len(adjacent&free)/len(adjacent))
            imbalance.append(max(side)-min(side))
        for other in placed:
            if other.offering.id<=item.offering.id: continue
            if perimeter&other.site.occupied:
                adjacency+=1
                contacts.append(sorted((item.offering.kind.value,other.offering.kind.value)))
        if item.offering.kind is Kind.BEDSIDE_STAND:
            beds=[p for p in placed if p.offering.kind is Kind.BED]
            if beds: bedside.append(min(abs(x-u)+abs(y-v) for x,y in item.site.occupied for b in beds for u,v in b.site.occupied))
    # Verify assembly identities and physical membership independently.
    by_id={p.offering.id:p for p in placed}; assembly_seats=[]
    membership: set[int]=set()
    for group in record.assemblies:
        assert len(group.members)>=2 and not membership.intersection(group.members)
        membership.update(group.members)
        surface=by_id[group.members[0]]
        assert surface.offering.kind is (Kind.WORKTABLE if group.kind.value=='dining set' else Kind.DESK)
        chairs=[by_id[i] for i in group.members[1:]]
        assert all(c.offering.kind is Kind.CHAIR and c.site.position in interaction_tiles(surface.site) for c in chairs)
        assembly_seats.append([group.kind.value,len(chairs),sum(chair_approachable(c.site.position,ordinary) for c in chairs)])
    return {'rid':record.room_id,'seed':record.seed,'intended':record.intended,'area':len(room.tiles),
            'bounds':room.size,'degree':room.degree,'wall_frontage':sum(len(r.tiles) for r in room.wall_runs),
            'seconds':elapsed,'objects':len(placed),'acquisitions':len(placed)-sum(len(a.members)-1 for a in record.assemblies),
            'occupied':len(cells),'clear':len(free),'ordinary':len(ordinary),'largest_empty':largest,
            'scores':evaluation.scores,'capacities':evaluation.capacities,'unassociated_chairs':evaluation.unassociated_chairs,
            'missing':sum(x>0 and c==0 for x,c in zip(record.intended,evaluation.capacities)),
            'secondary':sum(x==0 and c>0 for x,c in zip(record.intended,evaluation.capacities)),
            'kinds':dict(kinds),'sizes':dict(sizes),'contacts':contacts,'table_clear':table_slots,'table_imbalance':imbalance,
            'bedside_distance':bedside,'assembly_seats':assembly_seats,'assemblies':[asdict(a) for a in record.assemblies],
            'placements':[placement_record(p) for p in placed],'stop':record.stop_reason,
            'hash':digest([asdict(record),asdict(evaluation)]),'counts':dict(stats.counts),
            'phases':dict(stats.seconds),'rejects':dict(stats.rejects),'occupancy':dict(stats.occupancy)}

def room_run(method: str, arch: Architecture, rid: int, vector: Any, seed: int) -> tuple[FurnishedRoom,float,Statistics]:
    stats=Statistics()
    start=perf_counter()
    if method=='A': result=furnish_assigned_room(arch.floor,rid,vector,seed)
    else: result=furnish(arch.floor,rid,vector,seed,stats)
    return result,perf_counter()-start,stats

def floor_run(method: str, arch: Architecture, assignments: Any, seeds: Any, reverse: bool=False) -> tuple[FurnishedFloor,list[Any],float]:
    start=perf_counter()
    raw=[]
    for rid in sorted(assignments,reverse=reverse):
        result,elapsed,stats=room_run(method,arch,rid,assignments[rid],seeds[rid])
        raw.append((result,elapsed,stats))
    return FurnishedFloor(arch.floor,{r.room_id:r for r,_,_ in raw}),raw,perf_counter()-start

def single(method: str, seed: int, variant: int=0, levels: tuple[int,...]=tuple(range(1,11)), reverse: bool=False) -> dict[str,Any]:
    # Benchmark warmup uses separate synthetic geometry and seed.
    warm=synthetic('rect-5x5')
    room_run(method,warm,1,vector_for(warm,False),314159)
    base_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    t=perf_counter(); seedset=GenerationSeeds(seed)
    base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seedset.rng(Stream.GEOMETRY))
    architecture_seconds=perf_counter()-t
    raw_floors=[]; generation=architecture_seconds
    for level in sorted(levels,reverse=reverse):
        start=perf_counter()
        arch=Architecture(base.levels[level-1],prepare_floor(analyze_floor(base.levels[level-1],exterior_door=base.exterior_door if level==1 else None)))
        analysis_seconds=perf_counter()-start
        start=perf_counter();graph=analyze_exposure(RoomGraph.from_floor(arch.floor.analysis));exposure=perf_counter()-start
        start=perf_counter();assignments=allocate_activities(graph,seedset,level);allocation=perf_counter()-start
        seeds={rid:room_seed(seedset,level,rid,variant=variant) for rid in assignments}
        furnished,raw,local=floor_run(method,arch,assignments,seeds,reverse)
        elapsed=analysis_seconds+exposure+allocation+local
        generation+=elapsed
        raw_floors.append((level,arch,furnished,raw,{'seconds':elapsed,'analysis':analysis_seconds,'exposure':exposure,'allocation':allocation,'local':local}))
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    floors=[]
    for level,arch,furnished,raw,times in raw_floors:
        conn=audit(furnished)
        records=[metrics(arch,r,elapsed,stats) for r,elapsed,stats in raw]
        floors.append({'level':level,**times,'architecture_hash':digest(asdict(arch.floor)),
                       'connectivity':conn,'rooms':sorted(records,key=lambda r:r['rid'])})
    return {'method':method,'tower':seed,'variant':variant,'architecture_seconds':architecture_seconds,'seconds':generation,
            'first_floor_seconds':architecture_seconds+raw_floors[0][4]['seconds'],'baseline_rss_kib':base_rss,'peak_rss_kib':rss,
            'floors':sorted(floors,key=lambda f:f['level'])}

def job(method: str, seed: int, variant: int, levels: tuple[int,...], output: Path) -> None:
    subprocess.run([sys.executable,__file__,'single',method,str(seed),str(variant),','.join(map(str,levels)),str(output)],check=True)

def primary() -> None:
    for i,seed in enumerate(SEEDS):
        for method in ('AB' if i%2==0 else 'BA'):
            path=OUT/'records'/f'{method}-{seed}-0.json.gz'
            job(method,seed,0,tuple(range(1,11)),path)
            print('primary complete',i+1,method,flush=True)
    for i,(seed,level) in enumerate(REPLICATION):
        for method in ('BA' if i%2==0 else 'AB'):
            job(method,seed,1,(level,),OUT/'records'/f'{method}-{seed}-{level}-1.json.gz')

def controlled() -> None:
    records=[]
    for i,name in enumerate(SYNTHETIC):
        arch=synthetic(name)
        # Irregular stress cases use realistic scaled total. Rectangles
        # exercise both fixed and area-scaled demand.
        for scaled in ((False,True) if name.startswith('rect-') else (True,)):
            for method in ('AB' if i%2==0 else 'BA'):
                r,elapsed,stats=room_run(method,arch,1,vector_for(arch,scaled),509317+i)
                audit(FurnishedFloor(arch.floor,{1:r}))
                records.append({'method':method,'shape':name,'scaled':scaled,**metrics(arch,r,elapsed,stats)})
                write(OUT/'synthetic.json.gz',records)
                print('controlled complete',i+1,scaled,method,flush=True)

def calibration() -> None:
    records=[]
    for name in ('rect-5x5','rect-11x11','neck','pillar'):
        arch=synthetic(name)
        for seed in (314159,271828,161803):
            for method in ('A','B'):
                r,elapsed,stats=room_run(method,arch,1,vector_for(arch,False),seed)
                audit(FurnishedFloor(arch.floor,{1:r}))
                records.append({'method':method,'shape':name,**metrics(arch,r,elapsed,stats)})
    write(OUT/'calibration.json.gz',records)

def diagnostic() -> None:
    import cProfile
    records=[]
    for seed,level,rid in ((257,2,11),(42,8,None),(42,1,None)):
        arch=generated(seed,(level,))[level];seeds=GenerationSeeds(seed)
        assignments=allocate_activities(arch.floor.analysis,seeds,level)
        order=[rid] if rid is not None else sorted(assignments)
        for repeat in range(3):
            for method in ('AB' if repeat%2==0 else 'BA'):
                stats=Statistics()
                start=perf_counter()
                for room in order:
                    room_run(method,arch,room,assignments[room],room_seed(seeds,level,room))
                elapsed=perf_counter()-start
                records.append({'method':method,'tower':seed,'floor':level,'room':rid,'repeat':repeat,'seconds':elapsed})
        if rid is not None:
            for method in 'AB':
                prof=cProfile.Profile()
                prof.runcall(room_run,method,arch,rid,assignments[rid],room_seed(seeds,level,rid))
                prof.dump_stats('/tmp/placement-'+method+'-room.prof')
    for method in 'AB':
        profile=cProfile.Profile()
        profile.runcall(single,method,42)
        profile.dump_stats('/tmp/placement-'+method+'-tower.prof')
    write(OUT/'diagnostics.json',records)

def main() -> None:
    cmd=sys.argv[1]
    if cmd=='single':
        method,seed,variant,levels,path=sys.argv[2:]
        write(Path(path),single(method,int(seed),int(variant),tuple(map(int,levels.split(',')))))
    elif cmd=='calibrate': calibration()
    elif cmd=='select': write(OUT/'selection.json',{'rooms':review_selection(),'floors':__import__('placement_lab.cases',fromlist=['FLOOR_REVIEW']).FLOOR_REVIEW,'replication':REPLICATION})
    elif cmd=='primary': primary()
    elif cmd=='synthetic': controlled()
    elif cmd=='diagnostic': diagnostic()
    else: raise ValueError(cmd)

if __name__=='__main__': main()
