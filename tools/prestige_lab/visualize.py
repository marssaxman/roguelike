"""Build the offline room prestige visualizer from the project root."""
import argparse
import json
from math import log2
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from floor_analysis import analyze_floor
from furnishing import RoomGraph, allocate_activities, analyze_exposure
from furnishing.activities import ACTIVITIES
from generation_seeds import GenerationSeeds, Stream, parse_seed
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from maze.towermap import TowerMap


ACTIVITY = dict(cooking=-.20, eating=.03, reading=.04, writing=.02,
                sleeping=0., bathing=0., lounging=.22, storage=-.23)
DEFAULTS = dict(base=.48, activity=1., area=1., exposure=1., height=.11, chance=.15,
                strength=.43, door=.24, rounds=4)


def story(building: TowerMap, seeds: GenerationSeeds, number: int) -> dict[str, Any]:
    entrance = building.exterior_door if number == 1 else None
    analysis = analyze_floor(building.levels[number-1], exterior_door=entrance)
    graph = analyze_exposure(RoomGraph.from_floor(analysis))
    plan = allocate_activities(graph, seeds, number)

    rooms = []
    edges = []
    for r, exposure in zip(graph.rooms, graph.exposure.tolist()):
        room = analysis.rooms[r]
        (x, y), (right, bottom) = room.bounds
        w, h = right-x+1, bottom-y+1
        area = len(room.tiles)
        assert w*h == area  # The tower generator partitions each story into rectangles.
        total = sum(plan[r])
        mix = {a: v/total for a, v in zip(ACTIVITIES, plan[r])}
        rng = seeds.rng(Stream.DECORATION, floor=number, key=(1, r))
        rooms.append(dict(id=r, x=x, y=y, w=w, h=h, area=area, exposure=exposure, mix=mix,
                          activity=sum(v*ACTIVITY[a] for a, v in mix.items()),
                          size=.055*log2(area/42), traffic=.14*(exposure-.25),
                          normal=float(rng.standard_normal())))
        # Keep one copy of each opening, excluding the exterior door.
        for o in room.openings:
            if o.neighbor is not None and r < o.neighbor:
                edges.append(dict(a=r, b=o.neighbor, kind=o.kind, at=o.position, side=o.side))

    return dict(number=number, height=(number-1)/(TOWER_STORIES-1)-.5,
                rooms=rooms, edges=edges, entrance=entrance,
                arrival=analysis.arrival, up=analysis.destination)


def sample(seed: int) -> dict[str, Any]:
    seeds = GenerationSeeds(seed)
    building = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    return dict(seed=seed, stories=[story(building, seeds, n) for n in range(1, TOWER_STORIES+1)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=parse_seed, default=[42, 137, 314, 1729, 2026])
    parser.add_argument("--output", type=Path, default=Path("/tmp/bob-prestige.html"))
    args = parser.parse_args()
    if len(set(args.seeds)) != len(args.seeds):
        parser.error("Choose each seed only once.")
    data = dict(defaults=DEFAULTS, shape=TOWER_SHAPE, activities=ACTIVITY,
                towers=[sample(seed) for seed in args.seeds])
    template = Path(__file__).with_name("prestige.html").read_text(encoding="utf-8")
    args.output.write_text(template.replace("__DATA__", json.dumps(data, separators=(",", ":"))),
                           encoding="utf-8")
    print(args.output.resolve().as_uri())


if __name__ == "__main__":
    main()
