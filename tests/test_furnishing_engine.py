from unittest import TestCase

from floor_analysis import analyze_floor
from furnishing import InventoryDecision, InventorySettings, Kind, furnish_room, prepare_floor
from maze.basemap import Builder
from test_furnishing_geometry import fixture


class FurnishingEngineTests(TestCase):
    def test_public_interface_and_matrix_rows(self) -> None:
        floor = fixture(7, 3)
        for activities, total, table in (
            ((1., 0., 0., 0.), 10., 40/11),
            ((0., 1., 0., 0.), 8., 0.),
            ((0., 0., 1., 0.), 7., 0.),
            ((0., 0., 0., 1.), 10., 10/9),
        ):
            trace: list[InventoryDecision] = []
            spec = InventorySettings(activities, 11)
            layout, terminal = furnish_room(floor, 1, spec, observer=trace.append)
            self.assertEqual((layout, terminal), furnish_room(floor, 1, spec))
            self.assertAlmostEqual(sum(d.initial for d in trace[0].demands), total)
            self.assertEqual(next(d.initial for d in trace[0].demands if d.kind is Kind.WORKTABLE), table)
            self.assertAlmostEqual(sum(d.probability for d in trace[0].demands) + trace[0].stop_probability, 1.)

    def test_infeasible_demand_with_two_landings(self) -> None:
        builder = Builder((4, 3))
        builder.place_floor(1, 1, 1)
        builder.place_floor(2, 1, 1)
        base = builder.build()
        base.entry, base.exit = (1, 1), (2, 1)
        floor = prepare_floor(analyze_floor(base))
        layout, terminal = furnish_room(floor, 1, InventorySettings((10, 10, 10, 10), 29))
        self.assertEqual(layout.placements, ())
        self.assertEqual(terminal.reason, "no feasible demand")
        self.assertEqual(terminal.stop_probability, 1.)
        self.assertTrue(all(d.exclusion for d in terminal.demands))
