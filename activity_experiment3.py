#!/usr/bin/env python3
"""Run and reproduce activity experiment three, locally."""
import argparse
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Any

# Small dense graph arrays benefit from one BLAS thread per process.
os.environ['OPENBLAS_NUM_THREADS'] = '1'
sys.path.insert(0,str(Path(__file__).resolve().parent/'src'))

from activity_lab.experiment2 import read_record, write_record
from activity_lab.experiment3 import build_records, cases, case_from, REVIEW, ALLOCATION_SEEDS
from activity_lab.experiment import canonical

ROOT = Path(__file__).resolve().parent/'experiments/activity-3'
REVEAL = ROOT/'reveal'


def load() -> tuple[dict[str,Any],dict[str,Any]]:
    return read_record(REVEAL/'primary.json.gz'),read_record(REVEAL/'replication.json.gz')


def compare(expected: dict[str,Any], actual: dict[str,Any]) -> None:
    def strip(record: dict[str,Any]) -> dict[str,Any]:
        return {**record,'rooms':{rid:{k:v for k,v in room.items() if k!='seconds'} for rid,room in record['rooms'].items()}}
    if canonical(strip(expected))!=canonical(strip(actual)):
        raise AssertionError('Replayed case differs: '+str(expected['case']))


def cold(records: dict[str,Any], workers: int) -> None:
    with TemporaryDirectory(prefix='activity3-cold-') as tmp:
        actual = build_records([case_from(r) for r in records.values()],Path(tmp),workers,reuse=False)['cases']
    for k,v in records.items():
        compare(v,actual[k])
    print(f'Cold replay exact for {len(records)} floors (elapsed timings excluded).',flush=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command',required=True)
    for command in ('generate','verify','reproduce'):
        parser = sub.add_parser(command)
        parser.add_argument('--workers',type=int,default=6)
        if command=='generate':
            parser.add_argument('--cache',type=Path,default=Path('/tmp/activity3-room-cache'))
        elif command=='verify':
            parser.add_argument('--cold',choices=('none','sample','all'),default='none')
        else:
            parser.add_argument('case')
    for command in ('calibrate','generality','analyze','galleries'):
        sub.add_parser(command)
    args = p.parse_args()
    if hasattr(args,'workers') and not 1<=args.workers<=8:
        p.error('Choose 1–8 workers')
    REVEAL.mkdir(parents=True,exist_ok=True)
    if args.command in ('calibrate','generality'):
        from activity_lab.calibration3 import run
        write_record(REVEAL/('calibration.json.gz' if args.command=='calibrate' else 'generality.json.gz'),run(args.command=='calibrate'))
    elif args.command=='generate':
        for variant,name in ((False,'primary'),(True,'replication')):
            write_record(REVEAL/(name+'.json.gz'),build_records(cases(variant),args.cache,args.workers))
    elif args.command=='analyze':
        from activity_lab.report3 import analyze_all
        primary,replica = load()
        write_record(REVEAL/'observations.json.gz',analyze_all(primary,replica))
    elif args.command=='galleries':
        from activity_lab.presentation3 import render
        primary,replica = load()
        render(ROOT,primary,replica,read_record(REVEAL/'observations.json.gz'))
    elif args.command=='verify':
        from activity_lab.report3 import verify_all
        primary,replica = load()
        verify_all(primary,replica)
        records = {**primary['cases'],**replica['cases']}
        if args.cold=='sample':
            records = {k:r for k,r in records.items() if r['case']['allocation_seed'] in ALLOCATION_SEEDS[:2] or r['case']['furnishing_variant']}
        if args.cold!='none':
            cold(records,args.workers)
    elif args.command=='reproduce':
        primary,replica = load()
        records = {**primary['cases'],**replica['cases']}
        mapping = read_record(REVEAL/'mapping.json')
        identity = next((i['case'] for items in mapping.values() if isinstance(items,list) for i in items if i['id']==args.case),args.case)
        cold({identity:records[identity]},args.workers)


if __name__=='__main__':
    main()
