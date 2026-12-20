#!/usr/bin/env python3
"""Activity experiment four: generation, analysis, galleries and cold replay."""
import argparse
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Any

os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parent/'src'))

from activity_lab.experiment4 import ROOT, build, cases, case_from, read_record, write_record
from activity_lab.experiment2 import ALLOCATION_SEEDS


def load() -> tuple[dict[str,Any],dict[str,Any]]:
    return read_record(ROOT/'reveal/primary.json.gz'),read_record(ROOT/'reveal/replication.json.gz')


def compare(expected: dict[str,Any],actual: dict[str,Any]) -> None:
    def strip(record: dict[str,Any]) -> dict[str,Any]:
        return {**record,'rooms':{rid:{k:v for k,v in room.items() if k!='seconds'} for rid,room in record['rooms'].items()}}
    if strip(expected)!=strip(actual): raise AssertionError('Cold replay differs: '+str(expected['case']))


def cold(records: dict[str,Any],workers: int) -> None:
    with TemporaryDirectory(prefix='activity4-cold-') as tmp:
        actual=build([case_from(r) for r in records.values()],Path(tmp),workers,reuse=False)['cases']
    for key,record in records.items(): compare(record,actual[key])
    print(f'Cold replay exact for {len(records)} floors, excluding timings.')


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    for command in ('generate','verify','reproduce'):
        p=sub.add_parser(command);p.add_argument('--workers',type=int,default=6)
        if command=='generate':p.add_argument('--cache',type=Path,default=Path('/tmp/activity4-room-cache'))
        elif command=='verify':p.add_argument('--cold',choices=('none','sample','all'),default='none')
        else:p.add_argument('case')
    for command in ('analyze','galleries','calibration','generality','benchmark'):sub.add_parser(command)
    args=parser.parse_args();r=ROOT/'reveal';r.mkdir(parents=True,exist_ok=True)
    if hasattr(args,'workers') and not 1<=args.workers<=8:parser.error('Use 1–8 workers')
    if args.command=='generate':
        for variant,name in ((False,'primary'),(True,'replication')):write_record(r/(name+'.json.gz'),build(cases(variant),args.cache,args.workers))
    elif args.command in ('calibration','generality','benchmark'):
        from activity_lab.measure4 import allocation_runs,benchmark
        write_record(r/(args.command+'.json.gz'),benchmark() if args.command=='benchmark' else allocation_runs(args.command=='calibration'))
    elif args.command in ('analyze','verify'):
        from activity_lab.measure4 import analyze_all
        primary,replica=load();obs=analyze_all(primary,replica)
        if args.command=='analyze':write_record(r/'observations.json.gz',obs)
        else:
            from activity_lab.experiment4 import HISTORY
            historical={**read_record(HISTORY/'primary.json.gz')['cases'],**read_record(HISTORY/'replication.json.gz')['cases']}
            records={**primary['cases'],**replica['cases']};count=0
            for k,v in records.items():
                if k in historical:
                    compare(historical[k],v);count+=1
            print(f'All {len(records)} plans and independent physical floors audited; {count} historical controls exact.')
            if args.cold=='sample':records={k:v for k,v in records.items() if v['case']['allocation_seed']==ALLOCATION_SEEDS[0] or v['case']['furnishing_variant']}
            if args.cold!='none':cold(records,args.workers)
    elif args.command=='galleries':
        from activity_lab.presentation4 import render_blind
        from activity_lab.reveal4 import render_reveal
        primary,replica=load();mapping=render_blind(ROOT,primary);render_reveal(ROOT,primary,replica,read_record(r/'observations.json.gz'),mapping)
    elif args.command=='reproduce':
        primary,replica=load();records={**primary['cases'],**replica['cases']};mapping=read_record(r/'mapping.json')
        identity=next((x['case'] for items in mapping.values() for x in items if x['id']==args.case),args.case);cold({identity:records[identity]},args.workers)

if __name__=='__main__':main()
