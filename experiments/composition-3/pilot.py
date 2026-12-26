"""Development only. Run on the two earlier calibration seeds before locking."""
from __future__ import annotations

from collections import Counter
import cProfile
from dataclasses import asdict
from pathlib import Path
import pstats
from time import perf_counter_ns
from typing import Any

from cases import CALIBRATION, architecture, plan
from furnishing import FurnishedRoom, FurnishingFloor, room_seed
from furnishing.catalogue import RoomCatalogue
from generation_seeds import GenerationSeeds
from layout import generate
from measure import write
from metrics import evaluate, inventory, route_costs
from selective import acquire, reflow as selective
from general import Policy, Limit, reflow, POLICY, SAFEGUARD

REVEAL=Path(__file__).resolve().parent/"reveal"
LEVELS=(1,5,8)
VARIANTS=(
    ("A",None,None),("fixed D",None,None),("E",None,None),
    ("D budget",Policy(6,8,priority="area",protect=False),None),
    ("defects only",Policy(priority="selective"),None),
    ("area",Policy(priority="area"),None),
    ("potential",Policy(priority="potential"),None),
    ("first",Policy(best=False),None),
    ("short",Policy(4,3),None),
    ("few groups",Policy(2,5),None),
    ("deep",Policy(6,8),None),
    ("general",POLICY,None),
    ("looser",POLICY,Limit(6,2.,10)),
    ("guarded",POLICY,SAFEGUARD),
)


def inputs(levels:tuple[int,...]=LEVELS) -> list[tuple[FurnishedRoom,RoomCatalogue]]:
    result=[]
    for seed in CALIBRATION:
        tower=architecture(seed)
        for level in levels:
            floor,assignments=plan(tower,seed,level)
            for rid,intent in assignments.items():
                result.append(acquire(floor,rid,intent,room_seed(GenerationSeeds(seed),level,rid)))
    return result


def routes(floor:FurnishingFloor,room:FurnishedRoom) -> dict[tuple[int,int],dict[tuple[int,int],int]]:
    geom=floor.analysis.rooms[room.room_id]
    clear=geom.tiles-{p for item in room.placements for p in item.site.occupied}
    return route_costs(set(clear),set((floor.approaches|floor.landings)&geom.tiles))


def compare(name:str,policy:Policy|None,guard:Limit|None,rooms:list[tuple[FurnishedRoom,RoomCatalogue]]) -> dict[str,Any]:
    totals:dict[str,Any]=Counter()
    for original,cat in rooms:
        start=perf_counter_ns()
        if policy:
            room,work=reflow(original,cat,policy,guard)
            totals["visits"]+=len(work.visited)
            totals["trials"]+=work.checks
            totals["scores"]+=work.scored
            totals["guarded"]+=len(work.guards)
            totals["moves"]+=work.accepted
            totals["gain"]+=sum(work.gains)
        elif name=="fixed D":
            room,d=generate(cat.floor,original.room_id,original.intended,original.seed,"D",fixed=original)
            totals["trials"]+=d.tries
            totals["moves"]+=d.accepted
        elif name=="E":
            room,e=selective(original,cat)
            totals["trials"]+=e.checks
            totals["moves"]+=e.accepted
        else:
            room=original
        totals["ns"]+=perf_counter_ns()-start
        assert inventory(original)==inventory(room)
        totals["changed"]+=room!=original
        m=evaluate(cat.floor,room)
        for key in ("touch","unrelated","usable","perimeter","bed_usable","bed_edge","lost","new_cuts","comfortable","steps","base_steps"):
            totals[key]+=m[key]
        totals["capacity"]+=sum(m["capacity"])
        if room!=original:
            old,new=routes(cat.floor,original),routes(cat.floor,room)
            totals["severe"]+=any(SAFEGUARD.severe(old[p][q],new[p][q]) for p in old for q in old if p<q)
    return dict(totals,name=name,policy=asdict(policy) if policy else {},guard=asdict(guard) if guard else {},rooms=len(rooms))


def main() -> None:
    rooms=inputs()
    results=[]
    for name,policy,guard in VARIANTS:
        row=compare(name,policy,guard,rooms)
        results.append(row)
        print(name,*[round(row.get(k,0),1) for k in ("ns","moves","trials","touch","unrelated","usable","bed_usable","capacity","new_cuts","severe","guarded","gain")],flush=True)
    write(REVEAL/"calibration.json.gz",results)
    same=0
    for original,cat in rooms:
        reference,_=generate(cat.floor,original.room_id,original.intended,original.seed,"D",fixed=original)
        fast,_=reflow(original,cat,Policy(6,8,priority="area",protect=False))
        same+=reference==fast
    write(REVEAL/"equivalence.json.gz",{"rooms":len(rooms),"identical":same})
    profile=cProfile.Profile()
    profile.enable()
    for room,cat in rooms:
        reflow(room,cat,POLICY,SAFEGUARD)
    profile.disable()
    with (REVEAL/"profile.txt").open("w") as stream:
        pstats.Stats(profile,stream=stream).strip_dirs().sort_stats("cumulative").print_stats(35)
    # Check the two decisions on other floors of the development towers.
    extra=inputs((2,4,7,9))
    additional=[compare(name,policy,guard,extra) for name,policy,guard in VARIANTS
                if name in ("A","first","general","looser","guarded")]
    write(REVEAL/"extra-calibration.json.gz",additional)
    for row in additional:
        print(row["name"],*[row.get(k,0) for k in ("rooms","moves","touch","unrelated","usable","new_cuts","severe","guarded")])


if __name__=="__main__":
    main()
