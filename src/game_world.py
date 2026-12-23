from typing import Tuple
from engine import Engine
from generation_seeds import GENERATOR_REVISION, GenerationSeeds, Stream
from household.population import WARMUP_TICKS
import maze.create
from maze.basemap import Position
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
        self._arrive(floor, self.tower[floor - 1].entry_location)

    def go_to_next_level(self) -> None:
        self._arrive(self.current_floor + 1, self.tower[self.current_floor].entry_location)

    def go_to_prev_level(self) -> None:
        floor = self.current_floor - 1
        self._arrive(floor, self.tower[floor - 1].exit_location)

    def _arrive(self, floor: int, position: Position | None) -> None:
        game_map = self.tower[floor - 1]
        assert position is not None
        # The destination is still suspended. Warm it at its own clock, then
        # rebase readiness to the player's clock before placing the player.
        if not game_map.household_warmed and game_map is not getattr(self.engine, "game_map", None):
            self.engine.warm_household(game_map, WARMUP_TICKS)
        self.engine.activate_floor(game_map)
        self.engine.player.place(*position, game_map)
        self.current_floor = floor

