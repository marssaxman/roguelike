#!/usr/bin/env python3
"""Cold replay archived acquisition membership using only the explicit reference tree.

Run with -B so the reference directory is never written. The production comparison
JSON is produced by verify_furnishing.py --output.
"""
import argparse
import gzip
import json
from pathlib import Path
import sys
from typing import Any


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--production',type=Path,required=True)
    args=parser.parse_args();sys.dont_write_bytecode=True
    sys.path.insert(0,str(args.reference.resolve()/'src'))
    from activity_lab.experiment import architecture,canonical
    from furnishing import furnish_room, InventorySettings, InventoryDecision, AssemblyKind
    from dataclasses import asdict
    root=args.reference/'experiments/activity-4/reveal';expected=json.loads(args.production.read_text())['cases'];cases={}
    for name in ('primary','replication'):
        dataset=json.loads(gzip.decompress((root/(name+'.json.gz')).read_bytes()))
        cases.update({k:r for k,r in dataset['cases'].items() if r['case']['method']=='H2'})
    geometries={};room_count=assembly_count=0
    for key,record in cases.items():
        c=record['case'];arch=c['tower_seed'],c['floor']
        if arch not in geometries:geometries[arch]=architecture(*arch).floor
        for rid,room in record['rooms'].items():
            groups: list[dict[str,Any]]=[]
            def observe(choice: InventoryDecision) -> None:
                if isinstance(choice.selected,AssemblyKind):
                    groups.append({'kind':choice.selected.value,'members':[p.offering.id for p in choice.members]})
            layout,stop=furnish_room(geometries[arch],int(rid),InventorySettings(tuple(room['intended']),room['room_seed']),observer=observe)
            assert canonical([asdict(p) for p in layout.placements])==room['placements'], (key,rid,'archive physical replay')
            assert stop.reason==room['stop'],(key,rid,'archive terminal')
            assert groups==expected[key]['assemblies'][rid],(key,rid,'assembly membership')
            room_count+=1;assembly_count+=len(groups)
        print(f'PASS {key}',flush=True)
    print(f'{room_count} archived rooms / {assembly_count} assemblies matched exactly.',flush=True)

if __name__=='__main__':main()
