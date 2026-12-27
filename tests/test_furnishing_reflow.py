"""Room-local reflow keeps physical groups, access and protected routes intact."""
from unittest import TestCase
from unittest.mock import patch

from furnishing import AssemblyKind, FurnitureAssembly, Kind, Placement, Pose, Site, SizedOffering, furnish_room
from furnishing.assessment import assess_activities
from furnishing.catalogue import RoomCatalogue
from furnishing.geometry import RoomAccess
from furnishing.reflow import _severe, reflow
from test_furnishing_geometry import fixture
from tower_lab_model import Settings, prepare_geometry


class ReflowTests(TestCase):
    def setUp(self) -> None:
        self.floor = fixture(13, 9)
        self.cat = RoomCatalogue(self.floor, self.floor.analysis.rooms[1])

    def place(self, kind: Kind, point: tuple[int, int], pose: Pose = Pose(),
              size: tuple[int, int] = (1, 1)) -> None:
        state = RoomAccess(self.floor, self.cat.room, self.cat.placed)
        site = state.inspect(kind, point, pose)
        assert isinstance(site, Site)
        self.cat.commit([Placement(SizedOffering(len(self.cat.placed) + 1, kind, size), site)])

    def test_touching_tables_reuse_excluded_anchors(self) -> None:
        for y in (5, 6):
            self.place(Kind.WORKTABLE, (3, y), Pose(6, 1), (1, 6))
        items = tuple(self.cat.placed)
        self.assertTrue(items[0].site.perimeter & items[1].site.occupied)
        part = self.cat.compile(Kind.WORKTABLE, (1, 6))
        part.available = 0
        result = reflow(self.cat, items, ())
        self.assertFalse(result[0].site.perimeter & result[1].site.occupied)
        self.assertEqual([p.offering for p in result], [p.offering for p in items])
        self.assertEqual(result, reflow(self.cat, items, ()))
        self.assertEqual(part.available, 0)

    def test_cabinet_at_end_of_table(self) -> None:
        self.place(Kind.WORKTABLE, (3, 5), Pose(6, 1), (1, 6))
        self.place(Kind.CABINET, (9, 5))
        items = tuple(self.cat.placed)
        result = reflow(self.cat, items, ())
        before = assess_activities(self.floor, 1, items)
        after = assess_activities(self.floor, 1, result)
        self.assertEqual(before.affordances.uses[1].available, 13)
        self.assertEqual(after.affordances.uses[1].available, 14)
        self.assertEqual(after.storage_facilities, 1)

    def test_dining_group_moves_together(self) -> None:
        self.place(Kind.WORKTABLE, (3, 5), Pose(6, 1), (1, 6))
        self.place(Kind.CHAIR, (4, 6))
        self.place(Kind.CHAIR, (7, 4))
        self.place(Kind.WORKTABLE, (3, 7), Pose(6, 1), (1, 6))
        items = tuple(self.cat.placed)
        group = FurnitureAssembly(AssemblyKind.DINING_SET, (1, 2, 3))
        result = reflow(self.cat, items, (group,))
        self.assertNotEqual(result[0].site.position, items[0].site.position)
        for member in (1, 2):
            self.assertEqual(tuple(a-b for a,b in zip(result[member].site.position, result[0].site.position)),
                             tuple(a-b for a,b in zip(items[member].site.position, items[0].site.position)))
        self.assertEqual(assess_activities(self.floor, 1, result).dining_seats, 2)

    def test_reject_lost_capacity_even_with_legal_access(self) -> None:
        self.place(Kind.WORKTABLE, (4, 4), Pose(4, 1), (1, 4))
        self.place(Kind.CHAIR, (5, 5))
        items = tuple(self.cat.placed)
        part = self.cat.compile(Kind.WORKTABLE, (1, 4))
        candidate = next(c for c in part.candidates if c.anchor == (8, 5) and c.pose == Pose(4, 1))
        self.assertEqual(assess_activities(self.floor, 1, items).dining_seats, 1)
        with patch("furnishing.reflow._proposals", return_value=[(candidate, ())]):
            self.assertEqual(reflow(self.cat, items, ()), items)

    def test_route_boundaries(self) -> None:
        self.assertFalse(_severe(2, 5))
        self.assertFalse(_severe(10, 14))
        self.assertTrue(_severe(8, 12))
        self.assertTrue(_severe(22, 30))

    def test_detour_veto_leaves_alternative(self) -> None:
        geometry = prepare_geometry(Settings(seed=17, floor=4, room_id=15, planned=True))
        floor = geometry.floor
        cat = RoomCatalogue(floor, floor.analysis.rooms[15])
        layout, _ = furnish_room(floor, 15, geometry.settings.inventory_settings)
        occupied = {q for p in layout.placements for q in p.site.occupied}
        clear = cat.bits.all_mask & ~cat.bits.encode(occupied)
        paths = cat.bits.distances(clear, cat.protected)
        self.assertEqual(paths[(18, 21), (23, 22)], 6)
        # Relocating the cupboard to (19, 21) would make this route 24 steps.
        self.assertEqual(layout.placements[-1].site.position, (17, 21))
        self.assertEqual(assess_activities(floor, 15, layout.placements).dining_seats, 2)
