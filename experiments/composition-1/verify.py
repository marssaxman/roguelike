"""Replay checks, diagnostic probes and offline gallery validation."""
from __future__ import annotations

import base64
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from time import perf_counter_ns
from types import FrameType
from typing import Any, cast

import numpy as np
from PIL import Image

from cases import COHORT, STRESS, REPLICATES, architecture, plan, prescribed, scaling
from doors import install_doors
from engine import Engine
import entity_factories
from furnishing import FurnishedFloor, FurnishedRoom, room_seed, furnish_floor
from furnishing.catalogue import RoomCatalogue
from furnishing_checks import audit
from game_map import GameMap
from generation_seeds import GenerationSeeds
from household.casting import CAST
from household.environment import Routes, build_environment
from household.motivation import HUMANOID, Activity
from household.population import create_resident
from layout import MODES, generate, unpack_room
from measure import ROOT, DATA, read, write
from metrics import inventory
from run import check_lock, REPLICATION_SEEDS, LEVELS

Row = dict[str, Any]


def records(seed: int, mode: str, stage: str = "primary", variant: int = 0) -> Row:
    suffix = f"-{variant}" if variant else ""
    result: Row = read(DATA / f"{stage}-{seed}-{mode}{suffix}.json.gz")
    return cast(Row, result["floors"])


def paired() -> Row:
    """Verify every complete paired input and output, including fixed cases."""
    n = floors = fixed = 0
    hashes = {}
    for seed in COHORT:
        base = architecture(seed)
        for stage in ("primary","fixed"):
            for mode in MODES:
                if stage=="fixed" and mode=="A":
                    continue
                path = DATA / f"{stage}-{seed}-{mode}.json.gz"
                hashes[path.name] = sha256(path.read_bytes()).hexdigest()
        for level in range(1,11):
            floor, assignments = plan(base,seed,level)
            first = records(seed,"A")[str(level)]["rooms"]
            controls = {int(r):unpack_room(row["room"]) for r,row in first.items()}
            assert set(controls)==set(assignments)
            for stage in ("primary","fixed"):
                for mode in MODES:
                    if stage=="fixed" and mode=="A":
                        continue
                    rows = records(seed,mode,stage)[str(level)]["rooms"]
                    rooms = {int(r):unpack_room(row["room"]) for r,row in rows.items()}
                    assert set(rooms) == set(assignments)
                    for rid,room in rooms.items():
                        assert room.intended==assignments[rid]
                        assert room.seed==room_seed(GenerationSeeds(seed),level,rid)
                        if stage=="fixed":
                            assert inventory(room)==inventory(controls[rid])
                            fixed += 1
                        else:
                            n += 1
                    audit(FurnishedFloor(floor,rooms))
                    floors += 1
    return {"paired_rooms":n,"fixed_alternatives":fixed,"audited_floors":floors,"hashes":hashes}


def replay() -> Row:
    """Replay in reverse order, including the original production entry point."""
    count = 0
    for seed in (42,109):
        base = architecture(seed)
        for level in reversed(LEVELS):
            floor, assignments = plan(base,seed,level)
            for mode in MODES:
                expected = records(seed,mode)[str(level)]["rooms"]
                for rid,vector in reversed(list(assignments.items())):
                    room,_=generate(floor,rid,vector,room_seed(GenerationSeeds(seed),level,rid),mode)
                    assert room == unpack_room(expected[str(rid)]["room"])
                    count += 1
                if mode=="A":
                    control=furnish_floor(floor,GenerationSeeds(seed),level,room_order=sorted(assignments,reverse=True))
                    assert all(control.rooms[r]==unpack_room(expected[str(r)]["room"]) for r in assignments)
    for i,matched in enumerate(read(DATA/"stress.json.gz")):
        case=STRESS[i]
        _, floor=case.build()
        for row in matched:
            room,_=generate(floor,1,case.demand,case.seed,row["mode"],fixed=prescribed(case,floor))
            assert room==unpack_room(row["room"])
            count += 1
    return {"reverse_and_stress_replays":count}


def check_replications() -> int:
    count = 0
    for seed in REPLICATION_SEEDS:
        base = architecture(seed)
        for level in LEVELS:
            _, plans = plan(base,seed,level)
            for variant in REPLICATES:
                for mode in MODES:
                    rows=records(seed,mode,"replication",variant)[str(level)]["rooms"]
                    assert set(map(int,rows))==set(plans)
                    for rid,vec in plans.items():
                        room=unpack_room(rows[str(rid)]["room"])
                        assert room.intended==vec
                        assert room.seed==room_seed(GenerationSeeds(seed),level,rid,variant=variant)
                        count += 1
    return count


