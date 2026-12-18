from dataclasses import replace
from unittest import TestCase

from maze.basemap import Builder
from floor_analysis import RoomAnalysis, analyze_floor
from room_recipes import Access, Formality, Function, RECIPES, eligible_recipes, validate_recipes


def rectangular_room(width: int, height: int) -> RoomAnalysis:
    builder = Builder((width, height))
    for x in range(width):
        for y in range(height):
            builder.place_floor(x, y, 1)
    floor = builder.build()
    floor.entry = (0, 0)
    return analyze_floor(floor).rooms[1]


class RoomRecipeTests(TestCase):
    def test_footprint_access_and_formality_are_independent(self) -> None:
        self.assertEqual(eligible_recipes(rectangular_room(1, 1)), ("hall",))
        narrow = rectangular_room(3, 7)
        expected = ("hall", "kitchen", "mess", "pantry")
        self.assertEqual(eligible_recipes(narrow), expected)
        self.assertEqual(eligible_recipes(rectangular_room(7, 3)), expected)
        self.assertEqual(eligible_recipes(narrow, access=Access.PUBLIC), ("hall",))

        large = rectangular_room(7, 11)
        self.assertEqual(eligible_recipes(large, function=Function.FOOD, formality=Formality.ROYAL), ("banquet-hall",))
        self.assertEqual(eligible_recipes(large, function=Function.FOOD, formality=Formality.HOUSEHOLD), ("kitchen", "mess"))

    def test_new_recipe_uses_the_same_filter(self) -> None:
        extra = replace(RECIPES["pantry"], cue="Bottles stored along the wall")
        recipes = {**RECIPES, "wine-cellar": extra}
        validate_recipes(recipes)
        self.assertEqual(
            eligible_recipes(rectangular_room(3, 7), recipes=recipes, function=Function.STORAGE),
            ("pantry", "wine-cellar"),
        )

    def test_invalid_recipe_names_its_problem(self) -> None:
        kitchen = RECIPES["kitchen"]
        unknown_furnishing = replace(kitchen.furnishings[0], choices={"missing-oven": 1})
        for recipe, error in (
            (replace(kitchen, formality=(Formality.ROYAL, Formality.SERVICE)), "formality range"),
            (replace(kitchen, minimum_size=(5, 3)), "invalid footprint"),
            (replace(kitchen, weight=0), "recipe weight"),
            (replace(kitchen, affinities={"missing-room": 1}), "unknown neighboring recipes"),
            (replace(kitchen, furnishings=(unknown_furnishing,)), "unknown furnishing choices"),
            (replace(kitchen, minimum_size=(1, 1), minimum_tiles=1), "required cooking cannot fit"),
            (replace(kitchen, minimum_tiles=2), "leave no room to move"),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, f"bad-kitchen: .*{error}"):
                validate_recipes({**RECIPES, "bad-kitchen": recipe})
