"""Independent checks and untimed reconstruction of the rearrangement transactions."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json

from cases import COHORT, REPLICATES, architecture, plan
from check_lab import checkpoints, protected, unreachable
from furnishing import FurnishedRoom, FurnishedFloor, FurnishingFloor, room_seed
from furnishing_checks import audit
from generation_seeds import GenerationSeeds
from layout import group_items, pack_items, unpack_items, unpack_room, with_groups
from measure import read, write
from metrics import evaluate, route_costs
from selective import bedside
import study
from experiment import (
    CHALLENGES, DATA, HELD, LEVELS, MODES, REPLICATION_SEEDS, REVEAL, Row,
    check_lock, furnish, record_path,
)
from general import POLICY, SAFEGUARD, Pair


def paths(floor:FurnishingFloor, room:FurnishedRoom) -> dict[Pair,int]:
    geom=floor.analysis.rooms[room.room_id]
    clear=geom.tiles-{q for p in room.placements for q in p.site.occupied}
    endpoints=(floor.landings|floor.approaches)&geom.tiles
    costs=route_costs(set(clear),set(endpoints))
    return {(p,q):costs[p][q] for p in endpoints for q in endpoints if p<q}


def severe(initial:dict[Pair,int],old:dict[Pair,int],new:dict[Pair,int]) -> list[tuple[Pair,int,int,int]]:
    return [(p,initial[p],old[p],n) for p,n in new.items()
            if SAFEGUARD.severe(initial[p],n) or SAFEGUARD.severe(old[p],n)]


def independent(floor:FurnishingFloor, room:FurnishedRoom) -> Row:
    m=evaluate(floor,room)
    m["crowded_open"]=int(m["area"]>=49 and m["excess"]>.3 and m["remote"]>=.3*m["area"])
    return {k:m[k] for k in ("touch","unrelated","usable","bed_usable","lost","capacity","comfortable",
                              "new_cuts","steps","worst_detour","crowded_open","imbalance","depth","depth_n")}


def transactions(floor:FurnishingFloor, before:FurnishedRoom, after:FurnishedRoom,
                 record:Row, guard:bool) -> Row:
    detail=record["detail"]
    visits=detail["visited"]
    assert len(set(visits))==len(visits)<=POLICY.visits
    assert record["work"]["checks"]<=POLICY.visits*POLICY.shortlist
    assert record["work"]["builds"]==0 or before.stop_reason=="curated"
    assert record["prior"]["items"]==pack_items(before.placements)
    protected(floor,before,after)
    assert set(record["prior"]["metrics"]["headed"])<=set(record["metrics"]["headed"])
    groups=group_items(before.placements,before.assemblies)
    final={g[0].offering.id:g for g in group_items(after.placements,after.assemblies)}
    prior=before
    origin=old=paths(floor,before)
    commits=[]
    vetoes=[]
    for ident in visits:
        index=next(i for i,g in enumerate(groups) if g[0].offering.id==ident)
        for event in detail["guards"]:
            if event["id"]!=ident:
                continue
            assert guard
            trial=list(groups)
            trial[index]=unpack_items(before.room_id,event["items"])
            proposed=with_groups(before,trial)
            audit(FurnishedFloor(floor,{before.room_id:proposed}))
            protected(floor,prior,proposed)
            blocked=severe(origin,old,paths(floor,proposed))
            assert blocked and json.loads(json.dumps(sorted(blocked)))==sorted(event["pairs"])
            vetoes.append({"id":ident,"before":independent(floor,prior),"proposal":independent(floor,proposed),
                           "alternative":groups[index]!=final[ident],"pairs":blocked})
        if groups[index]==final[ident]:
            continue
        groups[index]=final[ident]
        current=with_groups(before,groups)
        audit(FurnishedFloor(floor,{before.room_id:current}))
        protected(floor,prior,current)
        assert bedside(before.placements)<=bedside(current.placements)
        new=paths(floor,current)
        changes=severe(origin,old,new)
        if guard:
            assert not changes
        commits.append({"id":ident,"metrics":independent(floor,current),"severe":changes})
        prior,old=current,new
    assert prior==after and len(commits)==record["work"]["accepted"]
    assert len(vetoes)==len(detail["guards"])==detail["veto"].get("safeguard",0)
    assert len(commits)==len(detail["gains"])==len(detail["ranks"])
    assert all(score>=POLICY.minimum for score in detail["gains"])
    return {"commits":commits,"vetoes":vetoes,"routes":[(k,v,old[k]) for k,v in sorted(origin.items())]}


def verify() -> Row:
    counts:Counter[str]=Counter()
    missed:list[Row]=[]
    for stage,seeds,variants in (("primary",COHORT,(0,)),("held",HELD,(0,)),
                                 ("replication",REPLICATION_SEEDS,REPLICATES)):
        for seed in seeds:
            tower=architecture(seed)
            for variant in variants:
                sets={m:read(record_path(stage,seed,m,variant))["floors"] for m in MODES}
                archive={}
                if stage=="primary":
                    sets["fixed"]=read(record_path("fixed",seed,"D"))["floors"]
                    archive={m:read(study.record_path("primary",seed,m))["floors"] for m in ("A","D","E")}
                    archive["fixed"]=read(study.record_path("fixed",seed,"D"))["floors"]
                traces:Row={}
                for level,control in sets["A"].items():
                    floor,intent=plan(tower,seed,int(level))
                    originals={int(i):unpack_room(r["room"]) for i,r in control["rooms"].items()}
                    for mode,outputs in sets.items():
                        data=outputs[level]
                        rooms={int(i):unpack_room(r["room"]) for i,r in data["rooms"].items()}
                        assert set(rooms)==set(intent)
                        audit(FurnishedFloor(floor,rooms))
                        counts["floors"]+=1
                        game=data["game"]
                        n=sum(game["offered"].values())-sum(game["reached"].values())
                        if n:
                            failures=unreachable(tower.levels[int(level)-1],floor,rooms)
                            assert len(failures)==n
                            missed.extend(dict(row,stage=stage,seed=seed,mode=mode,level=int(level),variant=variant)
                                          for row in failures)
                        for rid,room in rooms.items():
                            row=data["rooms"][str(rid)]
                            assert room.intended==intent[rid]
                            assert room.seed==room_seed(GenerationSeeds(seed),int(level),rid,variant=variant)
                            counts[stage+"_"+mode]+=1
                            if mode in archive:
                                assert row["room"]==archive[mode][level]["rooms"][str(rid)]["room"]
                                counts["archive_"+mode]+=1
                            m=row["metrics"]
                            assert m["crowded_open"]==int(m["area"]>=49 and m["excess"]>.3 and m["remote"]/m["area"]>=.3)
                            if mode in ("E","F","F+","fixed"):
                                before=originals[rid]
                                assert row["room"]["groups"]==control["rooms"][str(rid)]["room"]["groups"]
                            elif mode=="D":
                                before=replace(room,placements=unpack_items(rid,row["prior"]["items"]))
                            else:
                                continue
                            if mode in ("F","F+"):
                                trace=transactions(floor,before,room,row,mode=="F+")
                                counts[mode+"_steps"]+=len(trace["commits"])
                                counts["verified_vetoes"]+=len(trace["vetoes"])
                                if stage=="primary":
                                    traces.setdefault(f"{level}/{rid}",{})[mode]=trace
                            else:
                                counts[mode+"_steps"]+=checkpoints(floor,before,room,row)
                                if stage=="primary":
                                    initial,final=paths(floor,before),paths(floor,room)
                                    traces.setdefault(f"{level}/{rid}",{})[mode]={"routes":[(pair,v,final[pair]) for pair,v in sorted(initial.items())]}
                if stage=="primary":
                    write(REVEAL/"traces"/f"{seed}.json.gz",traces)
                print("Verified",stage,seed,variant,flush=True)
    return {"counts":dict(counts),"unreachable":missed}


def replay() -> int:
    count=0
    for seed in REPLICATION_SEEDS:
        tower=architecture(seed)
        rows={m:read(record_path("primary",seed,m))["floors"] for m in MODES}
        for level in reversed(LEVELS):
            floor,intent=plan(tower,seed,level)
            for rid,vector in reversed(list(intent.items())):
                for mode in MODES:
                    expected=unpack_room(rows[mode][str(level)]["rooms"][str(rid)]["room"])
                    actual,_=furnish(floor,rid,vector,expected.seed,mode)
                    assert actual==expected
                    count+=1
    for case,matched in zip(CHALLENGES,read(DATA/"stress.json.gz")):
        _,floor=case.build()
        fixed=study.fixture(case,floor)
        for row in matched:
            mode=row["mode"]
            actual,_=furnish(floor,1,case.demand,case.seed,mode,fixed)
            assert actual==unpack_room(row["room"])
            if mode in ("F","F+"):
                before=replace(actual,placements=unpack_items(1,row["prior"]["items"]))
                transactions(floor,before,actual,row,mode=="F+")
            count+=1
    return count


def main() -> None:
    check_lock()
    result=verify()
    result["replays"]=replay()
    result["hashes"]={str(p.relative_to(REVEAL)):sha256(p.read_bytes()).hexdigest()
                      for folder in (DATA,REVEAL/"traces") for p in sorted(folder.glob("*.json.gz"))}
    (REVEAL/"verification.json").write_text(json.dumps(result,indent=2))
    print("Physical records, accepted moves, vetoes and replays verified.")


if __name__=="__main__":
    main()
