"""Timing and verification for one matched worker. Run from the repository root."""
from __future__ import annotations

import gzip
import json
import resource
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from time import perf_counter_ns
from typing import Any

import numpy as np

from art_pack import BUNDLED
from cases import Case, architecture, plan, prescribed
from doors import install_doors
from engine import Engine
import entity_factories
from floor_analysis import analyze_floor
from furnishing import FurnishedFloor, FurnishedRoom, FurnishingFloor, furnish_floor, room_seed
from furnishing.activities import ActivityVector
from furnishing.assessment import assess_activities
from furniture_art import furniture_frames
from game_map import GameMap
from generation_seeds import GenerationSeeds
from household.environment import Routes, build_environment
from maze.basemap import BaseMap
from metrics import verify_floor, inventory, evaluate
from layout import Work, generate, pack_room, unpack_room

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "reveal" / "data"
Row = dict[str, Any]


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()
    temporary = path.with_suffix(".part")
    temporary.write_bytes(gzip.compress(payload, compresslevel=5, mtime=0))
    temporary.replace(path)


def read(path: Path) -> Any:
    return json.loads(gzip.decompress(path.read_bytes()))


def work_row(work: Work) -> Row:
    return {k:v for k,v in vars(work).items() if k not in ("trace", "prior")}


def game_checks(base: BaseMap, furnished: FurnishedFloor) -> Row:
    """Probe real household destinations on an otherwise unoccupied floor."""
    engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(0))
    game = GameMap(engine, base, furnished_rooms=furnished.rooms)
    install_doors(game)
    engine.activate_floor(game)
    engine.player.place(*furnished.architecture.analysis.arrival, game)
    engine.update_fov()
    game.household_environment = env = build_environment(game, furnished)
    frames = furniture_frames(BUNDLED, furnished.rooms, {r.id:r.tiles() for r in base.rooms})
    assert frames.keys() == game.furniture_at.keys()
    assert all(not game.walkable[p] and game.terrain_walkable[p] for p in frames)
    assert set(game.furniture_by_id) == {(p.site.room_id,p.offering.id) for p in furnished.placements}
    routes = Routes(engine.player)
    offered: Counter[str] = Counter()
    reached: Counter[str] = Counter()
    for op in env.opportunities:
        if op.furnishing is None:
            continue
        key = op.activity.value
        offered[key] += 1
        if op.valid(game) and routes.approach(op.position) is not None:
            reached[key] += 1
    return {"offered":dict(offered), "reached":dict(reached), "frames":len(frames)}


def decorate(base: BaseMap, furnished: FurnishedFloor, rows: dict[int, Row]) -> Row:
    metrics = verify_floor(furnished)
    for rid, record in rows.items():
        room = furnished.rooms[rid]
        assert unpack_room(record["room"]) == room
        record["metrics"] = metrics[rid]
        prior = record.pop("prior", None)
        if prior is not None:
            assert inventory(prior) == inventory(room)
            before = evaluate(furnished.architecture, prior) if prior != room else metrics[rid]
            assert all(x>=y for x,y in zip(metrics[rid]["capacity"], before["capacity"]))
            record["prior"] = {"metrics":before, "items":pack_room(prior)["items"]}
    return game_checks(base, furnished)


def room_run(floor: FurnishingFloor, rid: int, intent: ActivityVector, seed: int, mode: str,
             fixed: FurnishedRoom | None = None) -> tuple[FurnishedRoom, Row]:
    start = perf_counter_ns()
    room, work = generate(floor, rid, intent, seed, mode, fixed=fixed)
    elapsed = perf_counter_ns()-start
    return room, {"ns":elapsed, "work":work_row(work), "prior":work.prior}


def run_tower(seed: int, mode: str, levels: tuple[int,...] = tuple(range(1,11)),
              variant: int = 0, fixed: bool = False) -> Row:
    seeds = GenerationSeeds(seed)
    control: Row = read(DATA / f"primary-{seed}-A.json.gz") if fixed else {}
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    start = perf_counter_ns()
    tower = architecture(seed)
    geometry_ns = perf_counter_ns()-start
    floors: dict[int, Row] = {}
    for level in levels:
        begin = perf_counter_ns()
        floor, plans = plan(tower, seed, level)
        planner_ns = perf_counter_ns()-begin
        inputs = {r:unpack_room(row["room"]) for r,row in control["floors"][str(level)]["rooms"].items()} if fixed else {}
        rooms = {}
        rows = {}
        for rid, intent in plans.items():
            local_seed = room_seed(seeds,level,rid,variant=variant)
            original = inputs.get(str(rid))
            room, row = room_run(floor,rid,intent,local_seed,mode,original)
            rooms[rid] = room
            rows[rid] = row
        floors[level] = {"furnished":FurnishedFloor(floor,rooms),"rooms":rows,
                         "ns":perf_counter_ns()-begin,"planner_ns":planner_ns}
    elapsed = perf_counter_ns()-start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Exact physical comparison, record packing, assessment and all
    # independent checks take place after the whole-tower clock stops.
    for level, record in floors.items():
        furnished = record.pop("furnished")
        if mode == "A" and not fixed:
            control_floor = furnish_floor(furnished.architecture, seeds, level, furnishing_variant=variant)
            assert control_floor == furnished
        for rid, room in furnished.rooms.items():
            row = record["rooms"][rid]
            row["room"] = pack_room(room)
            if fixed:
                original = unpack_room(control["floors"][str(level)]["rooms"][str(rid)]["room"])
                assert inventory(original) == inventory(room)
                assert (original.intended,original.seed) == (room.intended,room.seed)
                assert all(x>=y for x,y in zip(assess_activities(furnished.architecture,rid,room.placements).capacities,
                                               assess_activities(furnished.architecture,rid,original.placements).capacities))
                row["changed"] = room != original
        record["game"] = decorate(tower.levels[level-1], furnished, record["rooms"])
    return {"seed":seed, "mode":mode, "variant":variant, "fixed":fixed, "ns":elapsed,
            "geometry_ns":geometry_ns, "peak_kib":peak, "initial_kib":before, "floors":floors}


def run_case(case: Case, mode: str, repetitions: int = 1) -> Row:
    base, floor = case.build()
    original = prescribed(case,floor)
    times = []
    for _ in range(repetitions):
        room, row = room_run(floor, 1,case.demand,case.seed,mode,original)
        times.append(row["ns"])
    if original:
        assert inventory(room) == inventory(original)
    row.update(room=pack_room(room), times=times, case=asdict(case), mode=mode)
    row["game"] = decorate(base,FurnishedFloor(floor,{1:room}),{1:row})
    return row


def warmup(mode: str) -> None:
    base = architecture(73)
    floor, plans = plan(base,73,8)
    for rid,intent in plans.items():
        generate(floor,rid,intent,room_seed(GenerationSeeds(73),8,rid),mode)


def sample_allocations(case: Case, mode: str) -> Row:
    import tracemalloc
    _, floor = case.build()
    tracemalloc.start()
    room, work = generate(floor,1,case.demand,case.seed,mode)
    retained, peak = tracemalloc.get_traced_memory()
    snapshot = tracemalloc.take_snapshot()
    tracemalloc.stop()
    return {"case":case.name, "mode":mode, "retained":retained, "peak":peak,
            "live_blocks":sum(s.count for s in snapshot.statistics("filename")),
            "objects":len(room.placements), "work":work_row(work)}
