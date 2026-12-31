"""Build a standalone blind materials gallery from the project root."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from art_ids import FloorMaterial, WallMaterial
from art_pack import BUNDLED
from floor_analysis import analyze_floor
from furnishing import allocate_activities, furnish_floor
from furnishing.planning import RoomGraph, analyze_exposure
from furniture_art import furniture_frames
from generation_seeds import GenerationSeeds, Stream, nonnegative_int, parse_seed
from map_painter import RoomStyle
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from maze.towermap import TowerMap
from procgen import style_rooms

import art
from decorate import PULL, WEIGHT, Scheme, castle, correlated, local, scheme
from materials import FLOORS, WALLS, Swatch, closest


def floor_case(building: TowerMap, seeds: GenerationSeeds, number: int,
               taste: tuple[float, ...], order: list[str]) -> dict[str, Any]:
    level = building.levels[number-1]
    exterior = building.exterior_door if number == 1 else None
    analysis = analyze_floor(level, exterior_door=exterior)
    graph = analyze_exposure(RoomGraph.from_floor(analysis))
    plan = allocate_activities(graph, seeds, number)
    furnished = furnish_floor(analysis, seeds, number, assignments=plan)
    frames = furniture_frames(BUNDLED, furnished.rooms, {r: a.tiles for r, a in analysis.rooms.items()})

    rooms = {}
    draws = {}
    for r, exposure in zip(graph.rooms, graph.exposure.tolist()):
        room = analysis.rooms[r]
        draw = local(seeds, number, r, furnished.rooms[r].intended, len(room.tiles), exposure)
        draws[r] = draw
        rooms[r] = dict(tiles=sorted(room.tiles), exposure=exposure, draw=asdict(draw),
                        openings=[dict(to=o.neighbor, kind=o.kind, weight=WEIGHT[o.kind], at=o.position)
                                  for o in room.openings if o.neighbor is not None])

    spatial = correlated(analysis, draws)
    targets: dict[str, dict[int, Scheme]] = {
        "A": {},
        "B": {r: scheme(d, d.formality, d.palette) for r, d in draws.items()},
        "C": {r: scheme(d, *spatial[r]) for r, d in draws.items()},
        "D": {r: scheme(d, *spatial[r], taste) for r, d in draws.items()},
    }
    views = []
    for condition in order:
        briefs = targets[condition]
        if condition == "A":
            styles = style_rooms(level, seeds.rng(Stream.DECORATION, floor=number))
        else:
            styles = {r: RoomStyle(closest(b.floor, FLOORS), closest(b.wall, WALLS)) for r, b in briefs.items()}
        image = art.paint(level, styles, exterior)
        views.append(dict(image=art.png(image), styles={r: asdict(s) for r, s in styles.items()},
                          targets={r: asdict(b) for r, b in briefs.items()}))

    return dict(number=number, rooms=rooms, views=views, bounds=image.getbbox(), size=image.size,
                furniture=art.png(art.furniture(level, frames)))


def gallery(seeds: GenerationSeeds, floors: list[int]) -> dict[str, Any]:
    building = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    taste = castle(seeds)
    order = seeds.rng(Stream.DECORATION, key=(3,)).permutation(list("ABCD")).tolist()
    swatches: list[tuple[FloorMaterial | WallMaterial, Swatch]] = [*FLOORS.items(), *WALLS.items()]
    samples = {k: dict(**asdict(s), image=art.png(art.sample(k)), swap=art.material_for(k).swap_red_blue)
               for k, s in swatches}
    return dict(seed=seeds.seed, variant=seeds.decoration_variant, order=order, taste=taste,
                pull=PULL, pitch=art.PITCH, samples=samples, walls=list(WALLS), floors=list(FLOORS),
                levels=[floor_case(building, seeds, n, taste, order) for n in floors])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=parse_seed, default=42)
    parser.add_argument("--floors", type=int, nargs="+", choices=range(1, TOWER_STORIES+1), default=[1, 5, 8])
    parser.add_argument("--decoration-variant", type=nonnegative_int, default=0)
    parser.add_argument("--output", type=Path, help="HTML path (defaults to a file in /tmp)")
    args = parser.parse_args()
    if len(set(args.floors)) != len(args.floors):
        parser.error("Choose each floor only once.")
    seeds = GenerationSeeds(args.seed, args.decoration_variant)
    levels = "-".join(map(str, args.floors))
    path = args.output or Path(f"/tmp/bob-materials-{seeds.seed}-v{seeds.decoration_variant}-{levels}.html")
    data = gallery(seeds, args.floors)
    template = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
    path.write_text(template.replace("__GALLERY__", json.dumps(data, separators=(",", ":"))), encoding="utf-8")
    print(path.resolve().as_uri())


if __name__ == "__main__":
    main()
