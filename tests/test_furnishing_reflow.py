"""Room-local reflow keeps physical groups, access and protected routes intact."""
from unittest import TestCase
from unittest.mock import patch

from furnishing import AssemblyKind, BedPose, FurnitureAssembly, Kind, Placement, Pose, Site, SizedOffering
from furnishing.assemblies import groups_for, member_positions, relocate
from furnishing.assessment import assess_activities
from furnishing.catalogue import RoomCatalogue
from furnishing.geometry import RejectedPose, RoomAccess
from furnishing.model import Rejection
from furnishing.pressure import Pressure, edge_masks
from furnishing.reflow import _severe, _visits, reflow
from furnishing.spatial import SPATIAL, unrelated
from test_furnishing_geometry import fixture


class ReflowTests(TestCase):
    def test_spatial_properties_and_contact_classes(self) -> None:
        self.assertEqual(set(SPATIAL), set(Kind))
        self.assertTrue(SPATIAL[Kind.WORKTABLE].surface)
        self.assertTrue(SPATIAL[Kind.BOOKCASE].requires_wall)
        self.assertFalse(SPATIAL[Kind.BED].requires_wall)
        self.assertFalse(SPATIAL[Kind.CHAIR].movable)
        self.assertTrue(SPATIAL[Kind.SETTEE].movable)
        self.assertFalse(unrelated(Kind.BOOKCASE, Kind.CABINET))
        self.assertFalse(unrelated(Kind.WORKTABLE, Kind.CUPBOARD))
        self.assertFalse(unrelated(Kind.CHAIR, Kind.DESK))
        self.assertTrue(unrelated(Kind.BED, Kind.CABINET))

    def test_pressure_on_asymmetric_clearance(self) -> None:
        floor = fixture(9, 9)
        cat = RoomCatalogue(floor, floor.analysis.rooms[1])
        field = Pressure(cat, [
            Placement(SizedOffering(1, Kind.CHAIR), Site(1, (3, 4), (3, 4))),
            Placement(SizedOffering(2, Kind.CABINET), Site(1, (7, 5), (8, 5))),
        ])
        # Reference values include the chair's effect on different working edges.
        for kind, anchor, pose, expected in (
            (Kind.WORKTABLE, (4, 4), Pose(2, 3), 2.0474637681159416),
            (Kind.DESK, (4, 4), Pose(), 1.1825),
            (Kind.CABINET, (4, 4), Pose(), .4069999999999999),
            (Kind.RANGE, (4, 1), Pose(), 1.32),
            (Kind.BOOKCASE, (4, 1), Pose(2, 1, "north"), 1.32),
            (Kind.BED, (5, 4), BedPose(1, 2, "north"), 1.8856521739130434),
            (Kind.BED, (5, 4), BedPose(1, 2, "south"), 1.7813043478260866),
            (Kind.BED, (5, 4), BedPose(2, 1, "east"), 2.2021739130434783),
            (Kind.BED, (5, 4), BedPose(2, 1, "west"), 2.0978260869565215),
            (Kind.BED, (5, 1), BedPose(1, 2, "north"), 3.2),
            (Kind.CHAIR, (4, 5), Pose(), 0.),
        ):
            with self.subTest(kind=kind, pose=pose):
                self.assertEqual(field.value(SPATIAL[kind], pose, edge_masks(cat.bits, anchor, pose)), expected)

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

    def test_only_external_contacts_increase_priority(self) -> None:
        self.place(Kind.BED, (5, 1), BedPose(1, 2, "north"), (1, 2))
        self.place(Kind.CABINET, (6, 1))
        self.place(Kind.WORKTABLE, (9, 5), Pose(2, 3), (2, 3))
        # Identical physical occupancy. Only the explicit membership changes.
        independent = groups_for(self.cat.placed, ())
        attached = groups_for(self.cat.placed, (FurnitureAssembly(AssemblyKind.SLEEPING, (1, 2)),))
        self.assertEqual(_visits(self.cat, independent)[0], 0)
        self.assertEqual(_visits(self.cat, attached)[0], 1)

    def test_relocated_chair_respects_cabinet_face(self) -> None:
        self.place(Kind.CABINET, (3, 5))
        self.place(Kind.WORKTABLE, (7, 4), Pose(2, 1), (1, 2))
        self.place(Kind.CHAIR, (7, 5))
        cabinet, table, chair = self.cat.placed
        state = RoomAccess(self.floor, self.cat.room, (cabinet,))
        part = self.cat.compile(Kind.WORKTABLE, (1, 2))
        candidate = next(c for c in part.candidates if c.anchor == (2, 4) and c.pose == Pose(2, 1))
        group = (table, chair)
        positions = member_positions(group, candidate)
        self.assertEqual(positions, (cabinet.site.working_face,))
        self.assertEqual(state.inspect(Kind.CHAIR, positions[0], Pose()),
                         RejectedPose(Rejection.WORKING_FACE, positions[0]))
        self.assertIsNone(relocate(state, (cabinet,), group, candidate, positions))
        self.assertIsNotNone(relocate(RoomAccess(self.floor, self.cat.room, ()), (), group, candidate, positions))

    def test_dining_rotation_and_writing_translation(self) -> None:
        self.place(Kind.WORKTABLE, (3, 5), Pose(6, 1), (1, 6))
        self.place(Kind.CHAIR, (4, 6))
        self.place(Kind.CHAIR, (7, 4))
        state = RoomAccess(self.floor, self.cat.room, ())
        dining = tuple(self.cat.placed)
        part = self.cat.compile(Kind.WORKTABLE, (1, 6))
        rotated = next(c for c in part.candidates if c.anchor == (10, 2) and c.pose == Pose(1, 6))
        moved = relocate(state, (), dining, rotated, member_positions(dining, rotated))
        assert moved is not None
        self.assertEqual([p.site.position for p in moved[1:]], [(9, 3), (11, 6)])
        self.assertEqual(assess_activities(self.floor, 1, moved).dining_seats, 2)

        desk = Placement(SizedOffering(1, Kind.DESK), Site(1, (7, 4), (6, 4)))
        chair = Placement(SizedOffering(2, Kind.CHAIR), Site(1, (6, 4), (6, 4)))
        writing = (desk, chair)
        translated = next(c for c in self.cat.compile(Kind.DESK, (1, 1)).candidates if c.anchor == (4, 6))
        moved = relocate(state, (), writing, translated, member_positions(writing, translated))
        assert moved is not None
        self.assertEqual(moved[1].site.position, (3, 6))
        self.assertEqual(assess_activities(self.floor, 1, moved).writing_seats, 1)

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
        # Blocking the gap above the chairs forces a detour around their lower end.
        for y in range(2, 8):
            self.place(Kind.CHAIR, (6, y))
        self.place(Kind.CUPBOARD, (13, 4))
        items = tuple(self.cat.placed)
        part = self.cat.compile(Kind.CUPBOARD, (1, 1))
        detour = next(c for c in part.candidates if c.anchor == (6, 1))
        alternative = next(c for c in part.candidates if c.anchor == (1, 3))
        state = RoomAccess(self.floor, self.cat.room, items[:-1])
        self.assertIsInstance(state.inspect(Kind.CUPBOARD, detour.anchor, detour.pose), Site)
        route = ((1, 1), (13, 1))
        self.assertEqual(self.cat.bits.distances(state.ordinary_mask, self.cat.protected)[route], 12)
        blocked = state.ordinary_mask & ~self.cat.bits.encode(detour.footprint)
        self.assertEqual(self.cat.bits.distances(blocked, self.cat.protected)[route], 26)
        with patch("furnishing.reflow._proposals", return_value=[(detour, ()), (alternative, ())]):
            finished = reflow(self.cat, items, ())
        self.assertEqual(finished[-1].site.position, alternative.anchor)
