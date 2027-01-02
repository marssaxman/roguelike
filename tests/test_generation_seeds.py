from argparse import ArgumentTypeError
from copy import deepcopy
from unittest import TestCase

import numpy as np

from engine import Engine
import entity_factories
from furnishing.craftsmanship import room_craftsmanship
from game_map import GameMap
from generation_seeds import GenerationSeeds, Stream, parse_seed
from maze.create import level
from procgen import generate_dungeon
from tower_lab_scenarios import scenario


class GenerationSeedTests(TestCase):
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

    def test_geometry_repeats_with_the_same_seed(self) -> None:
        seeds = GenerationSeeds(0)
        first = level((25, 25), rng=seeds.rng(Stream.GEOMETRY))
        second = level((25, 25), rng=seeds.rng(Stream.GEOMETRY))
        np.testing.assert_array_equal(first.tiles, second.tiles)
        self.assertEqual([room.tiles() for room in first.rooms], [room.tiles() for room in second.rooms])

    def test_independent_streams_and_floor_keys(self) -> None:
        seeds = GenerationSeeds(42)
        for stream in Stream:
            rng = seeds.rng(stream, floor=1)
            expected = seeds.rng(stream, floor=2).random()
            rng.random(20)
            self.assertEqual(seeds.rng(stream, floor=2).random(), expected)
            self.assertNotEqual(seeds.rng(stream, floor=1).random(), expected)
            if stream is not Stream.DECORATION:
                self.assertEqual(GenerationSeeds(42, 3).rng(stream, floor=2).random(), expected)

    def test_decoration_variant_changes_only_finishes_and_rugs(self) -> None:
        def generate(variant: int) -> GameMap:
            seeds = GenerationSeeds(42, variant)
            engine = Engine(deepcopy(entity_factories.player), seeds.rng(Stream.SIMULATION))
            return generate_dungeon(scenario("shelves-door"), engine, 2, seeds=seeds)

        original, repeat, variant = generate(0), generate(0), generate(1)
        self.assertEqual(original.room_styles, repeat.room_styles)
        self.assertEqual(original.rugs, repeat.rugs)
        self.assertNotEqual(original.room_styles, variant.room_styles)
        self.assertNotEqual(original.rugs, variant.rugs)
        np.testing.assert_array_equal(original.walkable, variant.walkable)
        np.testing.assert_array_equal(original.transparent, variant.transparent)
        self.assertEqual(original.furnished_rooms, variant.furnished_rooms)
        for r, room in original.furnished_rooms.items():
            self.assertEqual(room_craftsmanship(room), room_craftsmanship(variant.furnished_rooms[r]))
        self.assertEqual(original.engine.rng.bit_generator.state, variant.engine.rng.bit_generator.state)
        self.assertEqual(sorted((e.name, e.x, e.y) for e in original.entities),
                         sorted((e.name, e.x, e.y) for e in variant.entities))
