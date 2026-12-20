#!/usr/bin/env python3
"""Generate and reproduce the second activity-lab experiment."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))

from activity_lab.experiment2 import (
    Case2, Method, Vocabulary, build_records2, primary_cases, replication_cases, write_record,
)

ROOT = Path(__file__).resolve().parent/"experiments/activity-2"
REVEAL = ROOT/"reveal"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("generate","calibrate-cost"))
    parser.add_argument("--workers",type=int,default=6)
    parser.add_argument("--cache",type=Path,default=Path("/tmp/activity2-room-cache"))
    args = parser.parse_args()
    REVEAL.mkdir(parents=True,exist_ok=True)
    if args.command == "generate":
        write_record(REVEAL/"primary.json.gz",build_records2(primary_cases(),args.cache,args.workers))
        write_record(REVEAL/"replication.json.gz",build_records2(replication_cases(),args.cache,args.workers))
    else:
        from dataclasses import asdict
        cases = [Case2(seed,level,method,vocab,701) for seed,level in ((6,8),(17,5))
                 for method in (Method.A,Method.G) for vocab in Vocabulary]
        result = build_records2(cases,args.cache,args.workers)
        write_record(REVEAL/"cost-calibration.json",{"cases":[asdict(c) for c in cases],
                     "timing":result["timing"],"room_instances":sum(len(r["rooms"]) for r in result["cases"].values())})


if __name__ == "__main__":
    main()
