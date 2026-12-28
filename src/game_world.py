from collections.abc import Iterator
from typing import Tuple
from engine import Engine
from game_map import GameMap
from generation_seeds import GENERATOR_REVISION, GenerationSeeds, Stream
import maze.create
from maze.basemap import Position
from procgen import generate_dungeon
from household.population import HouseholdProfile, populate_households
from household import security

class GameWorld:
    """
    Contains all the state for the entire game.
    """
    engine: Engine
    map_shape: Tuple[int, int]
    current_floor: int

    def __init__(
        self,
        *,
        engine: Engine,
        seeds: GenerationSeeds,
        map_shape: Tuple[int, int],
        tower_floors: int = 1,
        current_floor: int = 0,
    ):
        self.engine = engine
        self.map_shape = map_shape
        self.tower_floors = tower_floors
        self.current_floor = current_floor
        self.seed = seeds.seed
        self.generator_revision = GENERATOR_REVISION
        self.decoration_variant = seeds.decoration_variant
        self.household_profile = HouseholdProfile.generate(seeds)
        self.base_tower = maze.create.tower(
            shape=map_shape,
            box_size=maze.create.TOWER_BOX_SIZE,
            stories=tower_floors,
            rng=seeds.rng(Stream.GEOMETRY),
        )
        self.tower: list[GameMap] = []

    def populate(self, seeds: GenerationSeeds) -> Iterator[int]:
        """Build one floor at a time, then place the tower-wide household."""
        for number, base_map in enumerate(self.base_tower.levels, 1):
            self.tower.append(generate_dungeon(
                base_map=base_map,
                engine=self.engine,
                floor=number,
                seeds=seeds,
                exterior_door=self.base_tower.exterior_door if number == 1 else None,
            ))
            if number < self.tower_floors:
                yield number
        populate_households(self.tower, seeds, self.household_profile)
        for number, floor in enumerate(self.tower, 1):
            security.populate_security(floor, number, seeds)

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
        self.engine.activate_floor(game_map)
        self.engine.player.place(*position, game_map)
        self.current_floor = floor

