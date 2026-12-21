from unittest import TestCase

from floor_analysis import analyze_floor
from furnishing.model import FurnishingFloor, Kind, Offering, Placement, Rejection, Site, prepare_floor
from furnishing.geometry import (
    Pose, RectSite, RejectedPose, SizedOffering, RoomAccess,
    occupied_tiles, poses_for, required_tiles, usable_interactions,
)
from furnishing.model import _walk
from maze.basemap import Builder


def rectangular_floor(width: int, height: int) -> Builder:
    builder = Builder((width + 2, height + 2))
    for x in range(1, width + 1):
        for y in range(1, height + 1):
            builder.place_floor(x, y, 1)
        builder.place_pillar(x, 0)
        builder.place_pillar(x, height + 1)
    for y in range(1, height + 1):
        builder.place_pillar(0, y)
        builder.place_pillar(width + 1, y)
    return builder



def fixture(width: int = 11, height: int = 7) -> FurnishingFloor:
    base = rectangular_floor(width, height).build()
    base.entry, base.exit = (1, 1), (width, 1)
    return prepare_floor(analyze_floor(base))


def inspect_pose(floor: FurnishingFloor, offering: Offering, placed: tuple[Placement,...],
                 anchor: tuple[int,int], pose: Pose) -> Site | RejectedPose:
    return RoomAccess(floor,floor.analysis.rooms[1],placed).inspect(offering.kind,anchor,pose)


def legal_rectangular_sites(floor: FurnishingFloor, offering: Offering, placed: tuple[Placement,...]) -> list[Site]:
    # Independent coordinate enumeration for geometry tests only.
    state=RoomAccess(floor,floor.analysis.rooms[1],placed)
    return [site for anchor in state.room.tiles for pose in poses_for(offering)
            if isinstance(site:=state.inspect(offering.kind,anchor,pose),Site)]


class RectangleGeometryTests(TestCase):
    def test_table_footprint_and_symmetry(self) -> None:
        floor = fixture()
        offering = SizedOffering(1, Kind.WORKTABLE, (2, 8))
        self.assertEqual(poses_for(offering), (Pose(2, 8), Pose(8, 2)))
        site = inspect_pose(floor, offering, (), (2, 3), Pose(8, 2))
        assert isinstance(site, RectSite)
        self.assertEqual(len(site.occupied), 16)
        self.assertEqual(len(site.interactions), 20)
        self.assertEqual(len(usable_interactions(floor, site, floor.analysis.rooms[1].tiles)), 20)
        self.assertEqual(required_tiles(site), frozenset())
        self.assertTrue(all(s.pose == Pose(8, 2) for s in legal_rectangular_sites(floor, offering, ()) if isinstance(s, RectSite)))
        self.assertEqual(poses_for(SizedOffering(1, Kind.WORKTABLE)), (Pose(),))


    def test_flexible_access_survives_blocked_original_face(self) -> None:
        floor = fixture()
        table = SizedOffering(1, Kind.WORKTABLE, (1, 2))
        site = inspect_pose(floor, table, (), (5, 4), Pose(2, 1))
        assert isinstance(site, RectSite)
        placed = (Placement(table, site),)
        desk = Offering(2, Kind.DESK)
        shifted = inspect_pose(floor, desk, placed, site.working_face, Pose())
        self.assertIsInstance(shifted, Site)
        assert isinstance(shifted, Site)
        all_placed = (*placed, Placement(desk, shifted))
        reached = set(_walk(floor.analysis.arrival, floor.walkable-{p for item in all_placed if item.offering.kind is not Kind.CHAIR for p in occupied_tiles(item.site)})[0])
        self.assertTrue(usable_interactions(floor, site, reached))
        self.assertNotIn(site.working_face, reached)


    def test_last_access_and_full_front_are_protected(self) -> None:
        floor = fixture()
        table = SizedOffering(1, Kind.WORKTABLE)
        site = inspect_pose(floor, table, (), (5, 4), Pose())
        assert isinstance(site, RectSite)
        prior = (Placement(table, site),
                 Placement(Offering(2, Kind.DESK), Site(1, (4, 4), (3, 4))),
                 Placement(Offering(3, Kind.DESK), Site(1, (5, 3), (5, 2))),
                 Placement(Offering(4, Kind.DESK), Site(1, (6, 4), (7, 4))))
        result = inspect_pose(floor, Offering(5, Kind.DESK), prior, (5, 5), Pose())
        self.assertEqual(result, RejectedPose(Rejection.BLOCKS_ACCESS, furnishing=1))
        shelf = SizedOffering(6, Kind.BOOKCASE, (1, 6))
        site = inspect_pose(floor, shelf, (), (2, 7), Pose(6, 1, "south"))
        assert isinstance(site, RectSite)
        self.assertEqual(len(required_tiles(site)),6)
        result = inspect_pose(floor, Offering(7, Kind.DESK), (Placement(shelf,site),), (4,6), Pose())
        self.assertEqual(result, RejectedPose(Rejection.WORKING_FACE,(4,6),6))
        result = inspect_pose(floor, shelf, (), (2,5), Pose(6,1,"south"))
        self.assertIsInstance(result, RejectedPose)
        assert isinstance(result, RejectedPose)
        self.assertEqual(result.reason, Rejection.NEEDS_WALL)


    def test_entire_footprint_and_distinct_fronts(self) -> None:
        floor=fixture()
        table=SizedOffering(1,Kind.WORKTABLE,(2,4))
        result=inspect_pose(floor,table,(),(10,4),Pose(4,2))
        assert isinstance(result,RejectedPose)
        self.assertEqual(result.reason,Rejection.OUTSIDE_ROOM)
        corner=[site for site in legal_rectangular_sites(floor,SizedOffering(2,Kind.BOOKCASE),())
                if site.position==(1,7)]
        self.assertEqual(len(corner),2)
        self.assertEqual(len({site.working_face for site in corner}),2)
        self.assertTrue(all(len(occupied_tiles(site))==1 for site in corner))
