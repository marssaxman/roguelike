from typing import Tuple
from engine import Engine
from generation_seeds import GENERATOR_REVISION, GenerationSeeds, Stream
import maze.create
from procgen import generate_dungeon

class GameWorld:
    """
    Contains all the state for the entire game.
    """
    engine: Engine
    map_shape: Tuple[int, int]
    current_floor: int
    # Snapshots made before generation metadata was recorded have no known seed or revision.
    seed: int | None = None
    generator_revision: int | None = None
    decoration_variant: int = 0

    def __init__(
        self,
        *,
        engine: Engine,
        seeds: GenerationSeeds,
        map_shape: Tuple[int, int],
        tower_floors: int = 1,
        current_floor: int = 0,
        household_demo: int | None = None,
    ):
        self.engine = engine
        self.map_shape = map_shape
        self.tower_floors = tower_floors
        self.current_floor = current_floor
        self.seed = seeds.seed
        self.generator_revision = GENERATOR_REVISION
        self.decoration_variant = seeds.decoration_variant
        self.base_tower = maze.create.tower(
            shape=map_shape,
            box_size=maze.create.TOWER_BOX_SIZE,
            stories=tower_floors,
            rng=seeds.rng(Stream.GEOMETRY),
        )
        self.tower = [generate_dungeon(
            base_map = base_map,
            engine=self.engine,
            floor=floor,
            seeds=seeds,
            exterior_door=self.base_tower.exterior_door if floor == 1 else None,
            household_demo=floor == household_demo,
        ) for floor, base_map in enumerate(self.base_tower.levels, 1)]

    def go_to_starting_level(self, floor: int = 1) -> None:
        game_map = self.tower[floor - 1]
        assert game_map.entry_location is not None
        x, y = game_map.entry_location
        self.engine.player.place(x, y, game_map)
        self.engine.activate_floor(game_map)
        self.current_floor = floor

    def go_to_next_level(self) -> None:
        # The dungeon generator thinks the game begins at level 1, but the
        # tower generator returns an array, which begins at level 0, and
        # that's why we add 1 to the `floor` parameter instead of incrementing
        # `current_floor` before calling `generate_dungeon`.
        game_map = self.tower[self.current_floor]
        self.engine.activate_floor(game_map)
        assert game_map.entry_location
        x, y = game_map.entry_location
        self.engine.player.place(x, y, game_map)
        self.current_floor += 1

    def go_to_prev_level(self) -> None:
        self.current_floor -= 1
        game_map = self.tower[self.current_floor-1]
        self.engine.activate_floor(game_map)
        assert game_map.exit_location
        x, y = game_map.exit_location
        self.engine.player.place(x, y, game_map)

