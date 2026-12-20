"""Batch execution, cache and compact experiment records."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Any
import json

from activity_lab.allocation import Condition
from activity_lab.experiment import (
    DENSITY, ENGINE_REVISION, ENGINE_FINGERPRINT, ENVIRONMENT, CACHE_SCHEMA, MIX, PARAMETERS, PRIMARY, ROOM_SAMPLE,
    Case, architecture, allocate_floor, cache_key, demands, fingerprint, generate_room, room_seed,
    vector, canonical, json_bytes,
)
from generation_seeds import GENERATOR_REVISION


def primary_cases() -> list[Case]:
    return [Case(seed, floor, condition) for seed, floor in PRIMARY for condition in Condition]


def build_records(cases: list[Case], cache: Path, workers: int = 4) -> dict[str, Any]:
    start = perf_counter()
    cache.mkdir(parents=True, exist_ok=True)
    floors = {(seed, floor): architecture(seed, floor).floor for seed, floor in
              sorted({(c.tower_seed, c.floor) for c in cases})}
    hashes = {key: fingerprint(floor) for key, floor in floors.items()}
    work = {}
    records = {}
    for case in cases:
        key = case.tower_seed, case.floor
        floor = floors[key]
        allocation = allocate_floor(floor.analysis, case)
        areas = {i: len(r.tiles) for i, r in sorted(floor.analysis.rooms.items())}
        rooms = {}
        for rid, row in allocation.matrix.items():
            activities = vector(row)
            seed = room_seed(case, rid)
            identity = cache_key(hashes[key], rid, activities, seed)
            work[identity] = (floor, rid, activities, seed)
            rooms[str(rid)] = {"intended": list(activities), "room_seed": seed, "cache_key": identity}
        records[case.key] = {"case": canonical(asdict(case)), "totals": demands(areas), "rooms": rooms,
                             "draws": allocation.draws, "quantities": allocation.quantities,
                             "floor_fingerprint": hashes[key]}
    cached = {key: json.loads((cache/(key+".json")).read_text()) for key in work if (cache/(key+".json")).exists()}
    pending = {key: args for key, args in work.items() if key not in cached}
    print(f"{len(cases)} floors; {sum(len(r['rooms']) for r in records.values())} room instances; "
          f"{len(work)} unique room inputs; {len(cached)} cached", flush=True)
    completed = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(generate_room, *args): key for key, args in pending.items()}
        for future in as_completed(futures):
            identity = futures[future]
            result = future.result()
            # Atomic per-room writes allow restarting a stopped run.
            path = cache / (identity+".json")
            temporary = cache / (identity+".tmp")
            temporary.write_bytes(json_bytes(result))
            temporary.replace(path)
            cached[identity] = result
            completed += 1
            if completed % 5 == 0 or completed == len(pending):
                print(f"Completed {completed}/{len(pending)} unique room inputs; {perf_counter()-start:.1f}s elapsed", flush=True)
    for record in records.values():
        for room in record["rooms"].values():
            room.update(cached[room["cache_key"]])
    return {"engine_revision": ENGINE_REVISION, "engine_fingerprint": ENGINE_FINGERPRINT, "environment": ENVIRONMENT,
            "cache_schema": CACHE_SCHEMA, "generator_revision": GENERATOR_REVISION,
            "parameters": asdict(PARAMETERS), "density": DENSITY, "mixture": MIX,
            "allocation_seeds": sorted({case.allocation_seed for case in cases}), "primary_room_sample": ROOM_SAMPLE, "cases": records,
            "timing": {"unique_rooms": len(work), "cached_rooms": len(work)-len(pending),
                       "wall_seconds": perf_counter()-start, "workers": workers}}
