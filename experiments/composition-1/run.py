"""Run one isolated generation process per tower and policy, or replay a stage."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from typing import Any

import numpy as np

import layout
from cases import CALIBRATION, COHORT, HISTORICAL, REPLICATES, STRESS, scaling
from furnishing import FURNISHING_REVISION
from generation_seeds import GENERATOR_REVISION
from layout import MODES
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES
from measure import DATA, ROOT, read, run_case, run_tower, sample_allocations, warmup, write

LOCK = ROOT / "reveal" / "lock.json"
REPLICATION_SEEDS = (42, 109)
LEVELS = (1, 5, 8)
ORDER = ("ABDC", "BCAD", "CDBA", "DACB")


def config() -> dict[str,Any]:
    paths = [ROOT / f"{name}.py" for name in ("layout","measure","cases","metrics","run")]
    paths += sorted(Path("src/furnishing").glob("*.py")) + sorted(Path("src/maze").glob("*.py"))
    paths += [Path("src/generation_seeds.py"),Path("src/floor_analysis.py"),Path("tools/furnishing_checks.py")]
    return {
        "generator":GENERATOR_REVISION, "furnishing":FURNISHING_REVISION,
        "shape":list(TOWER_SHAPE), "stories":TOWER_STORIES, "box":TOWER_BOX_SIZE,
        "cohort":list(COHORT), "calibration":list(CALIBRATION), "replication":list(REPLICATION_SEEDS),
        "replication_levels":list(LEVELS), "variants":list(REPLICATES), "order":list(ORDER),
        "coefficients":{k:getattr(layout,k) for k in ("BALANCE","PRESSURE","TERRITORY","SEAT_PENALTY",
                                                       "MIN_GAIN","SHORTLIST","MOVE_LIMIT")},
        "radii":list(layout.RADII), "historical":[list(t) for t in HISTORICAL],
        "stress":json.loads(json.dumps([asdict(c) for c in STRESS])),
        "scaling":json.loads(json.dumps([asdict(c) for c in scaling()])),
        "sha256":{str(p.resolve().relative_to(Path.cwd())):sha256(p.read_bytes()).hexdigest() for p in paths},
    }


def check_lock() -> None:
    if json.loads(LOCK.read_text()) != config():
        raise RuntimeError("The generation sources, inputs or parameters differ from the locked experiment.")


def run_worker(stage: str, seed: int, mode: str, variant: int) -> None:
    warmup(mode)
    levels = LEVELS if stage in ("replication","calibration") else tuple(range(1,TOWER_STORIES+1))
    results = run_tower(seed,mode,levels,variant,fixed=stage=="fixed")
    results["runtime"] = {"python":platform.python_version(),"numpy":np.__version__,
                          "cpu":next(s.split(":")[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                                     if s.startswith("model name"))}
    suffix = f"-{variant}" if stage == "replication" else ""
    write(DATA / f"{stage}-{seed}-{mode}{suffix}.json.gz", results)


def cohort(stage: str, resume: bool) -> None:
    seeds = {"primary":COHORT,"fixed":COHORT,"replication":REPLICATION_SEEDS,"calibration":CALIBRATION}[stage]
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONHASHSEED="0")
    for i,seed in enumerate(seeds):
        for variant in REPLICATES if stage == "replication" else (0,):
            for mode in ORDER[(i+variant)%len(ORDER)]:
                if stage == "fixed" and mode == "A":
                    continue
                suffix = f"-{variant}" if stage == "replication" else ""
                path = DATA / f"{stage}-{seed}-{mode}{suffix}.json.gz"
                if resume and path.exists():
                    read(path)
                    continue
                subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"worker",stage,
                                str(seed),mode,str(variant)],check=True,env=env)
            print(stage,seed,variant,"complete",flush=True)


def probes() -> None:
    stress = []
    for i,case in enumerate(STRESS):
        matched = [run_case(case, mode) for mode in ORDER[i%4]]
        stress.append(matched)
        print("case",i+1,"complete",flush=True)
    write(DATA/"stress.json.gz",stress)
    probes = []
    for i,case in enumerate(scaling()):
        probes.append([run_case(case,mode,3) for mode in ORDER[i%4]])
    write(DATA/"scaling.json.gz",probes)
    allocations = [sample_allocations(case,mode) for case in (scaling()[2],scaling()[-1]) for mode in MODES]
    write(DATA/"allocations.json.gz",allocations)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",choices=("lock","calibration","primary","fixed","replication","probes","all","worker"))
    parser.add_argument("arguments",nargs="*")
    parser.add_argument("--resume",action="store_true")
    args = parser.parse_args()
    if args.stage == "lock":
        LOCK.parent.mkdir(parents=True,exist_ok=True)
        with LOCK.open("x") as file:
            json.dump(config(),file,indent=2,sort_keys=True)
        return
    check_lock()
    if args.stage == "worker":
        stage,seed,mode,variant = args.arguments
        run_worker(stage,int(seed),mode,int(variant))
        return
    for stage in ("calibration","primary","fixed","replication","probes") if args.stage == "all" else (args.stage,):
        if stage == "probes":
            probes()
        else:
            cohort(stage,args.resume)


if __name__ == "__main__":
    main()
