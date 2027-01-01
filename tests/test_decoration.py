from unittest import TestCase

from art_ids import FloorMaterial, WallMaterial
from decoration import decorate
from floor_analysis import analyze_floor
from furnishing import FurnishedFloor, FurnishedRoom, prepare_floor
from generation_seeds import GenerationSeeds
from map_painter import RoomStyle
from materials import FLOORS, WALLS
from tower_lab_scenarios import scenario


class DecorationTests(TestCase):
    def test_catalogue_covers_artwork_and_construction_choices(self) -> None:
        self.assertEqual(set(FLOORS), set(FloorMaterial))
        self.assertEqual(set(WALLS), set(WallMaterial))
        self.assertEqual({s.family for s in FLOORS.values()}, {"paving", "boards"})
        self.assertEqual({s.grade for s in WALLS.values()}, {"rough", "dressed", "paneling", "paper"})

    def test_prestige_changes_finish_with_fixed_activities_and_draws(self) -> None:
        architecture = prepare_floor(analyze_floor(scenario("cramped")))

        def style(prestige: float) -> RoomStyle:
            mix = (0., 0., 1., 0., 2., 0., 0., 0.)
            room = FurnishedRoom(1, mix, prestige, 42, (), (), None)
            styles, _ = decorate(FurnishedFloor(architecture, {1: room}), GenerationSeeds(42), 3)
            return styles[1]

        low, high = style(0.), style(1.)
        self.assertEqual(FLOORS[low.floor].family, FLOORS[high.floor].family)
        self.assertLess(FLOORS[low.floor].quality, FLOORS[high.floor].quality)
        self.assertIn(WALLS[low.wall].grade, {"rough", "paneling"})
        self.assertIn(WALLS[high.wall].grade, {"dressed", "paper"})

    def test_only_passages_adjust_floor_family_probabilities(self) -> None:
        for name in ("shelves-door", "shelves-passage"):
            architecture = prepare_floor(analyze_floor(scenario(name)))
            rooms = {r: FurnishedRoom(r, (0.,)*8, .5, r, (), (), None) for r in architecture.analysis.rooms}
            _, preferences = decorate(FurnishedFloor(architecture, rooms), GenerationSeeds(42), 3)
            for p in preferences.values():
                self.assertEqual(p.boards != p.adjusted, name == "shelves-passage")
