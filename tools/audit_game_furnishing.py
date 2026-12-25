"""Audit and measure real, eager new-game generation without a renderer."""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import resource
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any

# The shared benchmark sets numerical-library thread counts and the source path.
from benchmark_furnishing import SAMPLE, digest, resident_kib
from furnishing_checks import audit, reach

from art_ids import SpriteId
from entity import Actor, Item
from floor_analysis import analyze_floor
from furnishing.assessment import assess_room
from furnishing import FurnishedFloor, Kind, prepare_floor, occupied_tiles
from furniture_movement import occupiable
from furniture_art import furniture_frames
from art_pack import BUNDLED
from engine import Engine
from maze.basemap import Tile
from savegame import load_game, write_save
from setup_game import new_game

REFERENCE = Path(__file__).resolve().parents[1] / "tests/fixtures/furnishing-reference.json"


def audit_world(engine: Engine, reference: dict[str, Any]) -> list[dict[str, Any]]:
    world = engine.game_world
    floors = []
    objective_count = 0
    for level, game_map in enumerate(world.tower, 1):
        exterior = world.base_tower.exterior_door if level == 1 else None
        analysis = analyze_floor(game_map.base_map, exterior_door=exterior)
        floor = FurnishedFloor(prepare_floor(analysis), game_map.furnished_rooms)
        _, ordinary = audit(floor)
        # Security adds stations after the catalogue has furnished the rooms.
        catalogue = FurnishedFloor(floor.architecture, {
            rid: replace(room, placements=tuple(
                item for item in room.placements if item.offering.kind is not Kind.GUARD_STATION
            ))
            for rid, room in floor.rooms.items()
        })
        expected = reference[str(level)]
        assert digest(floor.architecture) == expected["architecture_hash"]
        assert set(map(str, floor.rooms)) == set(expected["rooms"])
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
        bare = 0
        for rid, room in floor.rooms.items():
            local = analysis.rooms[rid].tiles - occupied
            assert reach(min(local),local) == local
            assert digest({"room":catalogue.rooms[rid],"realized":assess_room(catalogue, rid)}) == expected["rooms"][str(rid)]
            bare += len(local)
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
                       "occupied":len(occupied),"bare":bare,"ordinary":ordinary,
                       "monsters":sum(isinstance(e,Actor) and e is not engine.player for e in game_map.entities),
                       "items":sum(isinstance(e,Item) for e in game_map.entities),"types":dict(counts)})
    assert objective_count == 1
    assert all(lower.exit_location == upper.entry_location for lower,upper in zip(world.tower,world.tower[1:]))
    return floors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds",type=int,nargs="+",default=list(SAMPLE),choices=SAMPLE)
    parser.add_argument("--output",type=Path,default=Path("/tmp/bob-game-audit.json"))
    parser.add_argument("--timing-only",action="store_true",help="Measure new game without subsequent audit or save")
    args = parser.parse_args()
    reference = json.loads(REFERENCE.read_text())
    rows = []
    baseline = resident_kib()
    for seed in args.seeds:
        start = perf_counter()
        engine = new_game(seed=seed)
        seconds = perf_counter()-start
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        row: dict[str, Any] = {"seed":seed,"seconds":seconds,"peak_rss_kib":peak,"rss_kib":resident_kib()}
        if not args.timing_only:
            row["floors"] = audit_world(engine,reference[str(seed)])
        if seed == 42 and not args.timing_only:
            with TemporaryDirectory() as tmp:
                path = Path(tmp)/"benchmark.sav"
                start = perf_counter()
                write_save(engine,path)
                write_seconds = perf_counter()-start
                start = perf_counter()
                restored = load_game(path)
                load_seconds = perf_counter()-start
                assert [f.furnished_rooms for f in engine.game_world.tower] == [f.furnished_rooms for f in restored.game_world.tower]
                row["save"] = {"bytes":path.stat().st_size,"write_seconds":write_seconds,"load_seconds":load_seconds}
        rows.append(row)
        print(f"Seed {seed}: generated {len(engine.game_world.tower)} floors in {seconds:.3f}s",flush=True)
    args.output.write_text(json.dumps({"baseline_rss_kib":baseline,"towers":rows},indent=2)+"\n")


if __name__ == "__main__":
    main()