def use_samples() -> list[Row]:
    """Follow real paths onto seats and beds on an otherwise empty floor."""
    result = []
    base = architecture(42)
    for level in (1,5,8):
        floor,_=plan(base,42,level)
        for mode in MODES:
            rows=records(42,mode)[str(level)]["rooms"]
            rooms={int(r):unpack_room(row["room"]) for r,row in rows.items()}
            engine=Engine(deepcopy(entity_factories.player),np.random.default_rng(3))
            game=GameMap(engine,base.levels[level-1],furnished_rooms=rooms)
            install_doors(game)
            engine.activate_floor(game)
            game.household_environment=env=build_environment(game,FurnishedFloor(floor,rooms))
            appearance=CAST[0]
            origin=min(p for p in floor.analysis.rooms[floor.analysis.arrival_room].tiles
                       if game.walkable[p] and p not in floor.landings)
            actor=create_resident(game,origin,appearance.roles[0],appearance,HUMANOID,
                                  HUMANOID.sample(np.random.default_rng(5)),np.random.default_rng(6))
            assert actor.ai is not None
            for activity in (Activity.EAT,Activity.READ,Activity.SLEEP,Activity.REST):
                destinations = [op for op in env.opportunities if op.activity==activity and op.seat is not None]
                if not destinations:
                    continue
                actor.place(*origin)
                routes=Routes(actor)
                near=[(route[0],op.position,route[1],op) for op in destinations
                      if (route:=routes.approach(op.position)) is not None]
                if not near:
                    continue
                ticks,target,approach,option=min(near,key=lambda v:v[:3])
                steps=routes.path(target,approach)
                for point in steps:
                    actor.ai.follow_step(point)
                    if (actor.x,actor.y)!=point: # Opening a closed door takes a turn.
                        actor.ai.follow_step(point)
                    assert (actor.x,actor.y)==point
                assert option.valid(game) and target==(actor.x,actor.y)
                result.append({"mode":mode,"level":level,"activity":activity.value,"target":target,
                               "steps":len(steps),"predicted_ticks":ticks})
    return result


def profile() -> list[Row]:
    """Separate, instrumented catalogue probes. No profiler in timed workers."""
    results=[]
    for case in (scaling()[2],scaling()[-1]):
        _,floor=case.build()
        for mode in MODES:
            starts: dict[int,int] = {}
            counts: Counter[str] = Counter()
            def callback(frame: FrameType, event: str, arg: Any) -> None:
                if frame.f_code is not RoomCatalogue.compile.__code__:
                    return
                if event=="call":
                    cat=frame.f_locals["self"]
                    key=(frame.f_locals["kind"],frame.f_locals["size"])
                    if key in cat.partitions:
                        counts["reuse"]+=1
                    else:
                        counts["build"]+=1
                        starts[id(frame)]=perf_counter_ns()
                elif event=="return" and id(frame) in starts:
                    counts["compile_ns"]+=perf_counter_ns()-starts.pop(id(frame))
                    counts["candidates"]+=len(arg.candidates)
            sys.setprofile(callback)
            try:
                room,work=generate(floor,1,case.demand,case.seed,mode)
            finally:
                sys.setprofile(None)
            results.append({"case":case.name,"mode":mode,**counts,"extra_hits":work.hits,
                            "objects":len(room.placements)})
    return results


def check_galleries() -> Row:
    mapping = json.loads((ROOT/"reveal"/"mapping.json").read_text())
    totals: Counter[str] = Counter()
    for name,cases in mapping.items():
        text=(ROOT/f"blind-{name}.html").read_text()
        payload=json.loads(text.split('id="assets">',1)[1].split("</script>",1)[0])
        assert set(cases)=={card["id"] for card in payload["cases"]}
        assert len(cases)==len(payload["cases"])
        assert len(payload["legend"])==14
        for card in payload["cases"]:
            assert set(card)=={"id","w","h","views","protected"}
            assert len(card["views"])==4
            assert sorted(cases[card["id"]]["order"])==list(MODES)
            for view in card["views"]:
                assert set(view)=={"info","clear","png"}
                assert not set(map(int,view["info"])) & set(view["clear"])
                with Image.open(BytesIO(base64.b64decode(view["png"],validate=True))) as picture:
                    assert picture.size==(card["w"]*32,card["h"]*32)
                    assert not picture.info
                    picture.load()
                    totals[name]+=1
    return dict(totals)


def main() -> None:
    check_lock()
    report=paired()
    report.update(replay())
    report["replicated_rooms"]=check_replications()
    report["use_samples"]=use_samples()
    report["catalogue_probes"]=profile()
    report["gallery_images"]=check_galleries()
    (ROOT/"reveal"/"verification.json").write_text(json.dumps(report,indent=2))
    print("Paired input, inventory, physical, replay, route, art and gallery checks passed.")


if __name__=="__main__":
    main()
