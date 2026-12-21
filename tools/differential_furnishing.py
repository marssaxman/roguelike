#!/usr/bin/env python3
"""Capture deterministic candidate evidence or benchmark matched local workloads.

Use --source with the src directory of a preserved, executable checkout.
Reference and current runs are separate processes. All generated evidence is
written outside the repository when given an external --output path.
"""
import argparse
from collections import Counter
from collections.abc import Mapping, Set
from dataclasses import fields, is_dataclass
from enum import Enum
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
from time import perf_counter
from typing import Any
from unittest.mock import patch

os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'


def canonical(value: Any) -> Any:
    if isinstance(value,Enum): return (type(value).__name__,value.value)
    if is_dataclass(value) and not isinstance(value,type):
        return (type(value).__name__,tuple((f.name,canonical(getattr(value,f.name))) for f in fields(value)))
    if isinstance(value,Mapping):
        return tuple(sorted(((canonical(k),canonical(v)) for k,v in value.items()),key=lambda pair:repr(pair[0])))
    if isinstance(value,Set): return tuple(sorted((canonical(v) for v in value),key=repr))
    if isinstance(value,(tuple,list)): return tuple(canonical(v) for v in value)
    return value


def digest(value: Any) -> str:
    return sha256(repr(canonical(value)).encode()).hexdigest()


