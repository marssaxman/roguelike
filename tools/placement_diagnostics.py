#!/usr/bin/env python3
"""Untimed search counters, allocation probes and benchmark-only vocabulary scaling."""
from collections import Counter
from dataclasses import asdict
import gc
import os
import hashlib
import json
from pathlib import Path
import random
import resource
import statistics
import sys
from time import perf_counter
import tracemalloc
from unittest.mock import patch
from typing import Any
from placement_experiment import (OUT, read, write, room_run, floor_run, single,
                                  generated, synthetic, vector_for, SEEDS, Architecture)
from furnishing import allocate_activities, room_seed, Kind
from furnishing.geometry import RoomAccess, RejectedPose, Pose
from furnishing.space import RoomSpace
from furnishing import assemblies
from furnishing.connectivity import RoomBits
from generation_seeds import GenerationSeeds
from placement_lab.catalogue import anchors_mask, lottery

def counts() -> None:
    results=[]
    for method in 'AB':
        total: Counter[str]=Counter()
        occupancy: Counter[str]=Counter()
        rejects: Counter[str]=Counter()
        inspect=RoomAccess.inspect;score=RoomSpace.score;component=RoomBits.component;seats=assemblies.potential_seats
        def inspect_hook(state: Any,*a: Any,**kw: Any) -> Any:
            total['inspections']+=1
            band=str(min(9,int(10*len(state.occupied)/len(state.room.tiles))))
            occupancy['attempt_'+band]+=1
            result=inspect(state,*a,**kw)
            if isinstance(result,RejectedPose):
                rejects[result.reason.name]+=1;occupancy['reject_'+band]+=1
            return result
        def score_hook(*a: Any,**kw: Any) -> Any:
            total['complete_scores']+=1
            return score(*a,**kw)
        def component_hook(*a: Any,**kw: Any) -> Any:
            caller=sys._getframe(1).f_code
            module=caller.co_filename.rsplit('/',1)[-1]
            total['components']+=1
            total['component_'+module+':'+caller.co_name]+=1
            return component(*a,**kw)
        def seat_hook(*a: Any,**kw: Any) -> Any:
            total['potential_seat_queries']+=1
            return seats(*a,**kw)
        arches=generated(42)
        seedset=GenerationSeeds(42)
        objects=0;acquisitions=0
        with patch.object(RoomAccess,'inspect',inspect_hook),patch.object(RoomSpace,'score',score_hook),patch.object(RoomBits,'component',component_hook),patch.object(assemblies,'potential_seats',seat_hook):
            for level,arch in arches.items():
                assignments=allocate_activities(arch.floor.analysis,seedset,level)
                floor,raw,_=floor_run(method,arch,assignments,{rid:room_seed(seedset,level,rid) for rid in assignments})
                objects+=len(floor.placements)
                acquisitions+=sum(len(r.placements)-sum(len(g.members)-1 for g in r.assemblies) for r,_,_ in raw)
        results.append({'method':method,'tower':42,'objects':objects,'acquisitions':acquisitions,'counts':dict(total),'occupancy':dict(occupancy),'rejects':dict(rejects)})
    write(OUT/'operation-counts.json',results)

