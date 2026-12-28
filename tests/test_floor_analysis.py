from unittest import TestCase

from maze.basemap import Builder
from floor_analysis import analyze_floor


class FloorAnalysisTests(TestCase):
    def test_equal_routes_and_an_unavoidable_connector(self) -> None:
        builder = Builder((7, 5))
        builder.place_floor(1, 1, 1)
        builder.place_floor(3, 1, 9)
        builder.place_floor(1, 3, 2)
        builder.place_floor(3, 3, 4)
        builder.place_floor(5, 3, 5)
        for x, y, first, second in ((2, 1, 1, 9), (2, 3, 2, 4), (4, 3, 4, 5)):
            builder.place_vert_wall(x, y, first, second)
            builder.open_door(x, y, first, second)
        for x, first, second in ((1, 1, 2), (3, 9, 4)):
            builder.place_horz_wall(x, 2, first, second)
            builder.open_passage(x, 2, first, second)

        base_map = builder.build()
        base_map.entry, base_map.exit = (1, 1), (5, 3)
        plan = analyze_floor(base_map)
        self.assertEqual(plan.shortest_route, (1, 2, 4, 5))
        self.assertEqual({edge.neighbor for edge in plan.rooms[9].openings}, {1, 4})

        base_map.rooms.reverse()
        base_map.walls.reverse()
        self.assertEqual(analyze_floor(base_map), plan)

    def test_openings_reserve_their_approaches(self) -> None:
        builder = Builder((9, 5))
        for y in range(1, 4):
            for x in range(1, 4):
                builder.place_floor(x, y, 1)
                builder.place_floor(x + 4, y, 2)
            builder.place_vert_wall(4, y, 1, 2)
        builder.open_door(4, 2, 1, 2)
        base = builder.build()
        base.entry, base.exit = (1, 1), (7, 3)
        plan = analyze_floor(base)
        self.assertEqual(plan.shortest_route, (1, 2))
        for room, approach, side in ((plan.rooms[1], (3, 2), "east"), (plan.rooms[2], (5, 2), "west")):
            opening, = room.openings
            self.assertEqual((opening.approach, opening.side, opening.kind), (approach, side, "door"))
            self.assertTrue(room.wall_runs)
            self.assertTrue(all(approach not in run.tiles for run in room.wall_runs))
