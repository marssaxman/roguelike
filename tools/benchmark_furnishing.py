#!/usr/bin/env python3
"""Single-process, headless production furnishing benchmark and profiling."""
import argparse
import cProfile
from collections import Counter
from collections.abc import Callable
import json
import os
from pathlib import Path
import platform
import resource
import sys
from time import perf_counter
from typing import Any

# Ensure the small NumPy graph operations use a single numerical thread.
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

import numpy as np
from floor_analysis import analyze_floor
from furnishing import (FurnishedFloor, RoomGraph, allocate_activities, analyze_exposure,
                        furnish_assigned_room, furnish_floor, occupied_tiles, prepare_floor, room_seed)
from furnishing_checks import audit
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import Position
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower

SAMPLE = (6,42,109,17,53,83,131,257,701,20261220)


def one_tower(seed: int, *, assess: bool = False, check: bool = True, report: bool = True, fingerprint: bool = False, reverse_order: bool = False) -> dict[str,Any]:
    start = perf_counter(); seeds = GenerationSeeds(seed)
    base = tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
    architecture_seconds = perf_counter()-start
    floors = []; results: list[dict[str,Any]] = []; room_times = []
    floor_order = list(enumerate(base.levels,1))
    if reverse_order:
        floor_order.reverse()
    for level,basemap in floor_order:
        begin = perf_counter()
        analysis = analyze_floor(basemap,exterior_door=base.exterior_door if level==1 else None)
        floor = prepare_floor(analysis)
        architectural_analysis_seconds = perf_counter()-begin
        t=perf_counter(); graph = analyze_exposure(RoomGraph.from_floor(analysis)); exposure_seconds=perf_counter()-t
        t=perf_counter(); assignments=allocate_activities(graph,seeds,level); allocation_seconds=perf_counter()-t
        search = construction = 0.
        rooms = {}
        def time_room(local: float, physical: float) -> None:
            nonlocal search,construction
            search+=local;construction+=physical
        room_order = sorted(assignments,reverse=True) if reverse_order else list(assignments)
        for rid in room_order:
            vector = assignments[rid]
            previous_search,previous_construction=search,construction
            local_seed=room_seed(seeds,level,rid)
            rooms[rid]=furnish_assigned_room(floor,rid,vector,local_seed,timing=time_room)
            room_times.append({'floor':level,'id':rid,'area':len(analysis.rooms[rid].tiles),'seed':local_seed,
                               'intended':vector,'furnishing_seconds':search-previous_search,
                               'record_seconds':construction-previous_construction,'objects':len(rooms[rid].placements)})
        t=perf_counter(); furnished=FurnishedFloor(floor,dict(sorted(rooms.items())) if reverse_order else rooms);construction+=perf_counter()-t
        floors.append(furnished)
        results.append({'floor':level,'seconds':perf_counter()-begin,'analysis':architectural_analysis_seconds,
                        'exposure':exposure_seconds,'allocation':allocation_seconds,'local':search,'record':construction,
                        'rooms':len(rooms),'tiles':sum(len(r.tiles) for r in analysis.rooms.values())})
        if report:
            print(f'  seed {seed}, floor {level}: {results[-1]["seconds"]:.2f}s ({len(rooms)} rooms)',flush=True)
    elapsed = perf_counter()-start
    if reverse_order:
        floors.reverse()
        results.reverse()
    # These independent checks and optional final evaluations are outside generation timing.
    evaluation_seconds=0.;audit_seconds=0.
    evaluated = []
    if assess or fingerprint:
        t=perf_counter()
        for floor_record in floors:
            evaluated.append({rid:floor_record.assess_room(rid) for rid in floor_record.rooms})
        evaluation_seconds=perf_counter()-t
    if check:
        t=perf_counter()
        for floor_record in floors:audit(floor_record)
        audit_seconds=perf_counter()-t
    for floor_record,stats in zip(floors,results):
        items=floor_record.placements
        stats.update({'objects':len(items),'occupied':sum(len(occupied_tiles(p.site)) for p in items),
                      'empty':sum(not r.placements for r in floor_record.rooms.values())})
    if fingerprint:
        from dataclasses import asdict
        from verify_furnishing import digest
        for index, (floor_record, stats) in enumerate(zip(floors,results)):
            stats['architecture_hash'] = digest(asdict(floor_record.architecture))
            stats['room_hashes'] = {str(rid):digest([asdict(room),asdict(evaluated[index][rid])])
                                    for rid,room in floor_record.rooms.items()}
    data={'seed':seed,'generation_seconds':elapsed,'architecture_seconds':architecture_seconds,'assessment_seconds':evaluation_seconds,
          'audit_seconds':audit_seconds,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          'floors':results,'rooms':room_times}
    if report:print(f'Tower {seed}: {elapsed:.2f}s generation; evaluation {evaluation_seconds:.2f}s; audit {audit_seconds:.2f}s',flush=True)
    return data


