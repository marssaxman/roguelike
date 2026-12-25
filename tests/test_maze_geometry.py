from unittest import TestCase

import numpy as np

from generation_seeds import GenerationSeeds, Stream
from maze.basemap import Tile
from maze.create import COARSE_FACTOR, TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower


class MazeGeometryTests(TestCase):
    def test_default_tower_shape_aligns_with_coarse_grid(self) -> None:
        for dimension in TOWER_SHAPE:
            self.assertEqual((dimension - 1) % COARSE_FACTOR, 0)

    def test_upper_footprints_are_supported(self) -> None:
        # Seed 1 exhibited a wall overhang on the old 50x50 raster.
        for shape in (TOWER_SHAPE, (50, 50), (50, 53), (53, 53)):
            for seed in (1, 2, 42):
                with self.subTest(shape=shape, seed=seed):
                    base = tower(shape, TOWER_STORIES, TOWER_BOX_SIZE,
                                 GenerationSeeds(seed).rng(Stream.GEOMETRY))
                    for lower, upper in zip(base.levels, base.levels[1:]):
                        self.assertEqual(lower.shape, shape)
                        self.assertEqual(upper.shape, shape)
                        unsupported = (upper.tiles != Tile.VOID) & (lower.tiles == Tile.VOID)
                        self.assertFalse(np.any(unsupported))
