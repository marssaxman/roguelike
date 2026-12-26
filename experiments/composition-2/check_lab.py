"""Check saved layouts, exposure, archived controls, scripts and gallery payloads."""
from __future__ import annotations

import base64
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from typing import Any

import numpy as np
from PIL import Image

from cases import COHORT, REPLICATES, architecture, plan
from doors import install_doors
from engine import Engine
import entity_factories
from furnishing import FurnishedFloor, FurnishedRoom, FurnishingFloor, Kind, RectSite, occupied_tiles, room_seed
from furnishing.assessment import assess_activities
from furnishing_checks import audit
from game_map import GameMap
from generation_seeds import GenerationSeeds
from household.environment import Routes, build_environment
from gallery import hover
from layout import MOVE_LIMIT, group_items, pack_items, unpack_items, unpack_room, with_groups
from measure import DATA as ARCHIVE, read
from metrics import inventory
from selective import POLICY
from review import ordinary, stress
from study import (
    CHALLENGES, DATA, HELD, LEVELS, MODES, REPLICATION_SEEDS, REVEAL, ROOT, Row,
    check_lock, fixture, furnish, record_path,
)


def protected(floor:FurnishingFloor, before:FurnishedRoom, after:FurnishedRoom) -> None:
    assert inventory(before)==inventory(after)
    assert (before.intended,before.seed,before.stop_reason)==(after.intended,after.seed,after.stop_reason)
    uses=assess_activities(floor,before.room_id,before.placements)
    final=assess_activities(floor,after.room_id,after.placements)
    assert all(a<=b for a,b in zip(uses.capacities,final.capacities))
    for a,b in zip(group_items(before.placements,before.assemblies),group_items(after.placements,after.assemblies)):
        old,new=a[0].site,b[0].site
        for p,q in zip(a[1:],b[1:]):
            idx=p.offering.id
            assert p.offering.kind==q.offering.kind==Kind.CHAIR
            if uses.affordances.uses[idx].seated:
                assert final.affordances.uses[idx].seated
            dx,dy=p.site.position[0]-old.position[0],p.site.position[1]-old.position[1]
            if isinstance(old,RectSite) and isinstance(new,RectSite) and old.pose.width!=new.pose.width:
                dx,dy=old.pose.height-1-dy,dx
            assert q.site.position==(new.position[0]+dx,new.position[1]+dy)


def checkpoints(floor:FurnishingFloor, original:FurnishedRoom, result:FurnishedRoom, row:Row) -> int:
    """Both passes visit each group at most once, so the final poses recover each commit."""
    assert row["prior"]["items"]==pack_items(original.placements)
    groups=group_items(original.placements,original.assemblies)
    final={g[0].offering.id:g for g in group_items(result.placements,result.assemblies)}
    if "detail" in row:
        # Prescribed inventories have no acquisition catalogue to reuse.
        if original.stop_reason!="curated":
            assert row["work"]["builds"]==0
        visits=row["detail"]["visited"]
        assert len(visits)<=POLICY.visits
        assert row["work"]["checks"]<=POLICY.visits*POLICY.shortlist
        assert set(row["prior"]["metrics"]["headed"])<=set(row["metrics"]["headed"])
        assert all(pair in row["metrics"]["bedside"] for pair in row["prior"]["metrics"]["bedside"])
    else:
        # D's stable visit order is descending group area, including skipped lone chairs.
        ranked=sorted(groups,key=lambda g:-sum(len(occupied_tiles(p.site)) for p in g))
        visits=[g[0].offering.id for g in ranked[:MOVE_LIMIT]]
    assert len(set(visits))==len(visits)
    prior=original
    changes=0
    for ident in visits:
        index=next(i for i,g in enumerate(groups) if g[0].offering.id==ident)
        if groups[index]!=final[ident]:
            groups[index]=final[ident]
            step=with_groups(original,groups)
            audit(FurnishedFloor(floor,{step.room_id:step}))
            protected(floor,prior,step)
            prior=step
            changes+=1
    assert prior==result and changes==row["work"]["accepted"]
    return changes


def unreachable(base:Any, floor:FurnishingFloor, rooms:dict[int,FurnishedRoom]) -> list[Row]:
    eng=Engine(deepcopy(entity_factories.player),np.random.default_rng(0))
    game=GameMap(eng,base,furnished_rooms=rooms)
    install_doors(game)
    eng.activate_floor(game)
    eng.player.place(*floor.analysis.arrival,game)
    eng.update_fov()
    game.household_environment=env=build_environment(game,FurnishedFloor(floor,rooms))
    routes=Routes(eng.player)
    return [{"activity":op.activity.value,"room":op.furnishing.site.room_id,"target":op.position,
             "valid":op.valid(game),"exit":game.exit_location,
             "approaches":[[p,p in routes.blocked,int(routes.distances[p])]
                           for p,_ in routes.furniture_approaches.get(op.position,())]}
            for op in env.opportunities if op.furnishing and
            (not op.valid(game) or routes.approach(op.position) is None)]


