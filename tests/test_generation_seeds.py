from argparse import ArgumentTypeError
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from art_ids import SpriteId
from engine import Engine
from generation_seeds import GENERATOR_REVISION, GenerationSeeds, parse_seed
from maze.basemap import BaseMap, Tile
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES
from maze.offgrid import hash64, hash_to_double
from procgen import style_rooms
from room_plans import RoomStyle
from setup_game import new_game


ROOT = Path(__file__).resolve().parents[1]


def _digest(value: object) -> str:
    return sha256(repr(value).encode()).hexdigest()


def _physical_state(engine: Engine) -> str:
    floors = [
        (
            list(floor.base_map.tiles.flat),
            floor.entry_location,
            floor.exit_location,
            sorted((room.id, sorted(room.tiles()), sorted(room.connection_ids())) for room in floor.base_map.rooms),
            sorted((wall.a, wall.b, sorted(wall.tiles()), wall.doorway) for wall in floor.base_map.walls),
            sorted(floor.furnished_rooms.items()),
            sorted((type(entity).__name__, entity.name, entity.x, entity.y, entity.appearance.sprite.value)
                   for entity in floor.entities),
        )
        for floor in engine.game_world.tower
    ]
    return _digest((floors, engine.game_world.base_tower.exterior_door, engine.rng.bit_generator.state))


def _decoration(engine: Engine) -> list[str]:
    return [_digest(sorted(floor.room_styles.items())) for floor in engine.game_world.tower]


class GenerationSeedTests(TestCase):
    def test_offgrid_hash_wraparound(self) -> None:
        # Reference values from the original unsigned NumPy arithmetic.
        vectors = (
            (-2**63, 3134155687485009465, "0x0.0p+0"),
            (-123456789, -4515429924289162982, "0x1.c521975f14866p-1"),
            (-1, 1398057534033959055, "0x1.0000000000000p+0"),
            (0, -6089207553276744135, "0x0.0p+0"),
            (1, -5010650508234865597, "0x1.0000000400000p-30"),
            (123456789, 7514914119578976104, "0x1.d6f345475bcd1p-4"),
            (2**63-1, -7825305706727794545, "0x1.0000000000000p+0"),
        )
        for value, mixed, fraction in vectors:
            self.assertEqual(hash64(np.int64(value)), mixed)
            self.assertEqual(float(hash_to_double(np.int64(value))).hex(), fraction)

    def test_tower_door_and_floor_entries_are_distinct(self) -> None:
        engine = new_game(seed=42)
        world = engine.game_world
        base_tower = world.base_tower
        ground = base_tower.levels[0]
        self.assertEqual(base_tower.exterior_door, (43, 0))
        self.assertEqual(ground.entry, (43, 1))
        self.assertEqual((engine.player.x, engine.player.y), ground.entry)
        self.assertIs(ground.tiles[base_tower.exterior_door], Tile.WALL)
        doors = [entity for entity in engine.game_map.entities if entity.appearance.sprite is SpriteId.ENTRANCE]
        self.assertEqual([(door.x, door.y) for door in doors], [base_tower.exterior_door])
        for level, game_map in zip(base_tower.levels, world.tower):
            assert level.entry is not None
            self.assertIs(level.tiles[level.entry], Tile.FLOOR)
            self.assertIs(game_map.base_map, level)
        for lower, upper in zip(base_tower.levels, base_tower.levels[1:]):
            self.assertEqual(lower.exit, upper.entry)

    def _run_python(self, *args: str, hash_seed: str = "1") -> str:
        result = subprocess.run(
            [sys.executable, *args],
            cwd=ROOT,
            env={
                **os.environ,
                "PYTHONPATH": os.pathsep.join((str(ROOT / "src"), str(ROOT / "tests"))),
                "PYTHONHASHSEED": hash_seed,
            },
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_seed_inputs_accept_the_full_32_bit_range(self) -> None:
        maximum = 4_294_967_295
        self.assertEqual(parse_seed("0"), GenerationSeeds(0).seed)
        self.assertEqual(parse_seed(str(maximum)), GenerationSeeds(maximum).seed)
        for invalid in (-1, maximum + 1):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ArgumentTypeError):
                    parse_seed(str(invalid))
                with self.assertRaises(ValueError):
                    GenerationSeeds(invalid)

    def test_zero_and_forty_two_reproduce_and_match_the_maze_preview(self) -> None:
        signature_script = """
import sys
from setup_game import new_game
from test_generation_seeds import _decoration, _physical_state
engine = new_game(seed=int(sys.argv[1]))
print(engine.game_world.seed, engine.game_world.generator_revision, _physical_state(engine), _decoration(engine))
"""
        map_script = """
import sys
from maze_demo import print_tower
from setup_game import new_game
world = new_game(seed=int(sys.argv[1])).game_world
print_tower(world.base_tower)
"""
        for seed in ("0", "42"):
            with self.subTest(seed=seed):
                first = self._run_python("-c", signature_script, seed, hash_seed="1")
                second = self._run_python("-c", signature_script, seed, hash_seed="57")
                self.assertEqual(first, second)
                self.assertTrue(first.startswith(f"{seed} {GENERATOR_REVISION} "))

                width, height = TOWER_SHAPE
                preview = self._run_python(
                    "maze_demo.py", "-s", seed, "-x", str(width), "-y", str(height),
                    "--box_size", str(TOWER_BOX_SIZE), "--stories", str(TOWER_STORIES),
                )
                header, settings, map_text = preview.split("\n", 2)
                self.assertEqual(header, f"Tower seed {seed}")
                self.assertEqual(settings, f"x,y=({width},{height}) "
                                  f"box_size={TOWER_BOX_SIZE} stories={TOWER_STORIES}")
                self.assertEqual(map_text, self._run_python("-c", map_script, seed))

    def test_decoration_variant_changes_only_materials(self) -> None:
        original = new_game(seed=78)
        variant = new_game(seed=78, decoration_variant=1)

        self.assertEqual(variant.game_world.decoration_variant, 1)
        self.assertEqual(_physical_state(variant), _physical_state(original))
        self.assertNotEqual(_decoration(variant), _decoration(original))

    def test_extra_cosmetic_draw_on_first_floor_stays_local(self) -> None:
        first_floor = True

        def extra_draw(
            base: BaseMap, rng: np.random.Generator,
        ) -> dict[int, RoomStyle]:
            nonlocal first_floor
            if first_floor:
                rng.integers(1_000)
                first_floor = False
            return style_rooms(base, rng)

        original = new_game(seed=78)
        with patch("procgen.style_rooms", side_effect=extra_draw):
            altered = new_game(seed=78)

        self.assertEqual(_physical_state(altered), _physical_state(original))
        original_materials, altered_materials = _decoration(original), _decoration(altered)
        self.assertNotEqual(original_materials[0], altered_materials[0])
        self.assertEqual(original_materials[1:], altered_materials[1:])
