"""Mechanical continuity of every interior tile, independently of ordinary endpoints."""

from unittest import TestCase

from tower_lab_model import Settings, prepare_geometry
from furnishing import AssemblyKind, InventorySettings, Kind, Placement, Pose, RectSite, SizedOffering, furnish_room
from furnishing.assemblies import build_assembly, evaluate_assembly_poses
from furnishing.circulation import endpoints, ordinary_network
from furnishing.geometry import RoomAccess, RejectedPose, PoseRejections, occupied_tiles
from furnishing.model import Rejection, Site, _walk
from test_furnishing_geometry import fixture


class FloorContinuityTests(TestCase):
    def test_archived_six_tile_aisle(self) -> None:
        floor = prepare_geometry(Settings(seed=42,floor=8)).floor
        room = floor.analysis.rooms[5]
        initial = RoomAccess(floor,room,())
        table = initial.inspect(Kind.WORKTABLE,(17,26),Pose(2,6))
        self.assertIsInstance(table,RectSite)
        assert isinstance(table,RectSite)
        placed = (Placement(SizedOffering(1,Kind.WORKTABLE,(2,6)),table),)
        state = RoomAccess(floor,room,placed)
        second = Pose(2,3).footprint((18,23))
        # The old invariant held: both entrances could still communicate.
        clear = room.tiles - occupied_tiles(table) - second
        self.assertTrue(ordinary_network(endpoints(floor,room),clear).connected)
        reached = _walk(min(endpoints(floor,room)),clear)[0]
        self.assertEqual(clear-reached.keys(),frozenset((19,y) for y in range(26,32)))
        self.assertEqual(state.inspect(Kind.WORKTABLE,(18,23),Pose(2,3)),
                         RejectedPose(Rejection.ISOLATES_FLOOR,(19,26)))
        rejected: PoseRejections = {}
        poses = evaluate_assembly_poses(floor,5,SizedOffering(2,Kind.WORKTABLE,(2,3)),placed,1.,.5,rejected)
        self.assertEqual(rejected[(18,23),Pose(2,3)],Rejection.ISOLATES_FLOOR)
        self.assertFalse(any(p.site.position==(18,23) and isinstance(p.site,RectSite) and
                             p.site.pose==Pose(2,3) for p in poses))
        legal = state.inspect(Kind.WORKTABLE,(17,21),Pose(1,2))
        self.assertIsInstance(legal,RectSite)
        assert isinstance(legal,RectSite)
        remaining = state.free - occupied_tiles(legal)
        self.assertEqual(state.candidate_reached,remaining)

    def test_chair_passable_mechanically_but_ordinary_routes_protected(self) -> None:
        floor = fixture(5,2)
        room = floor.analysis.rooms[1]
        state = RoomAccess(floor,room,())
        seat = state.inspect(Kind.CHAIR,(3,1),Pose())
        assert isinstance(seat,Site)
        placed = (Placement(SizedOffering(1,Kind.CHAIR),seat),)
        state = RoomAccess(floor,room,placed)
        self.assertIn((3,1),state.reached)
        self.assertNotIn((3,1),state.ordinary.network.clear)
        self.assertEqual(state.inspect(Kind.CHAIR,(3,2),Pose()),
                         RejectedPose(Rejection.BLOCKS_CIRCULATION,(5,1)))

    def test_assembly_and_independent_placement_preserve_continuity(self) -> None:
        floor = prepare_geometry(Settings(seed=42,floor=8)).floor
        room = floor.analysis.rooms[5]
        for kind in (AssemblyKind.DINING_SET,AssemblyKind.WRITING_STATION):
            layout,_,_,_ = build_assembly(floor,5,kind,(),1,29,0,1.,lambda:None,False)
            state = RoomAccess(floor,room,layout.placements)
            self.assertEqual(state.reached,state.free)
            self.assertTrue(state.ordinary.network.connected)
        layout,_ = furnish_room(floor,5,InventorySettings((0,1,1,.5),47))
        state = RoomAccess(floor,room,layout.placements)
        self.assertEqual(state.reached,state.free)
        self.assertTrue(state.ordinary.network.connected)