def memory(method: str, shape: str) -> None:
    if shape=='assembly':
        arch=generated(257,(2,))[2];rid=11;seeds=GenerationSeeds(257)
        vector=allocate_activities(arch.floor.analysis,seeds,2)[rid];seed=room_seed(seeds,2,rid)
    else:
        arch=synthetic(shape);rid=1;vector=vector_for(arch,True);seed=509317
    gc.collect()
    rss=int(Path("/proc/self/statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")
    tracemalloc.start()
    room,_,stats=room_run(method,arch,rid,vector,seed)
    gc.collect()
    retained,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
    write(OUT/'memory'/f'{method}-{shape}.json',{'method':method,'shape':shape,'baseline_rss_bytes':rss,
          'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          'traced_retained_bytes':retained,'traced_peak_bytes':peak,'objects':len(room.placements),'counts':dict(stats.counts)})

def sequential_memory(method: str) -> None:
    """Track resident memory after releasing complete-tower result records."""
    rows=[]
    def resident() -> int:
        return int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
    gc.collect()
    baseline=resident()
    for seed in (6,42,109):
        outcome=single(method,seed)
        during=resident()
        del outcome
        gc.collect()
        rows.append({'seed':seed,'rss_after_generation':during,'rss_after_release':resident(),
                     'process_peak_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    write(OUT/'memory'/f'sequential-{method}.json',{'method':method,'baseline_rss_bytes':baseline,'rows':rows})

def vocabulary() -> None:
    # No production enum extension. This is a benchmark-only model: 13
    # active families or N eligible variants with equal total mass, 13
    # independent offering elections, shape/pose equivalence sharing.
    arch=synthetic('rect-21x21')
    bits=RoomBits(arch.floor.analysis.rooms[1].tiles)
    rows=[]
    for n in (13,26,52,104,200):
        for eligible in (False,True):
            for distinct in (False,True):
                shapes=[(i%15+1,i//15+1) if distinct else (i%5+1,(i%13)//5+1) for i in range(n)]
                # Physically equivalent aliases of the 13 original families
                # share the same compiled reverse-index partition.
                if not distinct: shapes=[shapes[i%13] for i in range(n)]
                weights=[1/n if eligible else (1/13 if i<13 else 0.) for i in range(n)]
                observations=[]
                for repeat in range(5):
                    rng=random.Random(731+repeat)
                    t=perf_counter()
                    # Inventory iteration includes inactive records.
                    elections=[]
                    for _ in range(13):
                        positive=[(i,w) for i,w in enumerate(weights) if w>0]
                        elections.append(positive[lottery([w for _,w in positive],rng)][0])
                    inv=perf_counter()-t
                    def compile_keys(keys: list[tuple[int,int]]) -> tuple[float,int,int]:
                        start=perf_counter();cache={};volume=0
                        for w,h in keys:
                            if (w,h) in cache:continue
                            pose=Pose(w,h)
                            anchors=sorted(bits.decode(anchors_mask(bits,pose.offsets)))
                            inverse: dict[tuple[int,int],int]={}
                            for i,p in enumerate(anchors):
                                for cell in pose.footprint(p):
                                    inverse[cell]=inverse.get(cell,0)|(1<<i)
                            cache[w,h]=inverse;volume+=len(anchors)
                        return perf_counter()-start,len(cache),volume
                    eager=compile_keys([shapes[i] for i,w in enumerate(weights) if w>0])
                    lazy=compile_keys([shapes[i] for i in elections])
                    observations.append({'inventory_seconds':inv,'eager_seconds':eager[0],'eager_partitions':eager[1],'eager_candidates':eager[2],
                                         'lazy_seconds':lazy[0],'lazy_partitions':lazy[1],'lazy_candidates':lazy[2],
                                         'elected_types':len(set(elections))})
                rows.append({'registered':n,'eligible':n if eligible else 13,'distinct_shapes':distinct,'repetitions':observations})
    write(OUT/'vocabulary.json',rows)

def verify() -> None:
    reference=read(OUT/'incumbent-fingerprints.json')
    checked=0;rooms=0
    for seed in SEEDS:
        a=read(OUT/'records'/f'A-{seed}-0.json.gz')
        b=read(OUT/'records'/f'B-{seed}-0.json.gz')
        for f,g in zip(a['floors'],b['floors']):
            assert f['level']==g['level'] and f['architecture_hash']==g['architecture_hash']
            signature=hashlib.sha256(json.dumps({str(r['rid']):r['hash'] for r in f['rooms']},sort_keys=True,separators=(',',':')).encode()).hexdigest()
            assert reference[f'{seed}/{f["level"]}']=={'architecture':f['architecture_hash'],'rooms':signature},(seed,f['level'])
            assert [(r['rid'],r['area'],r['seed'],r['intended']) for r in f['rooms']]==[(r['rid'],r['area'],r['seed'],r['intended']) for r in g['rooms']]
            rooms+=len(f['rooms']);checked+=1
    replica=0
    from placement_lab.cases import REPLICATION
    for seed,level in REPLICATION:
        a=read(OUT/'records'/f'A-{seed}-{level}-1.json.gz')['floors'][0]
        b=read(OUT/'records'/f'B-{seed}-{level}-1.json.gz')['floors'][0]
        assert a['architecture_hash']==b['architecture_hash']
        assert [(r['rid'],r['area'],r['seed'],r['intended']) for r in a['rooms']]==[(r['rid'],r['area'],r['seed'],r['intended']) for r in b['rooms']]
        original=read(OUT/'records'/f'A-{seed}-0.json.gz')['floors'][level-1]
        assert [(r['rid'],r['intended']) for r in a['rooms']]==[(r['rid'],r['intended']) for r in original['rooms']]
        assert all(r['seed']!=q['seed'] for r,q in zip(a['rooms'],original['rooms']))
        replica+=len(a['rooms'])
    # Cold reversed generation across the complete independent B corpus.
    reversed_rooms=0
    for seed in SEEDS:
        result=single('B',seed,reverse=True)
        expected=read(OUT/'records'/f'B-{seed}-0.json.gz')
        for f,g in zip(result['floors'],expected['floors']):
            assert f['architecture_hash']==g['architecture_hash']
            assert [(r['rid'],r['hash']) for r in f['rooms']]==[(r['rid'],r['hash']) for r in g['rooms']]
            reversed_rooms+=len(f['rooms'])
    # The incumbent's full-order independence was previously verified on
    # the baseline fingerprints. Repeat one floor directly in this tree.
    result=single('A',42,levels=(8,),reverse=True)
    expected=read(OUT/'records/A-42-0.json.gz')['floors'][7]
    assert [(r['rid'],r['hash']) for r in result['floors'][0]['rooms']]==[(r['rid'],r['hash']) for r in expected['rooms']]
    write(OUT/'verification.json',{'matched_floors':checked,'matched_rooms':rooms,'replication_rooms':replica,'reversed_B_rooms':reversed_rooms,
                                  'incumbent_fingerprints':True,'A_reverse_floor':True})

if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='counts':counts()
    elif cmd=='memory': memory(*sys.argv[2:])
    elif cmd=='sequential-memory':sequential_memory(sys.argv[2])
    elif cmd=='vocabulary':vocabulary()
    elif cmd=='verify':verify()
    else:raise ValueError(cmd)
