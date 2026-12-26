"""Paired generation and independent evaluation for composition-2.

Use the composition-1 modules on PYTHONPATH. They remain read-only.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
from time import perf_counter_ns
from typing import Any

import numpy as np

from cases import COHORT, REPLICATES, STRESS, Case, architecture, plan, prescribed, scaling
from furnishing import (
    ActivityVector, AssemblyKind, FurnishedFloor, FurnishedRoom, FurnitureAssembly,
    FurnishingFloor, Kind, Placement, Pose, Site, SizedOffering, furnish_floor, room_seed,
)
from furnishing.catalogue import RoomCatalogue
from furnishing.geometry import RoomAccess
from generation_seeds import GenerationSeeds
from layout import generate, pack_room, unpack_room
from measure import game_checks, read, write, work_row
from metrics import evaluate, inventory, verify_floor
from run import LEVELS, REPLICATION_SEEDS, config as original_config, check_lock as check_original
from selective import POLICY, acquire, bedside, reflow, supported

ROOT = Path(__file__).resolve().parent
REVEAL = ROOT / "reveal"
DATA = REVEAL / "data"
LOCK = REVEAL / "lock.json"
MODES = ("A","D","E")
ORDER = ("ADE","DEA","EAD","AED","EDA","DAE")
HELD = (314, 918, 1415)
EXTRA = (
    Case("Competing dining sets", 15,11,(0,8,0,0,0,0,0,0),351),
    Case("Sleeping and writing", 13,11,(0,0,1,4,4,0,0,1),421),
    Case("Sparse hall", 21,17,(0,.18,0,0,0,0,0,0),218),
)
CHALLENGES = STRESS + EXTRA
Row = dict[str,Any]
Key = tuple[int,int,int]


def config() -> Row:
    check_original()
    return {"source":original_config(),"held":list(HELD),"order":list(ORDER),
            "extra":json.loads(json.dumps([asdict(c) for c in EXTRA])),
            "policy":asdict(POLICY),
            "sha256":{name:sha256((ROOT/name).read_bytes()).hexdigest()
                      for name in ("study.py","selective.py","calibrate.py")}}


def check_lock() -> None:
    if config()!=json.loads(LOCK.read_text()):
        raise RuntimeError("Generation code, inputs or policy changed since calibration.")


def record_path(stage:str, seed:int, mode:str, variant:int=0) -> Path:
    if stage=="fixed" and mode!="D":
        stage="primary"
    suffix=f"-{variant}" if variant else ""
    return DATA/f"{stage}-{seed}-{mode}{suffix}.json.gz"


def dataset(stage:str, mode:str, variant:int=0) -> tuple[list[Row],dict[Key,Row]]:
    seeds = {"primary":COHORT,"fixed":COHORT,"held":HELD,"replication":REPLICATION_SEEDS}[stage]
    towers = [read(record_path(stage,s,mode,variant)) for s in seeds]
    rows = {(t["seed"],int(level),int(rid)):row for t in towers
            for level,floor in t["floors"].items() for rid,row in floor["rooms"].items()}
    return towers,rows


def fixture(case:Case, floor:FurnishingFloor) -> FurnishedRoom | None:
    if case != EXTRA[0]:
        return prescribed(case,floor)
    items: list[Placement] = []
    groups = []
    for y in (7,9):
        primary=len(items)+1
        for kind,anchor,pose,size in (
                (Kind.WORKTABLE,(7,y),Pose(6,2),(2,6)),
                (Kind.CHAIR,(8,6 if y==7 else 11),Pose(),(1,1)),
                (Kind.CHAIR,(11,6 if y==7 else 11),Pose(),(1,1))):
            site=RoomAccess(floor,floor.analysis.rooms[1],items).inspect(kind,anchor,pose)
            assert isinstance(site,Site)
            items.append(Placement(SizedOffering(len(items)+1,kind,size),site))
        groups.append(FurnitureAssembly(AssemblyKind.DINING_SET,(primary,primary+1,primary+2)))
    return FurnishedRoom(1,case.demand,case.seed,tuple(items),tuple(groups),"curated")


def furnish(floor:FurnishingFloor, rid:int, intent:ActivityVector, seed:int, mode:str,
            fixed:FurnishedRoom | None=None) -> tuple[FurnishedRoom,Row]:
    start = perf_counter_ns()
    if mode=="E":
        if fixed is None:
            original,cat=acquire(floor,rid,intent,seed)
        else:
            original=fixed
            cat=RoomCatalogue(floor,floor.analysis.rooms[rid])
        before=perf_counter_ns()
        result,stats=reflow(original,cat)
        end=perf_counter_ns()
        work=vars(stats).copy()
        detail={k:work.pop(k) for k in ("visited","flags","veto","moves")}
        work.update(tries=stats.checks,reflow_ns=end-before,fallback=bool(stats.flags and not stats.accepted))
        return result,{"ns":end-start,"work":work,"detail":detail,"prior":original}
    result,work1=generate(floor,rid,intent,seed,mode,fixed=fixed)
    return result,{"ns":perf_counter_ns()-start,"work":work_row(work1),"prior":work1.prior}


def enrich(floor:FurnishingFloor, room:FurnishedRoom, m:Row) -> Row:
    m["crowded_open"]=int(m["area"]>=49 and m["excess"]>.3 and m["remote"]>=.3*m["area"])
    m["bedside"]=sorted(bedside(room.placements))
    beds=[p for p in room.placements if p.offering.kind==Kind.BED]
    if beds:
        cat=RoomCatalogue(floor,floor.analysis.rooms[room.room_id])
        m["headed"]=[p.offering.id for p in beds if supported(cat,p)]
    else:
        m["headed"]=[]
    return m


def finish(furnished:FurnishedFloor, rows:dict[int,Row]) -> None:
    floor=furnished.architecture
    metrics=verify_floor(furnished)
    for rid,room in furnished.rooms.items():
        row=rows[rid]
        row["room"]=pack_room(room)
        assert unpack_room(row["room"])==room
        m=row["metrics"]=enrich(floor,room,metrics[rid])
        prior=row.pop("prior")
        if prior is not None:
            assert inventory(prior)==inventory(room)
            before=m if prior==room else enrich(floor,prior,evaluate(floor,prior))
            assert all(a<=b for a,b in zip(before["capacity"],m["capacity"]))
            row["prior"]={"metrics":before,"items":pack_room(prior)["items"]}
            row["changed"]=room!=prior
            if "detail" in row:
                assert set(before["bedside"])<=set(m["bedside"])
                assert set(before["headed"])<=set(m["headed"])


def tower_run(seed:int,mode:str,stage:str,variant:int=0) -> Row:
    seeds=GenerationSeeds(seed)
    levels=LEVELS if stage=="replication" else tuple(range(1,11))
    controls=read(record_path("primary",seed,"A")) if stage=="fixed" else None
    initial=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    start=perf_counter_ns()
    tower=architecture(seed)
    geometry=perf_counter_ns()-start
    floors:dict[int,Row]={}
    for level in levels:
        begin=perf_counter_ns()
        floor,plans=plan(tower,seed,level)
        planner=perf_counter_ns()-begin
        rooms={}
        rows={}
        for rid,intent in plans.items():
            local=room_seed(seeds,level,rid,variant=variant)
            original=unpack_room(controls["floors"][str(level)]["rooms"][str(rid)]["room"]) if controls else None
            rooms[rid],rows[rid]=furnish(floor,rid,intent,local,mode,original)
        floors[level]={"furnished":FurnishedFloor(floor,rooms),"rooms":rows,
                       "ns":perf_counter_ns()-begin,"planner_ns":planner}
    elapsed=perf_counter_ns()-start
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    for level,record in floors.items():
        furnished=record.pop("furnished")
        if mode=="A":
            assert furnished==furnish_floor(furnished.architecture,seeds,level,furnishing_variant=variant)
        finish(furnished,record["rooms"])
        record["game"]=game_checks(tower.levels[level-1],furnished)
    return {"seed":seed,"mode":mode,"variant":variant,"stage":stage,"ns":elapsed,
            "geometry_ns":geometry,"peak_kib":peak,"initial_kib":initial,"floors":floors,
            "runtime":{"python":platform.python_version(),"numpy":np.__version__,
                       "cpu":next(s.split(":")[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                                  if s.startswith("model name"))}}


def worker(stage:str,seed:int,mode:str,variant:int) -> None:
    base=architecture(73)
    floor,plans=plan(base,73,8)
    for rid,intent in plans.items():
        furnish(floor,rid,intent,room_seed(GenerationSeeds(73),8,rid),mode)
    write(record_path(stage,seed,mode,variant),tower_run(seed,mode,stage,variant))


def cohort(stage:str,resume:bool) -> None:
    seeds={"primary":COHORT,"held":HELD,"replication":REPLICATION_SEEDS,"fixed":COHORT}[stage]
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONHASHSEED="0")
    for i,seed in enumerate(seeds):
        for variant in REPLICATES if stage=="replication" else (0,):
            for mode in ORDER[(i+variant)%len(ORDER)]:
                if stage=="fixed" and mode!="D":
                    continue
                path=record_path(stage,seed,mode,variant)
                if resume and path.exists():
                    read(path)
                    continue
                subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"worker",stage,
                                str(seed),mode,str(variant)],env=env,check=True)
            print(stage,seed,variant,"complete",flush=True)


def probe(case:Case,mode:str,repetitions:int) -> Row:
    base,floor=case.build()
    original=fixture(case,floor)
    times=[]
    for _ in range(repetitions):
        room,row=furnish(floor,1,case.demand,case.seed,mode,original)
        times.append(row["ns"])
    furnished=FurnishedFloor(floor,{1:room})
    finish(furnished,{1:row})
    row.update(mode=mode,times=times,case=asdict(case),game=game_checks(base,furnished))
    return row


def allocations(case:Case,mode:str) -> Row:
    import tracemalloc
    _,floor=case.build()
    tracemalloc.start()
    room,row=furnish(floor,1,case.demand,case.seed,mode)
    retained,peak=tracemalloc.get_traced_memory()
    snap=tracemalloc.take_snapshot()
    tracemalloc.stop()
    return {"case":case.name,"mode":mode,"retained":retained,"peak":peak,
            "live_blocks":sum(s.count for s in snap.statistics("filename")),"objects":len(room.placements)}


def probes() -> None:
    for label,cases,repeats in (("stress",CHALLENGES,1),("scaling",scaling(),3)):
        results=[]
        for i,case in enumerate(cases):
            matched=[probe(case,m,repeats) for m in ORDER[i%len(ORDER)]]
            a,e=(next(r for r in matched if r["mode"]==m) for m in ("A","E"))
            assert a["room"]["items"]==e["prior"]["items"]
            assert inventory(unpack_room(a["room"]))==inventory(unpack_room(e["room"]))
            results.append(matched)
        write(DATA/f"{label}.json.gz",results)
    write(DATA/"allocations.json.gz",[allocations(case,m) for case in (scaling()[2],scaling()[-1]) for m in MODES])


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
