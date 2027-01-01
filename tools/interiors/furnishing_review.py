"""Blind review of prestige-sensitive furniture acquisition, scale and accessories."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
from random import Random
import sys
from time import perf_counter_ns
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import art
import gallery
from floor_analysis import analyze_floor
from furnishing import (AssemblyKind, FurnishedFloor, FurnishedRoom, InventorySettings, Kind, RoomGraph,
                        allocate_activities, analyze_exposure, furnish_room, plan_prestige, prepare_floor, room_seed)
from furnishing.activities import ACTIVITIES
from furnishing.assemblies import groups_for, requested_cabinets
from furnishing.assessment import assess_room
from furnishing.floor import physical_placement
from furnishing.geometry import RECTANGULAR_SIZES, area_of, size_of
from furnishing.inventory import OFFERING_KINDS, cabinet_rng
from generation_seeds import GenerationSeeds, Stream, nonnegative_int, parse_seed
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from maze.towermap import TowerMap


METHODS = "ABCD"
BANDS = ("All", "Low", "Middle", "High")


def furnish_story(building: TowerMap, seeds: GenerationSeeds, n: int
                  ) -> tuple[dict[str, FurnishedFloor], dict[str, dict[int, int]]]:
    analysis = analyze_floor(building.levels[n-1], exterior_door=building.exterior_door if n == 1 else None)
    floor = prepare_floor(analysis)
    exposure = analyze_exposure(RoomGraph.from_floor(analysis))
    intended = allocate_activities(exposure, seeds, n)
    prestige = plan_prestige(analysis, exposure, intended, seeds, n)
    floors = {m: FurnishedFloor(floor, {}) for m in METHODS}
    elapsed: dict[str, dict[int, int]] = {m: {} for m in METHODS}
    for i, r in enumerate(sorted(intended)):
        p, seed = prestige[r], room_seed(seeds, n, r)
        # Rotate which method runs first so room-local caches don't always warm up on A.
        start = i % len(METHODS)
        for m in METHODS[start:] + METHODS[:start]:
            settings = InventorySettings(intended[r], seed, selection_prestige=p if m in "BD" else .5,
                                         generosity_prestige=p if m in "CD" else .5)
            before = perf_counter_ns()
            layout, stop = furnish_room(floor, r, settings, retain_decisions=False)
            elapsed[m][r] = perf_counter_ns() - before
            floors[m].rooms[r] = FurnishedRoom(r, intended[r], p, seed,
                                                tuple(map(physical_placement, layout.placements)),
                                                layout.assemblies, stop.reason)
    return floors, elapsed


def measures(floor: FurnishedFloor, r: int, method: str, elapsed: int) -> Counter[str]:
    room = floor.rooms[r]
    area = len(floor.architecture.analysis.rooms[r].tiles)
    occupied = sum(area_of(p.offering) for p in room.placements)
    realized = assess_room(floor, r)
    counts = Counter(rooms=1, area=area, occupied=occupied, clear=realized.affordances.reachable_clear,
                     objects=len(room.placements), empty=int(not room.placements),
                     crowded=int(occupied >= .4 * area), ns=elapsed)
    for activity, capacity in zip(ACTIVITIES, realized.capacities):
        counts["capacity " + activity] = capacity

    assemblies = {a.members[0]: a.kind.value for a in room.assemblies}
    for group in groups_for(room.placements, room.assemblies):
        primary = group[0].offering
        # A sleeping acquisition with no attached cabinets has no assembly record.
        offering = AssemblyKind.SLEEPING.value if primary.kind is Kind.BED else assemblies.get(primary.id, primary.kind.value)
        counts["acquire " + offering] += 1
        counts["acquisitions"] += 1
        if primary.kind is Kind.BED:
            # Replay only the independent request, without instrumenting placement or reflow.
            draw = cabinet_rng(room.seed, primary.id).random()
            counts["requested"] += requested_cabinets(room.prestige if method in "CD" else .5, draw)
            counts["attached"] += len(group)-1
            counts[f"bedside {len(group)-1}"] += 1
    for item in room.placements:
        kind = item.offering.kind.value
        w, h = size_of(item.offering)
        counts[kind] += 1
        counts["area " + kind] += w*h
        counts[f"{kind} {w}×{h}"] += 1
    return counts


def layout_key(room: FurnishedRoom) -> frozenset[frozenset[tuple[object, ...]]]:
    """Compare physical groups, ignoring acquisition order, IDs and craftsmanship."""
    return frozenset(frozenset((p.offering.kind, size_of(p.offering), p.site) for p in group)
                     for group in groups_for(room.placements, room.assemblies))


def review(seeds: GenerationSeeds, blind_seed: int) -> dict[str, Any]:
    building = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    totals = {band: {m: Counter[str]() for m in METHODS} for band in BANDS}
    matches = {band: Counter[str]() for band in BANDS}
    levels, orders = [], []
    for n, level in enumerate(building.levels, 1):
        floors, elapsed = furnish_story(building, seeds, n)
        plan = gallery.architecture(building, seeds, n, floors["A"])
        order = list(METHODS)
        Random(f"furnishing-review:{blind_seed}:{seeds.seed}:{n}").shuffle(order)
        orders.append(order)
        plan["furniture"] = {}
        for r, room in plan["rooms"].items():
            room["options"] = {}
            bands = ("All", "Low" if room["prestige"] < .35 else "Middle" if room["prestige"] < .65 else "High")
            keys = {m: layout_key(f.rooms[r]) for m, f in floors.items()}
            for m, floor in floors.items():
                counts = measures(floor, r, m, elapsed[m][r])
                for band in bands:
                    totals[band][m].update(counts)
            for a, b in combinations(METHODS, 2):
                for band in bands:
                    matches[band][a+b] += int(keys[a] == keys[b])
        for option, m in enumerate(order, 1):
            images, pieces = gallery.furniture_view(level, floors[m])
            plan["furniture"][option] = images["prestige"]
            for r, groups in pieces.items():
                plan["rooms"][r]["options"][option] = groups
        levels.append(plan)

    sizes = {k.value: [f"{w}×{h}" for w, h in sizes] for k, sizes in RECTANGULAR_SIZES.items()}
    return dict(seed=seeds.seed, variant=seeds.decoration_variant, blindSeed=blind_seed,
                pitch=art.PITCH, samples=gallery.samples(), levels=levels,
                reveal=dict(orders=orders, totals=totals, matches=matches, sizes=sizes,
                            offerings=[k.value for k in OFFERING_KINDS], activities=ACTIVITIES))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=parse_seed, default=42)
    parser.add_argument("--decoration-variant", type=nonnegative_int, default=0)
    parser.add_argument("--blind-seed", type=parse_seed, default=731)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    path = args.output or Path(f"/tmp/bob-furnishing-prestige-{args.seed}.html")
    data = review(GenerationSeeds(args.seed, args.decoration_variant), args.blind_seed)
    gallery.write_gallery(path, "furnishing_review.html", data)


if __name__ == "__main__":
    main()
