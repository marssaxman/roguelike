from unittest import TestCase

from furnishing.circulation import RoomCirculation, endpoints, ordinary_network
from furnishing.model import Kind, Placement, Rejection, Site, _walk
from furnishing.geometry import Pose, RectSite, RejectedPose, RoomAccess, SizedOffering, occupied_tiles
from furnishing.use import ordinary_use
from tower_lab_model import Settings, prepare_geometry


class CirculationTests(TestCase):
    def test_off_lane_branch_is_protected(self) -> None:
        geometry = prepare_geometry(Settings(scenario="three-endpoints"))
        floor = geometry.floor
        room = floor.analysis.rooms[1]
        neck = (4,5)
        self.assertNotIn(neck,floor.lane)
        self.assertNotIn(neck,endpoints(floor,room))
        state = RoomAccess(floor, room, ())
        self.assertEqual(state.inspect(Kind.CHAIR, neck, Pose()), RejectedPose(Rejection.BLOCKS_CIRCULATION, (4, 6)))
        self.assertEqual(state.inspect(Kind.CHAIR, (4, 6), Pose()), RejectedPose(Rejection.CIRCULATION_ENDPOINT, (4, 6)))
        side = floor.analysis.rooms[2]
        self.assertEqual(len(endpoints(floor,side)),1)
        self.assertIsInstance(RoomAccess(floor,side,()).inspect(
            Kind.CHAIR,(3,8),Pose()),Site)


    def test_adaptive_can_reroute_entire_footprints_and_preserve_seating(self) -> None:
        geometry = prepare_geometry(Settings(scenario="table-large"))
        floor = geometry.floor
        room = floor.analysis.rooms[1]
        adaptive = RoomAccess(floor,room,())
        point = (5,1)
        self.assertIn(point,floor.lane)
        self.assertIsInstance(adaptive.inspect(Kind.CHAIR,point,Pose()),Site)
        self.assertIsInstance(adaptive.inspect(Kind.WORKTABLE,point,Pose(2,1)),RectSite)
        desk = adaptive.inspect(Kind.DESK,(5,5),Pose())
        assert isinstance(desk,Site)
        placed: tuple[Placement,...] = (Placement(SizedOffering(1,Kind.DESK),desk),)
        chair = RoomAccess(floor,room,placed).inspect(Kind.CHAIR,desk.working_face,Pose())
        assert isinstance(chair,Site)
        placed += (Placement(SizedOffering(2,Kind.CHAIR),chair),)
        occupied = {p:item for item in placed for p in occupied_tiles(item.site)}
        network = ordinary_network(endpoints(floor,room),room.tiles-occupied.keys())
        use = ordinary_use(floor,placed[0],occupied,network.reached,network,{})
        self.assertTrue(network.connected)
        self.assertEqual(use.seated,frozenset({desk.working_face}))
        self.assertEqual(use.critical,frozenset())


    def test_shortcut_matches_unconditional_flood(self) -> None:
        geometry = prepare_geometry(Settings(scenario="l-shaped"))
        floor=geometry.floor
        room=floor.analysis.rooms[1]
        for occupied in (frozenset(), frozenset({(2,2),(3,8),(7,10)})):
            state=RoomCirculation.prepare(floor,room,occupied)
            self.assertFalse(state.invalid)
            for anchor in room.tiles:
                for pose in (Pose(),Pose(1,3),Pose(2,4)):
                    footprint=pose.footprint(anchor)
                    if not footprint <= state.network.clear:
                        continue
                    expected=state.network.endpoints - _walk(min(state.network.endpoints),state.network.clear-footprint)[0].keys()
                    self.assertEqual(bool(state.missing_after(footprint)),bool(expected))
            for tile in state.network.clear:
                critical=not state.network.endpoints.issubset(_walk(min(state.network.endpoints),state.network.clear-{tile})[0])
                self.assertEqual(state.network.critical(tile),critical)
