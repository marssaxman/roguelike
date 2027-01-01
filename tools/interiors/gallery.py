"""Render the complete furnished tower as a standalone interiors gallery."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from art_ids import FloorMaterial, WallMaterial
from art_pack import BUNDLED
from decoration import decorate
from floor_analysis import analyze_floor
from furnishing import furnish_floor
from furnishing.assemblies import groups_for
from furnishing.craftsmanship import Craftsmanship, room_craftsmanship
from furniture_art import room_frames
from generation_seeds import GenerationSeeds, Stream, nonnegative_int, parse_seed
from materials import FLOORS, WALLS, Floor, Wall
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from maze.towermap import TowerMap

import art


def story(building: TowerMap, seeds: GenerationSeeds, number: int) -> dict[str, Any]:
    level = building.levels[number-1]
    exterior = building.exterior_door if number == 1 else None
    analysis = analyze_floor(level, exterior_door=exterior)
    furnished = furnish_floor(analysis, seeds, number)
    styles, goals = decorate(furnished, seeds, number)
    image = art.paint(level, styles, exterior)
    grades = {r: room_craftsmanship(room) for r, room in furnished.rooms.items()}

    def furniture_layer(uniform: Craftsmanship | None = None) -> str:
        frames = {}
        for r, room in furnished.rooms.items():
            appearance = grades[r] if uniform is None else dict.fromkeys(grades[r], uniform)
            frames.update(room_frames(BUNDLED, room, analysis.rooms[r].tiles, appearance))
        return art.png(art.furniture(level, frames))

    layers = {"prestige": furniture_layer()}
    for grade in Craftsmanship:
        layers[grade.value] = furniture_layer(grade)

    rooms = {}
    edges = []
    for r, room in analysis.rooms.items():
        (x, y), (right, bottom) = room.bounds
        w, h = right-x+1, bottom-y+1
        assert w*h == len(room.tiles)  # Tower stories partition the floor into rectangles.
        record = furnished.rooms[r]
        prestige = record.prestige
        furnishings = [dict(grade=grades[r][group[0].offering.id],
                            kinds=[item.offering.kind for item in group])
                       for group in groups_for(record.placements, record.assemblies)]
        g = goals[r]
        rooms[r] = dict(id=r, x=x, y=y, w=w, h=h, prestige=prestige, mix=g.mix,
                        local=g.local, palette=g.palette, boards=g.boards, adjusted=g.adjusted,
                        roll=g.boards_roll, lining=g.lining, initial=g.independent_floor(prestige),
                        furnishings=furnishings, **asdict(styles[r]))
        for o in room.openings:
            if o.neighbor is not None and r < o.neighbor:
                edges.append(dict(a=r, b=o.neighbor, kind=o.kind, at=o.position, side=o.side))

    return dict(number=number, rooms=rooms, edges=edges, bounds=image.getbbox(), size=image.size,
                image=art.png(image), furniture=layers)


def gallery(seeds: GenerationSeeds) -> dict[str, Any]:
    building = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    swatches: list[tuple[FloorMaterial | WallMaterial, Floor | Wall]] = [*FLOORS.items(), *WALLS.items()]
    samples = {k: dict(**asdict(s), image=art.png(art.sample(k)), swap=art.material_for(k).swap_red_blue)
               for k, s in swatches}
    return dict(seed=seeds.seed, variant=seeds.decoration_variant, pitch=art.PITCH, samples=samples,
                levels=[story(building, seeds, n) for n in range(1, TOWER_STORIES+1)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=parse_seed, default=42)
    parser.add_argument("--decoration-variant", type=nonnegative_int, default=0)
    parser.add_argument("--output", type=Path, help="HTML path (defaults to a file in /tmp)")
    args = parser.parse_args()
    seeds = GenerationSeeds(args.seed, args.decoration_variant)
    path = args.output or Path(f"/tmp/bob-interiors-{seeds.seed}-v{seeds.decoration_variant}.html")
    template = Path(__file__).with_name("gallery.html").read_text(encoding="utf-8")
    data = json.dumps(gallery(seeds), separators=(",", ":"))
    path.write_text(template.replace("__GALLERY__", data), encoding="utf-8")
    print(path.resolve().as_uri())


if __name__ == "__main__":
    main()
