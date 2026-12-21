#!/usr/bin/env python3
"""Verify production against explicit read-only experiment-four records."""
import argparse
from collections.abc import Mapping
from dataclasses import asdict
from enum import Enum
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sys
from typing import Any, cast

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from furnishing import (allocate_activities, analyze_exposure, RoomGraph, AllocationDraw,
                        furnish_floor, occupied_tiles, prepare_floor)
from furnishing.activities import RealizedActivities
from furnishing.geometry import RectSite, size_of
from furnishing.model import Placement
from generation_seeds import GenerationSeeds, Stream
from floor_analysis import analyze_floor
from maze.create import tower, TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE
from furnishing_checks import audit


def canonical(value: Any) -> Any:
    if isinstance(value,Enum): return value.value
    if isinstance(value,dict): return {str(k):canonical(v) for k,v in value.items()}
    if isinstance(value,(set,frozenset)): return [canonical(v) for v in sorted(value)]
    if isinstance(value,(tuple,list)): return [canonical(v) for v in value]
    return value


def digest(value: Any) -> str:
    return sha256(json.dumps(canonical(value),sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def physical(item: Placement) -> dict[str,Any]:
    site=item.site
    result = {"id":item.offering.id,"kind":item.offering.kind.value,"size":size_of(item.offering),
              "room":site.room_id,"position":site.position,"working_face":site.working_face,
              "pose":asdict(site.pose) if isinstance(site,RectSite) else None,"occupied":sorted(occupied_tiles(site))}
    return cast(dict[str,Any],canonical(result))


def historical_physical(item: Mapping[str,Any]) -> dict[str,Any]:
    offering,site=item['offering'],item['site']; pose=site.get('pose'); x,y=site['position']
    cells = sorted((x+dx,y+dy) for dx in range(pose['width'] if pose else 1) for dy in range(pose['height'] if pose else 1))
    return cast(dict[str,Any],canonical({"id":offering['id'],"kind":offering['kind'],"size":offering['size'],"room":site['room_id'],
                      "position":site['position'],"working_face":site['working_face'],"pose":pose,"occupied":cells}))


def realized(value: RealizedActivities) -> dict[str,Any]:
    data=asdict(value); opportunities={}
    for activity in ('sleeping','bathing','lounging','storage'):
        items=data.pop(activity)
        opportunities[activity]=[{"id":p['furnishing_id'],"kind":p['kind'],"positions":p['positions'],"capacity":p['capacity']} for p in items]
    data['expanded_opportunities']=opportunities
    return cast(dict[str,Any],canonical(data))


def equal(label: str, actual: Any, expected: Any) -> None:
    if actual!=expected:
        raise AssertionError(f"{label}: actual {actual!r}, expected {expected!r}")


def verify(reference: Path, output: Path | None = None) -> None:
    root=reference/'experiments/activity-4/reveal'
    saved=[json.loads(gzip.decompress((root/f'{name}.json.gz').read_bytes())) for name in ('primary','replication')]
    observations=json.loads(gzip.decompress((root/'observations.json.gz').read_bytes()))
    architectures={}; metadata={}; records={}; stats={}
    for dataset,name in zip(saved,('primary','replication')):
        for key,record in dataset['cases'].items():
            if record['case']['method']=='H2':
                records[key]=record; metadata[key]=(dataset['graphs'],dataset['diagnostics'][key]);stats[key]=observations[name]['cases'][key]['audit']
    report={}; max_error=0.;total_rooms=0
    for key,record in records.items():
        data=record['case']; seed,level=data['tower_seed'],data['floor']; seeds=GenerationSeeds(seed)
        if (seed,level) not in architectures:
            generated=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
            architectures[seed,level]=prepare_floor(analyze_floor(generated.levels[level-1],exterior_door=generated.exterior_door if level==1 else None))
        floor=architectures[seed,level]; graph=RoomGraph.from_floor(floor.analysis); exposure=analyze_exposure(graph)
        graphs,diag=metadata[key]; previous=graphs[f'{seed}-{level}']
        equal(key+' architecture fingerprint',digest(asdict(floor)),record['floor_fingerprint'])
        equal(key+' areas',canonical(graph.areas),previous['graph']['areas']);equal(key+' adjacency',canonical(graph.neighbors),previous['graph']['neighbors'])
        equal(key+' arrival/destination',[graph.arrival,graph.destination],[previous['graph']['arrival'],previous['graph']['stair']])
        equal(key+' order',list(exposure.rooms),previous['room_order'])
        for actual_field,expected in ((exposure.background,previous['betweenness']),(exposure.journey,previous['stair_probability']),(exposure.exposure,previous['exposure'])):
            error=max(abs(float(a)-b) for a,b in zip(actual_field,expected));max_error=max(error,max_error)
            if error>1e-15: raise AssertionError(f'{key} exposure differs by {error}')
        trace: list[AllocationDraw]=[]
        intended=allocate_activities(exposure,seeds,level,allocation_seed=data['allocation_seed'],observer=trace.append)
        equal(key+' shuffled order',[d.index for d in trace],diag['order'])
        sequence=sorted(trace,key=lambda d:d.index)
        equal(key+' concentrations',[asdict(d.concentration) for d in sequence],record['plan']['concentrations'])
        equal(key+' destinations',[d.room for d in sequence],record['plan']['assignments'])
        actual=furnish_floor(floor,seeds,level,assignments=intended,furnishing_variant=data['furnishing_variant'])
        signatures={}
        for rid,room in actual.rooms.items():
            total_rooms+=1; old=record['rooms'][str(rid)]; label=f'{key} room {rid}'
            equal(label+' intention',list(room.intended),old['intended']);equal(label+' seed',room.seed,old['room_seed'])
            equal(label+' placements',[physical(p) for p in room.placements],[historical_physical(p) for p in old['placements']]);equal(label+' terminal',room.stop_reason,old['stop'])
            assessed=actual.assess_room(rid);equal(label+' affordances',realized(assessed),old['realized'])
            signatures[str(rid)]={'intended':room.intended,'seed':room.seed,'placements':[physical(p) for p in room.placements],
                                  'assemblies':canonical([asdict(a) for a in room.assemblies]),'realized':realized(assessed),'stop':room.stop_reason}
        mechanical,ordinary=audit(actual)
        equal(key+' floor reachability',[mechanical,ordinary],[stats[key]['floor_mechanical_reachable'],stats[key]['floor_ordinary_reachable']])
        report[key]={'hash':digest(signatures),'rooms':len(actual.rooms),'assemblies':{rid:r['assemblies'] for rid,r in signatures.items()}}
        print(f'PASS {key}: {len(actual.rooms)} rooms',flush=True)
    print(f'All {len(records)} historical H2 floors / {total_rooms} rooms matched; maximum exposure error {max_error:.17g}',flush=True)
    if output:
        output.write_text(json.dumps({'cases':report,'max_exposure_error':max_error,'rooms':total_rooms},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--reference',type=Path,required=True);parser.add_argument('--output',type=Path)
    args=parser.parse_args();verify(args.reference,args.output)