def warm_up() -> None:
    seeds=GenerationSeeds(42);base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
    furnish_floor(analyze_floor(base.levels[7]),seeds,8)


def profile_room(record: dict[str,Any], tower_seed: int, path: Path) -> None:
    seeds=GenerationSeeds(tower_seed);level=record['floor'];base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
    floor=prepare_floor(analyze_floor(base.levels[level-1],exterior_door=base.exterior_door if level==1 else None))
    profiler=cProfile.Profile();profiler.enable()
    furnish_assigned_room(floor,record['id'],tuple(record['intended']),record['seed'])
    profiler.disable();profiler.dump_stats(str(path))


def largest_room(path: Path) -> tuple[int,dict[str,Any]]:
    sample=json.loads(path.read_text())['towers']
    return max(((t['seed'],r) for t in sample for r in t['rooms']),key=lambda x:x[1]['furnishing_seconds'])


def count_flood_inputs(record: dict[str,Any], tower_seed: int) -> dict[str,Any]:
    """Measure exact repeated flood inputs in one room without caching results."""
    from unittest.mock import patch
    from furnishing.model import _walk
    seeds=GenerationSeeds(tower_seed);level=record['floor']
    base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
    floor=prepare_floor(analyze_floor(base.levels[level-1],exterior_door=base.exterior_door if level==1 else None))
    seen: set[tuple[Position,frozenset[Position]]] = set()
    calls: Counter[str] = Counter(); repeated: Counter[str] = Counter()
    def instrument(name: str) -> Callable[[Position,frozenset[Position]],tuple[dict[Position,int],dict[Position,Position]]]:
        def walk(start: Position, clear: frozenset[Position]) -> tuple[dict[Position,int],dict[Position,Position]]:
            key=start,frozenset(clear)
            calls[name]+=1
            if key in seen: repeated[name]+=1
            else: seen.add(key)
            return _walk(start,clear)
        return walk
    with patch('furnishing.geometry._walk',instrument('mechanical')), patch('furnishing.circulation._walk',instrument('ordinary')):
        furnish_assigned_room(floor,record['id'],tuple(record['intended']),record['seed'])
    return {'tower_seed':tower_seed,'room':record,'calls':dict(calls),'repeated':dict(repeated),'distinct_inputs':len(seen)}


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds',type=int,nargs='+',default=list(SAMPLE));parser.add_argument('--assess',action='store_true')
    parser.add_argument('--output',type=Path,default=Path('/tmp/furnishing-benchmark.json'))
    parser.add_argument('--fingerprint',action='store_true',help='Record exact physical/affordance hashes outside timing')
    parser.add_argument('--reverse-order',action='store_true',help='Generate floors and rooms in reverse order')
    parser.add_argument('--profile-tower',type=int);parser.add_argument('--profile-room-from',type=Path)
    parser.add_argument('--count-floods-from',type=Path)
    args=parser.parse_args()
    if args.profile_tower is not None:
        profiler=cProfile.Profile();profiler.enable();one_tower(args.profile_tower,check=False,report=False);profiler.disable();profiler.dump_stats(str(args.output));return
    if args.profile_room_from:
        seed,room=largest_room(args.profile_room_from);profile_room(room,seed,args.output);return
    if args.count_floods_from:
        seed,room=largest_room(args.count_floods_from);args.output.write_text(json.dumps(count_flood_inputs(room,seed),indent=2));return
    warm_up()
    result: dict[str,Any]={'environment':{'python':platform.python_version(),'numpy':np.__version__,'platform':platform.platform(),
                           'numeric_threads':1,'assess':args.assess},'towers':[]}
    for seed in args.seeds:
        result['towers'].append(one_tower(seed,assess=args.assess,fingerprint=args.fingerprint,reverse_order=args.reverse_order))
        args.output.write_text(json.dumps(result,indent=2))


if __name__=='__main__':main()
