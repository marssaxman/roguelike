from unittest import TestCase

from carpets import Rect, _local_rugs, plan_carpets
from decoration import decorate
from furnishing import (
    AssemblyKind, BedPose, FurnishedFloor, FurnishedRoom, FurnitureAssembly, Kind,
    Offering, Placement, Pose, RectSite, Site,
)
from furnishing.assemblies import groups_for
from generation_seeds import GenerationSeeds
from test_furnishing_geometry import fixture


def local(*items: Placement, budget: int, assemblies: tuple[FurnitureAssembly, ...] = ()) -> list[Rect]:
    floor = fixture()
    room = FurnishedRoom(1, (0.,)*8, 1., 0, items, assemblies, None)
    available = floor.analysis.rooms[1].tiles - floor.landings
    return _local_rugs(room, Rect(1, 1, 11, 7), available, groups_for(items, assemblies), budget)


class CarpetTests(TestCase):
    def test_bed_foot_and_settee_front_follow_the_back(self) -> None:
        for pose, expected in (
            (BedPose(2, 3, "north"), Rect(3, 3, 6, 5)),
            (BedPose(2, 3, "south"), Rect(3, 1, 6, 3)),
            (BedPose(3, 2, "east"), Rect(3, 1, 5, 4)),
            (BedPose(3, 2, "west"), Rect(5, 1, 7, 4)),
        ):
            bed = Placement(Offering(1, Kind.BED), RectSite(1, (4, 2), (3, 2), pose))
            self.assertEqual(local(bed, budget=12), [expected])
        settee = Placement(Offering(1, Kind.SETTEE), RectSite(1, (1, 7), (1, 6), Pose(2, 1, "south")))
        self.assertEqual(local(settee, budget=9), [Rect(2, 4, 4, 6)])

    def test_only_assemblies_get_dining_and_writing_rugs(self) -> None:
        table = Placement(Offering(1, Kind.WORKTABLE), Site(1, (5, 4), (5, 5)))
        chair = Placement(Offering(2, Kind.CHAIR), Site(1, (5, 5), (5, 5)))
        dining = (FurnitureAssembly(AssemblyKind.DINING_SET, (1, 2)),)
        self.assertFalse(local(table, chair, budget=12))
        self.assertEqual(local(table, chair, assemblies=dining, budget=12), [Rect(4, 3, 6, 6)])
        self.assertEqual(local(table, chair, assemblies=dining, budget=9), [Rect(4, 3, 6, 5)])
        desk = Placement(Offering(1, Kind.DESK), table.site)
        writing = (FurnitureAssembly(AssemblyKind.WRITING_STATION, (1, 2)),)
        self.assertEqual(local(desk, chair, assemblies=writing, budget=9), [Rect(4, 4, 6, 6)])

    def test_join_counts_overlap_once_and_charges_for_the_gap(self) -> None:
        def seat(identity: int, x: int) -> Placement:
            return Placement(Offering(identity, Kind.ARMCHAIR), Site(1, (x, 4), (x, 5)))

        first, second = seat(1, 3), seat(2, 7)
        separate = [Rect(2, 3, 4, 5), Rect(6, 3, 8, 5)]
        self.assertEqual(local(first, seat(2, 4), budget=12), [Rect(2, 3, 5, 5)])
        self.assertEqual(local(first, second, budget=17), separate[:1])
        self.assertEqual(local(first, second, budget=20), separate)
        self.assertEqual(local(first, second, budget=21), [Rect(2, 3, 8, 5)])
        cabinet = Placement(Offering(3, Kind.CABINET), Site(1, (5, 4), (5, 5)))
        self.assertEqual(local(first, second, cabinet, budget=21), separate)

    def test_join_keeps_both_writing_stations_when_a_seat_bridges_them(self) -> None:
        items = []
        stations = []
        for identity, x in ((1, 3), (3, 9)):
            items.append(Placement(Offering(identity, Kind.DESK), Site(1, (x, 3), (x, 4))))
            items.append(Placement(Offering(identity+1, Kind.CHAIR), Site(1, (x, 4), (x, 4))))
            stations.append(FurnitureAssembly(AssemblyKind.WRITING_STATION, (identity, identity+1)))
        seat = Placement(Offering(5, Kind.ARMCHAIR), Site(1, (6, 4), (6, 5)))
        self.assertEqual(local(*items, seat, assemblies=tuple(stations), budget=27), [Rect(2, 3, 10, 5)])

    def test_wet_fixtures_block_the_inset_but_leave_the_bed_eligible(self) -> None:
        seeds = GenerationSeeds(0)
        bed = Placement(Offering(1, Kind.BED), RectSite(1, (3, 2), (2, 2), BedPose(1, 2, "north")))

        def plan(*extra: Placement, bathing: float = 0.) -> list[Rect]:
            demand = (0., 0., 0., 0., 1., bathing, 0., 0.)
            room = FurnishedRoom(1, demand, 1., 0, (bed, *extra), (), None)
            furnished = FurnishedFloor(fixture(), {1: room})
            _, goals = decorate(furnished, seeds, 1)
            return [rug.rect for rug in plan_carpets(furnished, goals, seeds, 1)]

        self.assertEqual(plan(), [Rect(2, 2, 10, 6)])
        bedside = [Rect(2, 2, 4, 4)]
        self.assertEqual(plan(bathing=4.), bedside)
        tub = Placement(Offering(2, Kind.BATHTUB), RectSite(1, (8, 4), (7, 4), Pose(2, 1)))
        self.assertEqual(plan(tub), bedside)
        for kind in (Kind.RANGE, Kind.WASHSTAND):
            self.assertEqual(plan(Placement(Offering(2, kind), Site(1, (11, 4), (10, 4)))), bedside)
            self.assertFalse(plan(Placement(Offering(2, kind), Site(1, (1, 4), (2, 4)))))
