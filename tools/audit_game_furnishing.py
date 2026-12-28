"""Audit and measure real, eager new-game generation without a renderer."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from furnishing_checks import audit, reach

from art_ids import SpriteId
from entity import Actor, Item
from floor_analysis import analyze_floor
from furnishing import FurnishedFloor, prepare_floor, occupied_tiles
from furniture_movement import occupiable
from furniture_art import furniture_frames
from art_pack import BUNDLED
from engine import Engine
from maze.basemap import Tile
from setup_game import new_game
from generation_seeds import parse_seed


def audit_world(engine: Engine) -> list[dict[str, Any]]:
    world = engine.game_world
    floors = []
    objective_count = 0
    for level, game_map in enumerate(world.tower, 1):
        exterior = world.base_tower.exterior_door if level == 1 else None
        analysis = analyze_floor(game_map.base_map, exterior_door=exterior)
        floor = FurnishedFloor(prepare_floor(analysis), game_map.furnished_rooms)
        _, ordinary = audit(floor)
        occupied = {point for item in floor.placements for point in occupied_tiles(item.site)}
        terrain = {(x, y) for x in range(game_map.width) for y in range(game_map.height)
                   if game_map.base_map.tiles[x,y] in (Tile.FLOOR, Tile.DOOR)}
        actual = {(x, y) for x in range(game_map.width) for y in range(game_map.height) if game_map.walkable[x,y]}
        assert actual == terrain - occupied
        assert set(game_map.furniture_at) == occupied
        assert len(game_map.furniture_by_id) == len(floor.placements)
        connected = reach(analysis.arrival, actual)
        assert connected == actual and len(actual) == ordinary
        assert floor.architecture.approaches | floor.architecture.landings <= actual
        frames = furniture_frames(BUNDLED,floor.rooms,{rid:r.tiles for rid,r in analysis.rooms.items()})
        assert set(frames) == occupied
        seen = set()
        counts: Counter[str] = Counter()
        for entity in game_map.entities:
            if entity is engine.player:
                continue
            point = entity.x, entity.y
            assert point not in seen and point not in occupied, (level,entity.name,point)
            seen.add(point)
            sprite = entity.appearance.sprite
            if sprite is SpriteId.ENTRANCE:
                assert point == exterior
            elif sprite is SpriteId.STAIRS_UP:
                assert point == game_map.exit_location and point in actual
            elif sprite is SpriteId.STAIRS_DOWN:
                assert level > 1 and point == game_map.entry_location and point in actual
            else:
                assert point in connected and point not in (game_map.entry_location,game_map.exit_location)
                if isinstance(entity, Actor) and entity.household_controller is not None:
                    assert occupiable(game_map, point)
                elif isinstance(entity,Actor) and level == 1:
                    assert point not in analysis.rooms[analysis.arrival_room].tiles
                if sprite is SpriteId.AMULET:
                    assert level == len(world.tower) and point in analysis.rooms[analysis.destination_room].tiles
                    objective_count += 1
            if isinstance(entity,(Actor,Item)):
                counts[entity.name] += 1
        assert sum(e.appearance.sprite is SpriteId.STAIRS_UP for e in game_map.entities) == (level < len(world.tower))
        assert sum(e.appearance.sprite is SpriteId.STAIRS_DOWN for e in game_map.entities) == (level > 1)
        assert sum(e.appearance.sprite is SpriteId.ENTRANCE for e in game_map.entities) == (level == 1)
        floors.append({"level":level,"rooms":len(floor.rooms),"objects":len(floor.placements),
                       "occupied":len(occupied),"ordinary":ordinary,
                       "monsters":sum(isinstance(e,Actor) and e is not engine.player for e in game_map.entities),
                       "items":sum(isinstance(e,Item) for e in game_map.entities),"types":dict(counts)})
    assert objective_count == 1
    assert all(lower.exit_location == upper.entry_location for lower,upper in zip(world.tower,world.tower[1:]))
    return floors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=parse_seed, nargs="+", default=[42])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows = []
    for seed in args.seeds:
        start = perf_counter()
        engine = new_game(seed=seed)
        seconds = perf_counter()-start
        rows.append({"seed": seed, "seconds": seconds, "floors": audit_world(engine)})
    report = json.dumps(rows, indent=2)
    if args.output:
        args.output.write_text(report + "\n")
    else:
        print(report)


if __name__ == "__main__":
    main()
