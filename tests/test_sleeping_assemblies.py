"""Bed-side positions, optional cabinet transactions and rigid relocation."""
from random import Random
from unittest import TestCase

from furnishing import AssemblyKind, BedPose, FurnitureAssembly, InventorySettings, Kind, Placement
from furnishing import Pose, RectSite, Site, SizedOffering, furnish_room
from furnishing.assemblies import grow_sleeping, member_positions, relocate
from furnishing.assessment import assess_activities
from furnishing.catalogue import RoomCatalogue
from furnishing.geometry import RoomAccess, poses_for
from furnishing.placement import acquire
from furnishing.reflow import reflow
from test_furnishing_geometry import fixture


class SleepingTests(TestCase):
    def test_lateral_positions_and_rotations(self) -> None:
        floor = fixture(11, 11)
        room = floor.analysis.rooms[1]
        cat = RoomCatalogue(floor, room)
        state = RoomAccess(floor, room, ())
        for size in ((1, 2), (2, 3)):
            bed = SizedOffering(1, Kind.BED, size)
            part = cat.compile(Kind.BED, size)
            for pose in poses_for(bed):
                assert isinstance(pose, BedPose)
                site = state.inspect(Kind.BED, (4, 4), pose)
                assert isinstance(site, RectSite)
                initial = Placement(bed, site)
                sides = pose.head_neighbors(site.position)
                self.assertEqual(len(set(sides)), 2)
                self.assertTrue(set(sides) <= site.interactions)
                group = tuple(grow_sleeping(floor, room, (), initial, Random(2)))
                self.assertEqual({p.site.position for p in group[1:]}, set(sides))
                self.assertEqual(assess_activities(floor, 1, group).sleeping_places, size[0])
                for new in poses_for(bed):
                    assert isinstance(new, BedPose)
                    candidate = next(c for c in part.candidates if c.anchor == (7, 7) and c.pose == new)
                    positions = member_positions(group, candidate)
                    result = relocate(state, (), group, candidate, positions)
                    assert result is not None
                    self.assertEqual([p.offering for p in group], [p.offering for p in result])
                    for old, moved in zip(group[1:], result[1:]):
                        side = sides.index(old.site.position)
                        self.assertEqual(moved.site.position, new.head_neighbors(candidate.anchor)[side])
                    access = assess_activities(floor, 1, result)
                    self.assertEqual(access.sleeping_places, size[0])
                    self.assertEqual(access.storage_facilities, 2)

    def test_optional_cabinets_and_protected_edges(self) -> None:
        for width, anchor, expected in ((3, (2, 1), 0), (5, (2, 1), 1), (5, (4, 1), 1), (7, (4, 1), 2)):
            floor = fixture(width, 5)
            room = floor.analysis.rooms[1]
            site = RoomAccess(floor, room, ()).inspect(Kind.BED, anchor, BedPose(1, 2, "north"))
            assert isinstance(site, RectSite)
            bed = Placement(SizedOffering(1, Kind.BED, (1, 2)), site)
            self.assertEqual(grow_sleeping(floor, room, (), bed, Random(1)), [bed])
            result = grow_sleeping(floor, room, (), bed, Random(2))
            self.assertEqual(len(result), 1 + expected)
            self.assertEqual(result[0], bed)
            self.assertEqual(assess_activities(floor, 1, result).sleeping_places, 1)
            if expected == 1:
                self.assertEqual(result[1].site.position, (3, 1))

    def test_respects_ordinary_access_and_wall(self) -> None:
        floor = fixture(7, 7)
        room = floor.analysis.rooms[1]
        site = RoomAccess(floor, room, ()).inspect(Kind.BED, (1, 4), BedPose(1, 2, "north"))
        assert isinstance(site, RectSite)
        bed = Placement(SizedOffering(1, Kind.BED, (1, 2)), site)
        group = tuple(grow_sleeping(floor, room, (), bed, Random(2)))
        self.assertEqual(len(group), 2)
        self.assertEqual(group[1].site.position, (2, 4))
        cat = RoomCatalogue(floor, room)
        part = cat.compile(Kind.BED, (1, 2))
        candidate = next(c for c in part.candidates if c.anchor == (7, 4) and c.pose == site.pose)
        self.assertIsNone(relocate(RoomAccess(floor, room, ()), (), group, candidate,
                                  member_positions(group, candidate)))
        self.assertEqual(group[1].site.position, (2, 4))

    def test_bed_survives_failed_attachments_in_acquisition(self) -> None:
        floor = fixture(3, 3)
        cat = RoomCatalogue(floor, floor.analysis.rooms[1])
        # The two landings reserve both head-side positions.
        site = RoomAccess(floor, cat.room, ()).inspect(Kind.BED, (2, 1), BedPose(1, 2, "north"))
        assert isinstance(site, RectSite)
        bed = Placement(SizedOffering(1, Kind.BED, (1, 2)), site)
        result = grow_sleeping(floor, cat.room, (), bed, Random(2))
        self.assertEqual(result, [bed])
        self.assertEqual(assess_activities(floor, 1, result).sleeping_places, 1)

    def test_reflow_moves_a_sleeping_group(self) -> None:
        floor = fixture(11, 9)
        room = floor.analysis.rooms[1]
        cat = RoomCatalogue(floor, room)
        site = RoomAccess(floor, room, ()).inspect(Kind.BED, (5, 4), BedPose(2, 3, "north"))
        assert isinstance(site, RectSite)
        bed = Placement(SizedOffering(1, Kind.BED, (2, 3)), site)
        items = tuple(grow_sleeping(floor, room, (), bed, Random(2)))
        cat.commit(items)
        group = FurnitureAssembly(AssemblyKind.SLEEPING, (1, 2, 3))
        result = reflow(cat, items, (group,))
        self.assertNotEqual(result[0].site.position, bed.site.position)
        primary = result[0].site
        assert isinstance(primary, RectSite) and isinstance(primary.pose, BedPose)
        self.assertEqual({p.site.position for p in result[1:]}, set(primary.pose.head_neighbors(primary.position)))
        self.assertEqual(assess_activities(floor, 1, result).sleeping_places, 2)
        self.assertEqual(assess_activities(floor, 1, result).storage_facilities, 2)

    def test_cabinet_storage_and_rng_isolation(self) -> None:
        floor = fixture()
        cat = RoomCatalogue(floor, floor.analysis.rooms[1])
        cabinet = acquire(cat, Kind.CABINET, 1, 2., 0., Random(5))
        self.assertEqual(assess_activities(floor, 1, cabinet).storage_facilities, 1)
        self.assertEqual(cabinet[0].offering.kind, Kind.CABINET)
        cat.commit(cabinet)
        state = RoomAccess(floor, cat.room, cabinet)
        self.assertNotIsInstance(state.inspect(Kind.CHAIR, cabinet[0].site.working_face, Pose()), Site)
        spec = InventorySettings((0, 0, 0, 0, 0, 0, 0, 1), 4)
        self.assertGreater(dict(spec.contributions)[Kind.CABINET][-1], 0)
        draws = []
        for seed in (1, 2):
            cat = RoomCatalogue(floor, floor.analysis.rooms[1])
            rng = Random(47)
            members = acquire(cat, AssemblyKind.SLEEPING, 1, 3., 0., rng, cabinet_rng=Random(seed))
            draws.append((members[0], rng.getstate()))
        self.assertEqual(draws[0], draws[1])
        self.assertEqual(furnish_room(floor, 1, spec), furnish_room(floor, 1, spec))
