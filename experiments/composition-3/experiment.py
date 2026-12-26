"""Isolated workers for composition-3. Import both earlier experiments read-only."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns
from unittest.mock import patch

from cases import COHORT, REPLICATES, architecture, plan, scaling
from furnishing import ActivityVector, FurnishedRoom, FurnishingFloor, room_seed
from furnishing.catalogue import RoomCatalogue
from generation_seeds import GenerationSeeds
from measure import read, write
from metrics import inventory
from layout import unpack_room
from selective import acquire
import study
from study import CHALLENGES, LEVELS, REPLICATION_SEEDS, Key, Row
from general import POLICY, SAFEGUARD, reflow

ROOT=Path(__file__).resolve().parent
REVEAL=ROOT/"reveal"
DATA=REVEAL/"data"
LOCK=REVEAL/"lock.json"
MODES=("A","D","E","F","F+")
HELD=(3037,9001,20270117)
# Rotate five positions, then reverse the order for the next five seeds.
BASE=("A","D","E","F+","F")
ORDERS=tuple(BASE[i:]+BASE[:i] for i in range(5))
ORDERS=ORDERS+tuple(tuple(reversed(order)) for order in ORDERS)
DIAGNOSTICS=((20261220,4,28),(20261220,2,30),(109,3,18),(83,6,3),(6,2,22),(42,2,10),(109,9,3))


def config() -> Row:
    study.check_lock()
    return {"previous":study.config(),"policy":asdict(POLICY),"guard":asdict(SAFEGUARD),
            "held":list(HELD),"orders":[list(o) for o in ORDERS],"diagnostics":[list(k) for k in DIAGNOSTICS],
            "sha256":{name:sha256((ROOT/name).read_bytes()).hexdigest()
                      for name in ("experiment.py","general.py","pilot.py")}}


def check_lock() -> None:
    if config()!=json.loads(LOCK.read_text()):
        raise RuntimeError("The experiment differs from the locked generation inputs.")


def record_path(stage:str,seed:int,mode:str,variant:int=0) -> Path:
    if stage=="fixed" and mode!="D":
        stage="primary"
    suffix=f"-{variant}" if variant else ""
    return DATA/f"{stage}-{seed}-{mode}{suffix}.json.gz"


def dataset(stage:str,mode:str,variant:int=0) -> tuple[list[Row],dict[Key,Row]]:
    seeds={"primary":COHORT,"fixed":COHORT,"held":HELD,"replication":REPLICATION_SEEDS}[stage]
    towers=[read(record_path(stage,seed,mode,variant)) for seed in seeds]
    return towers,{(t["seed"],int(level),int(rid)):r for t in towers
                   for level,floor in t["floors"].items() for rid,r in floor["rooms"].items()}


previous_furnish=study.furnish


def furnish(floor:FurnishingFloor,rid:int,intent:ActivityVector,seed:int,mode:str,
            fixed:FurnishedRoom|None=None) -> tuple[FurnishedRoom,Row]:
    if mode in ("A","D","E"):
        return previous_furnish(floor,rid,intent,seed,mode,fixed)
    assert mode in ("F","F+")
    start=perf_counter_ns()
    if fixed is None:
        original,cat=acquire(floor,rid,intent,seed)
    else:
        original=fixed
        cat=RoomCatalogue(floor,floor.analysis.rooms[rid])
    before=perf_counter_ns()
    result,stats=reflow(original,cat,POLICY,SAFEGUARD if mode=="F+" else None)
    end=perf_counter_ns()
    work=vars(stats).copy()
    detail={k:work.pop(k) for k in ("visited","flags","veto","moves","guards","gains","ranks")}
    work.update(tries=stats.checks,reflow_ns=end-before,fallback=not stats.accepted)
    return result,{"ns":end-start,"work":work,"detail":detail,"prior":original}


def worker(stage:str,seed:int,mode:str,variant:int) -> None:
    tower=architecture(73)
    floor,plans=plan(tower,73,8)
    for rid,intent in plans.items():
        furnish(floor,rid,intent,room_seed(GenerationSeeds(73),8,rid),mode)
    # Reuse the same floor loop, clocks, independent evaluator and game probes.
    with patch.object(study,"furnish",furnish),patch.object(study,"record_path",record_path):
        result=study.tower_run(seed,mode,stage,variant)
    write(record_path(stage,seed,mode,variant),result)


def cohort(stage:str,resume:bool) -> None:
    seeds={"primary":COHORT,"held":HELD,"fixed":COHORT,"replication":REPLICATION_SEEDS}[stage]
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONHASHSEED="0")
    for i,seed in enumerate(seeds):
        for variant in REPLICATES if stage=="replication" else (0,):
            for mode in ORDERS[(i+variant)%len(ORDERS)]:
                if stage=="fixed" and mode!="D":
                    continue
                path=record_path(stage,seed,mode,variant)
                if resume and path.exists():
                    read(path)
                    continue
                subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"worker",stage,
                                str(seed),mode,str(variant)],env=env,check=True)
            print(stage,seed,variant,"complete",flush=True)


def probes() -> None:
    with patch.object(study,"furnish",furnish):
        for label,cases,repeats in (("stress",CHALLENGES,1),("scaling",scaling(),3)):
            results=[]
            for i,case in enumerate(cases):
                matched=[study.probe(case,mode,repeats) for mode in ORDERS[i%len(ORDERS)]]
                a=next(r for r in matched if r["mode"]=="A")
                for row in matched:
                    if row["mode"] in ("E","F","F+"):
                        assert a["room"]["items"]==row["prior"]["items"]
                        assert inventory(unpack_room(a["room"]))==inventory(unpack_room(row["room"]))
                results.append(matched)
            write(DATA/f"{label}.json.gz",results)
        write(DATA/"allocations.json.gz",[study.allocations(c,m) for c in (scaling()[2],scaling()[-1]) for m in MODES])


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=("lock","primary","fixed","held","replication","probes","all","worker"))
    parser.add_argument("arguments",nargs="*")
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    if args.stage=="lock":
        with LOCK.open("x") as output:
            json.dump(config(),output,indent=2,sort_keys=True)
        return
    check_lock()
    if args.stage=="worker":
        stage,seed,mode,variant=args.arguments
        worker(stage,int(seed),mode,int(variant))
        return
    for stage in ("primary","fixed","held","replication","probes") if args.stage=="all" else (args.stage,):
        if stage=="probes":
            probes()
        else:
            cohort(stage,args.resume)


if __name__=="__main__":
    main()
