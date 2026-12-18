from unittest import TestCase

from floor_analysis import analyze_floor
from floor_planner import plan_floor
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import Builder
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from room_recipes import Access, Formality, Function, eligible_recipes
from setup_game import new_game


class FloorPlannerTests(TestCase):
    def test_small_entrance_leads_to_a_hub_and_landing(self) -> None:
        builder = Builder((21, 13))
        for room_id, left, right, top, bottom in ((1, 1, 4, 5, 8), (2, 5, 16, 1, 12), (3, 17, 20, 5, 8)):
            for x in range(left, right):
                for y in range(top, bottom):
                    builder.place_floor(x, y, room_id)
        builder.place_vert_wall(0, 6, 0, 1)
        for x, first, second in ((4, 1, 2), (16, 2, 3)):
            builder.place_vert_wall(x, 6, first, second)
            builder.open_door(x, 6, first, second)
        base = builder.build()
        base.entry, base.exit = (1, 6), (19, 6)
        analysis = analyze_floor(base, exterior_door=(0, 6))
        plan = plan_floor(analysis, 1, GenerationSeeds(42).rng(Stream.ROOM_PLANNING, floor=1))
        self.assertEqual(plan.landmarks[1], ("entrance", "vestibule"))
        self.assertIn("reception hall", plan.landmarks[2])
        self.assertEqual(plan.landmarks[3], ("up stair",))
        self.assertEqual(plan.uses[1].formality, Formality.DISTINGUISHED)
        self.assertEqual(plan.uses[2].function, Function.CIRCULATION)
        self.assertEqual(plan.uses[3].function, Function.CIRCULATION)
        self.assertEqual(plan.public_rooms, {1, 2, 3})
        self.assertIn((1, 2, 3), [route.rooms for route in plan.routes])
        self.assertTrue(any("No off-route kitchen" in note for note in plan.notes))

    def test_coincident_landings_on_a_tiny_floor(self) -> None:
        builder = Builder((3, 3))
        for x in range(3):
            for y in range(3):
                builder.place_floor(x, y, 1)
        base = builder.build()
        base.entry = base.exit = (1, 1)
        plan = plan_floor(analyze_floor(base), 8, GenerationSeeds(42).rng(Stream.ROOM_PLANNING, floor=8))
        self.assertEqual(plan.landmarks[1], ("down stair", "up stair"))
        self.assertEqual(plan.routes[0].rooms, (1,))
        self.assertEqual(plan.public_rooms, {1})
        self.assertEqual(plan.uses[1].function, Function.CIRCULATION)

    def test_equal_sized_summit_rooms_keep_the_three_room_approach(self) -> None:
        seeds = GenerationSeeds(94)
        base_tower = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
        analysis = analyze_floor(base_tower.levels[-1])
        plan = plan_floor(analysis, TOWER_STORIES, seeds.rng(Stream.ROOM_PLANNING, floor=TOWER_STORIES))
        self.assertEqual(len(analysis.shortest_route), 3)
        self.assertEqual(analysis.rooms[analysis.arrival_room].degree, 1)
        self.assertEqual(plan.uses[analysis.shortest_route[1]].function, Function.MAGIC)

    def test_game_uses_the_preview_plan_and_furnishes_off_route(self) -> None:
        seed = 78
        world = new_game(seed=seed).game_world
        seeds = GenerationSeeds(seed)
        for floor, game_map in enumerate(world.tower, 1):
            door = world.base_tower.exterior_door if floor == 1 else None
            analysis = analyze_floor(game_map.base_map, exterior_door=door)
            plan = plan_floor(analysis, floor, seeds.rng(Stream.ROOM_PLANNING, floor=floor))
            self.assertEqual(game_map.floor_plan, plan)
            for route in plan.routes:
                self.assertEqual(route.rooms[0], analysis.arrival_room)
                for first, second in zip(route.rooms, route.rooms[1:]):
                    self.assertIn(second, [edge.neighbor for edge in analysis.rooms[first].openings])
                self.assertTrue(all(plan.uses[room_id].access is route.access for room_id in route.rooms))
            for room_id, use in plan.uses.items():
                if use.recipe_id is not None:
                    self.assertIn(use.recipe_id, eligible_recipes(
                        analysis.rooms[room_id], function=use.function, formality=use.formality, access=use.access,
                    ))
            for room_id, furnishing in game_map.room_plans.items():
                self.assertEqual(furnishing.role, plan.uses[room_id].recipe_id)
                self.assertNotIn(room_id, plan.public_rooms)
            if floor == 1:
                self.assertEqual({use.role for use in game_map.room_plans.values()}, {"kitchen", "pantry"})
            if floor == len(world.tower):
                self.assertEqual([plan.uses[i].function for i in analysis.shortest_route],
                                 [Function.CIRCULATION, Function.MAGIC, Function.STORAGE])
                self.assertEqual(plan.routes[0].access, Access.RESTRICTED)
                amulet = next(entity for entity in game_map.entities if entity.name == "Bob's life savings")
                self.assertIn((amulet.x, amulet.y), analysis.rooms[analysis.destination_room].tiles)