def generate_workloads(source: Path, output: Path, *, mode: str, repetitions: int, reverse: bool = False) -> None:
    sys.path.insert(0,str(source.resolve()))
    import furnishing
    from furnishing import (furnish_assigned_room, furnish_floor, prepare_floor,
                            allocate_activities, room_seed)
    from floor_analysis import analyze_floor
    from generation_seeds import GenerationSeeds, Stream
    from maze.create import tower, TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE
    from tower_lab_model import Settings, prepare_geometry
    assert Path(furnishing.__file__).resolve().is_relative_to(source.resolve()), furnishing.__file__
    data: dict[str,Any] = {'workloads':{},'events':{},'counts':{}}
    def architectural(seed: int, level: int) -> Any:
        base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,GenerationSeeds(seed).rng(Stream.GEOMETRY))
        return prepare_floor(analyze_floor(base.levels[level-1],exterior_door=base.exterior_door if level==1 else None))
    # Same warm-up as the complete tower benchmarks.
    furnish_floor(architectural(42,8),GenerationSeeds(42),8)
    cases = [(257,2,11),(42,8,None),(42,1,None)]
    if mode=='trace':
        # Additional irregular and constrained original local scenarios.
        scenarios=[('l-shaped',(0.,0.,1.,.8,1.,.6,.3,.2),29),
                   ('narrow',(0.,1.,0.,0.,0.,0.,0.,0.),29),
                   ('three-endpoints',(.4,.5,.4,.3,.7,.6,.5,.4),47)]
    else:
        scenarios=[]
    for seed,level,rid in cases:
        floor=architectural(seed,level); seeds=GenerationSeeds(seed)
        intended=allocate_activities(floor.analysis,seeds,level)
        key=f'{seed}/{level}'+(f'/{rid}' if rid is not None else '')
        if mode=='bench':
            times=[];signatures=[]
            for _ in range(repetitions):
                start=perf_counter()
                result: Any
                if rid is None:
                    result=furnish_floor(floor,seeds,level)
                else:
                    result=furnish_assigned_room(floor,rid,intended[rid],room_seed(seeds,level,rid))
                times.append(perf_counter()-start);signatures.append(digest(result))
            assert len(set(signatures))==1
            data['workloads'][key]={'seconds':times,'hash':signatures[0]}
        else:
            for room_id in ([rid] if rid is not None else sorted(intended,reverse=reverse)):
                trace_room(floor,room_id,intended[room_id],room_seed(seeds,level,room_id),
                           f'{seed}/{level}/{room_id}',data)
        print(f'{mode}: {key}',flush=True)

    if mode=='trace':
        for scenario,vector,seed in scenarios:
            floor=prepare_geometry(Settings(scenario=scenario)).floor
            trace_room(floor,1,vector,seed,f'scenario/{scenario}',data)
    data['peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    output.write_text(json.dumps(data,separators=(',',':')))


def trace_room(floor: Any, rid: int, intended: Any, seed: int, key: str, data: dict[str,Any]) -> None:
    from furnishing import furnish_room, furnish_assigned_room, InventorySettings
    from furnishing.floor import physical_placement, FurnitureAssembly
    from furnishing.activities import assess_activities
    from furnishing.assemblies import AssemblyKind
    from furnishing import assemblies, geometry, placement, space
    events: list[tuple[str,str]]=[]
    counts: Counter[str]=Counter(); affected_counts: Counter[int]=Counter()
    def event(name: str, obj: Any) -> None:
        events.append((name,digest(obj)));counts[name]+=1
    inspect=geometry.RoomAccess.inspect; score=space.RoomSpace.score
    evaluate=placement.evaluate_poses; assembly_evaluate=assemblies.evaluate_assembly_poses
    selector=placement._select; summary=placement.size_summary; potential=assemblies.potential_seats
    def inspect_trace(state: Any,kind: Any,anchor: Any,pose: Any) -> Any:
        result=inspect(state,kind,anchor,pose)
        event('inspect',(kind,anchor,pose,result,state.candidate_reached))
        return result
    def score_trace(context: Any,item: Any,reached: Any) -> Any:
        result=score(context,item,reached)
        event('space',(item,result))
        counts['prior_objects']+=len(context.items)
        affected=len(context.affected_indices(item,reached)) if hasattr(context,'affected_indices') else len(context.items)
        counts['recomputed']+=affected; affected_counts[affected]+=1
        return result
    def evaluate_trace(*args: Any,**kwargs: Any) -> Any:
        candidates=evaluate(*args,**kwargs)
        event('candidate_weights',[(c,c.weight) for c in candidates])
        return candidates
    def assembly_trace(*args: Any,**kwargs: Any) -> Any:
        candidates=assembly_evaluate(*args,**kwargs)
        event('assembly_weights',[(c,c.weight) for c in candidates])
        return candidates
    def select_trace(candidates: Any,draw: Any) -> Any:
        result=selector(candidates,draw)
        event('selection',(draw,tuple(c.weight for c in candidates),result))
        return result
    def summary_trace(*args: Any,**kwargs: Any) -> Any:
        result=summary(*args,**kwargs); event('size_summary',result);return result
    def potential_trace(*args: Any,**kwargs: Any) -> Any:
        result=potential(*args,**kwargs);event('potential_seats',result);return result
    acquired=[]
    def observe(choice: Any) -> None:
        event('inventory',choice)
        if isinstance(choice.selected,AssemblyKind):
            acquired.append(FurnitureAssembly(choice.selected,tuple(p.offering.id for p in choice.members)))
    def observe_placement(decision: Any,candidates: Any,rejected: Any) -> None:
        event('observed',(decision,tuple((c,c.weight) for c in candidates),rejected))
    with patch.object(geometry.RoomAccess,'inspect',inspect_trace), patch.object(space.RoomSpace,'score',score_trace), \
         patch.object(placement,'evaluate_poses',evaluate_trace),patch.object(assemblies,'evaluate_poses',evaluate_trace), \
         patch.object(assemblies,'evaluate_assembly_poses',assembly_trace),patch.object(placement,'_select',select_trace),patch.object(assemblies,'_select',select_trace), \
         patch.object(placement,'size_summary',summary_trace),patch.object(assemblies,'size_summary',summary_trace), \
         patch.object(assemblies,'potential_seats',potential_trace):
        layout,terminal=furnish_room(floor,rid,InventorySettings(intended,seed),observer=observe,placement_observer=observe_placement)
    placed=tuple(map(physical_placement,layout.placements)); result=furnish_assigned_room(floor,rid,intended,seed)
    assert placed==result.placements and tuple(acquired)==result.assemblies and terminal.reason==result.stop_reason,key
    data['events'][key]=events
    data['counts'][key]={**counts,'affected_distribution':dict(affected_counts)}
    data['workloads'][key]={'hash':digest((result,assess_activities(floor,rid,placed))),'placements':len(placed)}


def compare(reference: Path,current: Path) -> None:
    before=json.loads(reference.read_text());after=json.loads(current.read_text())
    if 'towers' in before:
        assert [x['seed'] for x in before['towers']]==[x['seed'] for x in after['towers']]
        rooms=0
        for a,b in zip(before['towers'],after['towers']):
            assert [floor['floor'] for floor in a['floors']]==[floor['floor'] for floor in b['floors']], (a['seed'],'floor order')
            for x,y in zip(a['floors'],b['floors']):
                assert x['architecture_hash']==y['architecture_hash'],(a['seed'],x['floor'],'architecture')
                assert x['room_hashes'].keys()==y['room_hashes'].keys()
                for rid,h in x['room_hashes'].items():
                    assert h==y['room_hashes'][rid],(a['seed'],x['floor'],rid,'physical/affordances')
                    rooms+=1
        print(f'Complete tower equivalence: {len(before["towers"])} towers, {rooms} rooms exact.')
    else:
        assert before['events'].keys()==after['events'].keys()
        assert before['workloads'].keys()==after['workloads'].keys()
        counts: Counter[str]=Counter()
        for key,events in before['events'].items():
            new=after['events'][key]
            for index,(a,b) in enumerate(zip(events,new)):
                assert a==b,(key,index,a,b)
                counts[a[0]]+=1
            assert len(events)==len(new),(key,len(events),len(new))
        for key,record in before['workloads'].items():
            assert record['hash']==after['workloads'][key]['hash'],key
        print(f'Equivalence: {len(before["workloads"])} workloads; {dict(counts)}')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[1]/'src')
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--mode',choices=('trace','bench'),default='trace');parser.add_argument('--repetitions',type=int,default=3)
    parser.add_argument('--compare',type=Path);parser.add_argument('--reverse',action='store_true')
    args=parser.parse_args()
    if args.compare: compare(args.compare,args.output)
    else: generate_workloads(args.source,args.output,mode=args.mode,repetitions=args.repetitions,reverse=args.reverse)
