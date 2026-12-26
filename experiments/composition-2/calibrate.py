"""Paired development inputs only. Collect timings and profile separately."""
from __future__ import annotations

from collections import Counter
import cProfile
from dataclasses import asdict
from pathlib import Path
import pstats
from time import perf_counter_ns
from typing import Any

from cases import CALIBRATION, architecture, plan
from furnishing import FurnishedRoom, room_seed
from furnishing.catalogue import RoomCatalogue
from generation_seeds import GenerationSeeds
from layout import generate
from measure import write
from metrics import evaluate
from selective import acquire, reflow, Policy

OUTPUT = Path(__file__).resolve().parent / "reveal"
LEVELS = (1,5,8)


def inputs() -> list[tuple[FurnishedRoom, RoomCatalogue]]:
    result = []
    for seed in CALIBRATION:
        tower = architecture(seed)
        for level in LEVELS:
            floor, assignments = plan(tower,seed,level)
            for rid,intent in assignments.items():
                result.append(acquire(floor,rid,intent,room_seed(GenerationSeeds(seed),level,rid)))
    return result


def assess(result: dict[str,Any], original: FurnishedRoom, cat: RoomCatalogue,
           policy: Policy | None, fixed_d: bool) -> None:
    start = perf_counter_ns()
    if policy:
        room,stats = reflow(original,cat,policy)
        result["flagged"] += bool(stats.flags)
        result["visits"] += len(stats.visited)
        result["checks"] += stats.checks
        result["moves"] += stats.accepted
        result["scored"] += stats.scored
    elif fixed_d:
        room,work = generate(cat.floor,original.room_id,original.intended,original.seed,"D",fixed=original)
        result["checks"] += work.tries
        result["moves"] += work.accepted
    else:
        room = original
    result["ns"] += perf_counter_ns()-start
    m = evaluate(cat.floor,room)
    for name in ("touch","unrelated","usable","perimeter","lost","new_cuts","bed_usable","bed_edge"):
        result[name] += m[name]
    result["capacity"] += sum(m["capacity"])


def main() -> None:
    rooms = inputs()
    results = []
    for name,policy in (("A",None),("fixed D",None),("selective",Policy(2,4,1.5,.65)),
                        ("broad",Policy(2,4,.9,.65)),("deeper",Policy())):
        totals:dict[str,Any] = Counter()
        for original,cat in rooms:
            assess(totals,original,cat,policy,name=="fixed D")
        row = dict(totals, name=name, rooms=len(rooms), policy=asdict(policy) if policy else {})
        results.append(row)
        print(row,flush=True)
    write(OUTPUT/"calibration.json.gz",results)
    profile = cProfile.Profile()
    profile.enable()
    for original,cat in rooms:
        reflow(original,cat,Policy())
    profile.disable()
    with (OUTPUT/"calibration-profile.txt").open("w") as file:
        pstats.Stats(profile,stream=file).strip_dirs().sort_stats("cumulative").print_stats(32)


if __name__ == "__main__":
    main()
