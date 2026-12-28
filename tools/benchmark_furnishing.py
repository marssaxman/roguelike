"""Measure headless tower furnishing and check physical placement and circulation."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from floor_analysis import analyze_floor
from furnishing import FurnishedFloor, allocate_activities, furnish_floor, occupied_tiles, prepare_floor
from furnishing.activities import ACTIVITIES
from furnishing.assessment import assess_room
from furnishing_checks import audit
from generation_seeds import GenerationSeeds, Stream, parse_seed
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower


def summarize(floors: list[FurnishedFloor]) -> dict[str, Any]:
    rooms = [room for floor in floors for room in floor.rooms.values()]
    capacities = [assess_room(floor, rid).capacities for floor in floors for rid in floor.rooms]
    for floor in floors:
        audit(floor)
    return {
        "rooms": len(rooms),
        "empty_rooms": sum(not room.placements for room in rooms),
        "objects": sum(len(room.placements) for room in rooms),
        "assemblies": sum(len(room.assemblies) for room in rooms),
        "interior_tiles": sum(len(room.tiles) for floor in floors for room in floor.architecture.analysis.rooms.values()),
        "occupied_tiles": sum(len(occupied_tiles(item.site)) for room in rooms for item in room.placements),
        "capacity": dict(zip(ACTIVITIES, map(sum, zip(*capacities)))),
    }


def one_tower(seed: int, *, timing_only: bool = False) -> dict[str, Any]:
    seeds = GenerationSeeds(seed)
    start = perf_counter()
    base = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    geometry = perf_counter() - start
    analysis = planning = local = 0.
    floors = []
    for level, basemap in enumerate(base.levels, 1):
        before = perf_counter()
        exterior = base.exterior_door if level == 1 else None
        floor = prepare_floor(analyze_floor(basemap, exterior_door=exterior))
        analyzed = perf_counter()
        assignments = allocate_activities(floor.analysis, seeds, level)
        planned = perf_counter()
        floors.append(furnish_floor(floor, seeds, level, assignments=assignments))
        analysis += analyzed - before
        planning += planned - analyzed
        local += perf_counter() - planned
    result = {"seed": seed, "seconds": perf_counter() - start, "geometry": geometry,
              "analysis": analysis, "planning": planning, "local": local}
    if not timing_only:
        result.update(summarize(floors))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=parse_seed, nargs="+", default=[42])
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--timing-only", action="store_true", help="Skip physical checks and activity assessment")
    parser.add_argument("--output", type=Path, help="Write JSON to this file instead of stdout")
    args = parser.parse_args()
    results = [one_tower(seed, timing_only=args.timing_only)
               for seed in args.seeds for _ in range(args.repetitions)]
    report = json.dumps(results, indent=2)
    if args.output:
        args.output.write_text(report + "\n")
    else:
        print(report)


if __name__ == "__main__":
    main()