def paired() -> Row:
    counts:Counter[str]=Counter()
    missed:list[Row]=[]
    for stage,seeds,variants in (("primary",COHORT,(0,)),("held",HELD,(0,)),
                                 ("replication",REPLICATION_SEEDS,REPLICATES)):
        for seed in seeds:
            tower=architecture(seed)
            for variant in variants:
                sets={m:read(record_path(stage,seed,m,variant))["floors"] for m in MODES}
                if stage=="primary":
                    sets["fixed"]=read(record_path("fixed",seed,"D"))["floors"]
                    old={m:read(ARCHIVE/f"primary-{seed}-{m}.json.gz")["floors"] for m in ("A","D")}
                    old["fixed"]=read(ARCHIVE/f"fixed-{seed}-D.json.gz")["floors"]
                for level,f in sets["A"].items():
                    floor,assignments=plan(tower,seed,int(level))
                    controls={int(i):unpack_room(r["room"]) for i,r in f["rooms"].items()}
                    for mode,outputs in sets.items():
                        data=outputs[level]
                        rooms={int(i):unpack_room(r["room"]) for i,r in data["rooms"].items()}
                        assert set(rooms)==set(assignments)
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
                            assert room.intended==assignments[rid]
                            assert room.seed==room_seed(GenerationSeeds(seed),int(level),rid,variant=variant)
                            counts[stage+"_"+mode]+=1
                            if stage=="primary" and mode in old:
                                assert row["room"]==old[mode][level]["rooms"][str(rid)]["room"]
                                counts["archive_"+mode]+=1
                            if mode in ("E","fixed"):
                                assert row["room"]["groups"]==f["rooms"][str(rid)]["room"]["groups"]
                                protected(floor,controls[rid],room)
                                counts[mode+"_steps"]+=checkpoints(floor,controls[rid],room,row)
                            elif mode=="D":
                                prior=replace(room,placements=unpack_items(rid,row["prior"]["items"]))
                                counts["D_steps"]+=checkpoints(floor,prior,room,row)
                            m=row["metrics"]
                            assert m["crowded_open"]==int(m["area"]>=49 and m["excess"]>.3 and m["remote"]/m["area"]>=.3)
                print("verified",stage,seed,variant,flush=True)
    return {"counts":dict(counts),"unreachable":missed}


def replay() -> int:
    checked=0
    for seed in REPLICATION_SEEDS:
        tower=architecture(seed)
        rows={m:read(record_path("primary",seed,m))["floors"] for m in MODES}
        for level in reversed(LEVELS):
            floor,plans=plan(tower,seed,level)
            for rid,intent in reversed(list(plans.items())):
                for m in MODES:
                    expected=unpack_room(rows[m][str(level)]["rooms"][str(rid)]["room"])
                    result,_=furnish(floor,rid,intent,expected.seed,m)
                    assert result==expected
                    checked+=1
    return checked+check_challenges()


def check_challenges() -> int:
    checked=0
    for case,matched in zip(CHALLENGES,read(DATA/"stress.json.gz")):
        _,floor=case.build()
        initial=fixture(case,floor)
        for row in matched:
            room,_=furnish(floor,1,case.demand,case.seed,row["mode"],initial)
            assert room==unpack_room(row["room"])
            if row["mode"]!="A":
                prior=replace(room,placements=unpack_items(1,row["prior"]["items"]))
                checkpoints(floor,prior,room,row)
            checked+=1
    return checked


def galleries() -> Row:
    mapping=json.loads((REVEAL/"mapping.json").read_text())
    challenges=read(DATA/"stress.json.gz")
    counts:Counter[str]=Counter()
    for name,cases in mapping.items():
        html=(ROOT/f"blind-{name}.html").read_text()
        template,assets=html.split('id="assets">',1)
        assert "<!--" not in html and "http:" not in template and "https:" not in template
        payload=json.loads(assets.split("</script>",1)[0])
        assert set(payload)=={"legend","cases"} and len(payload["legend"])==14
        assert set(cases)=={c["id"] for c in payload["cases"]}
        for card in payload["cases"]:
            assert set(card)=={"id","w","h","views","protected"}
            assert len(card["views"])==3
            reference=cases[card["id"]]
            assert sorted(reference["order"])==list(MODES)
            if reference["stage"]=="stress":
                index=reference["index"]
                scene=stress(index,challenges[index])
            else:
                scene=ordinary((reference["seed"],reference["level"],reference["room"] or 0),reference["stage"])
            bounds=scene.bounds()
            assert reference["crop"]==[bounds.left,bounds.top,card["w"],card["h"]]
            def cell(p:tuple[int,int]) -> int:
                return (p[1]-bounds.top)*bounds.width+p[0]-bounds.left
            assert card["protected"]==[cell(p) for p in sorted(scene.floor.approaches|scene.floor.landings)
                                       if bounds.contains(*p)]
            if name=="interventions":
                assert len({v["png"] for v in card["views"]})>=2
            for mode,view in zip(reference["order"],card["views"]):
                assert set(view)=={"info","clear","png"}
                info={}
                for rid,room in scene.rooms[mode].items():
                    info.update({str(cell(p)):label for p,label in hover(room,scene.floor.analysis.rooms[rid].tiles).items()})
                assert view["info"]==info
                assert view["clear"]==[cell(p) for p in sorted(scene.floor.walkable)
                                       if bounds.contains(*p) and str(cell(p)) not in info]
                assert not set(map(int,view["info"])) & set(view["clear"])
                with Image.open(BytesIO(base64.b64decode(view["png"],validate=True))) as image:
                    assert image.size==(card["w"]*32,card["h"]*32)
                    assert not image.info
                    image.load()
                counts[name]+=1
    return dict(counts)


def main() -> None:
    check_lock()
    result=paired()
    result["replays"]=replay()
    result["images"]=galleries()
    result["hashes"]={path.name:sha256(path.read_bytes()).hexdigest() for path in sorted(DATA.glob("*.json.gz"))}
    (REVEAL/"verification.json").write_text(json.dumps(result,indent=2))
    print("Archive, inventory, intermediate changes, circulation, replay and gallery checks passed.")


if __name__=="__main__":
    main()
