from unittest import TestCase

from generation_seeds import GenerationSeeds, Stream
from maze.basemap import Builder
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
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
        self.assertTrue(plan.rooms[9].on_shortest_route)
        self.assertEqual({room.id for room in plan.rooms.values() if room.cuts_journey}, {4})

        base_map.rooms.reverse()
        base_map.walls.reverse()
        self.assertEqual(analyze_floor(base_map), plan)

    def test_seed_42_upper_floor_and_narrow_ground_floor_junction(self) -> None:
        base_tower = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, GenerationSeeds(42).rng(Stream.GEOMETRY))
        upper = base_tower.levels[8]
        assert upper.entry is not None
        plan = analyze_floor(upper)
        self.assertEqual(plan.shortest_route, (2, 3))
        self.assertEqual({room.id: room.from_arrival for room in plan.rooms.values()}, {1: 2, 2: 0, 3: 1})
        self.assertTrue(plan.rooms[3].cuts_floor)
        self.assertFalse(plan.rooms[3].cuts_journey)  # The goal itself is an endpoint.

        ground = base_tower.levels[0]
        plan = analyze_floor(ground, exterior_door=base_tower.exterior_door)
        junction = plan.rooms[14]
        self.assertEqual(junction.size, (3, 7))
        self.assertEqual(junction.degree, 4)
        self.assertEqual(junction.shared_walls_only, (15,))
        self.assertEqual(
            [(edge.neighbor, edge.side, edge.kind, edge.position) for edge in junction.openings],
            [(8, "north", "door", (11, 12)), (9, "east", "door", (12, 13)),
             (13, "west", "door", (8, 15)), (20, "south", "passage", (9, 20))],
        )
        approaches = {edge.approach for edge in junction.openings}
        self.assertTrue(junction.wall_runs)
        self.assertTrue(all(approaches.isdisjoint(run.tiles) for run in junction.wall_runs))
