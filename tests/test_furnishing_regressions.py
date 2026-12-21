"""Small deterministic cases from the completed local furnishing research."""

from unittest import TestCase

from furnishing import (
    AssemblyKind, InventoryDecision, InventorySettings, Kind, Layout,
    assess_activities, furnish_room, occupied_tiles,
)
from furnishing.circulation import endpoints, ordinary_network
from furnishing.geometry import Pose, size_of
from tower_lab_model import Settings, prepare_geometry


class FurnishingRegressionTests(TestCase):
    def assert_legal(self, layout: Layout, scenario: str) -> None:
        floor = prepare_geometry(Settings(scenario=scenario)).floor
        room = floor.analysis.rooms[1]
        required = endpoints(floor, room)
        occupied: set[tuple[int, int]] = set()
        for item in layout.placements:
            footprint = occupied_tiles(item.site)
            self.assertTrue(footprint <= room.tiles)
            self.assertFalse(footprint & (occupied | required))
            occupied.update(footprint)
        self.assertTrue(ordinary_network(required, room.tiles - occupied).connected)
        self.assertEqual(len({p.offering.id for p in layout.placements}), len(layout.placements))

    def test_narrow_dining_set(self) -> None:
        # E7-M059-E0. The selected matrix produces a table with four usable seats.
        floor = prepare_geometry(Settings(scenario="narrow")).floor
        trace: list[InventoryDecision] = []
        layout, terminal = furnish_room(floor, 1, InventorySettings((0, 1, 0, 0), 29),
                                        observer=trace.append)
        self.assertEqual([d.selected for d in trace], [AssemblyKind.DINING_SET, None])
        self.assertEqual([d.quantile for d in trace], [0.03437211824605835, 0.729716034452786])
        self.assertEqual(terminal.reason, "STOP drawn")
        self.assertEqual([(p.offering.id, p.offering.kind, size_of(p.offering), p.site.position)
                          for p in layout.placements],
                         [(1, Kind.WORKTABLE, (2, 3), (1, 9)),
                          (2, Kind.CHAIR, (1, 1), (2, 8)),
                          (3, Kind.CHAIR, (1, 1), (2, 12)),
                          (4, Kind.CHAIR, (1, 1), (1, 12)),
                          (5, Kind.CHAIR, (1, 1), (1, 8))])
        self.assertEqual(trace[0].members, layout.placements)
        assembly = trace[0].assembly
        assert assembly is not None
        self.assertEqual((assembly.requested, assembly.potential, assembly.achieved), (6, 4, 4))
        realized = assess_activities(floor, 1, layout.placements)
        self.assertEqual(realized.dining_seats, 4)
        self.assertEqual(realized.scores, (0., .8, 0., 0., 0., 0., 0., 0.))
        self.assert_legal(layout, "narrow")

    def test_library_reference_table(self) -> None:
        # E7-M037-E0, after the continuity correction. Removing isolated-floor
        # candidates shifts the two later shelves; table and activity scores survive.
        floor = prepare_geometry(Settings(scenario="l-shaped")).floor
        trace: list[InventoryDecision] = []
        layout, stop = furnish_room(floor, 1, InventorySettings((0, 0, 1, .8), 29),
                                    observer=trace.append)
        self.assertEqual([d.selected for d in trace],
                         [Kind.WORKTABLE, Kind.CHAIR, AssemblyKind.WRITING_STATION,
                          Kind.BOOKCASE, Kind.BOOKCASE, Kind.BOOKCASE, None])
        self.assertEqual([(p.offering.id, p.offering.kind, size_of(p.offering), p.site.position,
                           getattr(p.site, "pose", Pose())) for p in layout.placements],
                         [(1, Kind.WORKTABLE, (2, 8), (2, 9), Pose(8, 2)),
                          (2, Kind.CHAIR, (1, 1), (3, 11), Pose()),
                          (3, Kind.DESK, (1, 1), (5, 8), Pose()),
                          (4, Kind.CHAIR, (1, 1), (4, 8), Pose()),
                          (5, Kind.BOOKCASE, (1, 2), (3, 1), Pose(2, 1, "north")),
                          (6, Kind.BOOKCASE, (1, 2), (1, 4), Pose(1, 2, "west")),
                          (7, Kind.BOOKCASE, (1, 3), (8, 12), Pose(3, 1, "south"))])
        realized = assess_activities(floor, 1, layout.placements)
        self.assertEqual(realized.dining_seats, 2)
        self.assertEqual(realized.scores, (0., 2/3, 0.7333333333333333, 0.5555555555555556, 0., 0., 0., .75))
        self.assertEqual(stop.reason, "STOP drawn")
        self.assert_legal(layout, "l-shaped")
