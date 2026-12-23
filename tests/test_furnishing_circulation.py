from dataclasses import replace
from unittest import TestCase

from furnishing.activities import room_affordances
from furnishing.circulation import endpoints, ordinary_network
from furnishing.model import Kind, Placement, Rejection, Site, _walk
from furnishing.geometry import Pose, RectSite, RejectedPose, RoomAccess, SizedOffering, occupied_tiles
from furnishing.assessment import assess_room_affordances, ordinary_use
from furnishing.use import UseAvailability
from tower_lab_model import Settings, prepare_geometry


class CirculationTests(TestCase):
    def test_availability_only_matches_full_affordances(self) -> None:
        floor = prepare_geometry(Settings(scenario="table-large")).floor
        room = floor.analysis.rooms[1]
        desk = RoomAccess(floor, room, ()).inspect(Kind.DESK, (5, 5), Pose())
        assert isinstance(desk, Site)
        placed = (Placement(SizedOffering(1, Kind.DESK), desk),)
        chair = RoomAccess(floor, room, placed).inspect(Kind.CHAIR, desk.working_face, Pose())
        assert isinstance(chair, Site)
        seated = placed + (Placement(SizedOffering(2, Kind.CHAIR), chair),)
        root = min(endpoints(floor, room))
        blocked = seated + (Placement(SizedOffering(3, Kind.CHAIR), Site(1, root, root)),)
        for furnishings in ((), placed, seated, blocked):
            full = assess_room_affordances(floor, 1, furnishings)
            fast = room_affordances(floor, 1, furnishings)
            self.assertEqual(fast.uses, {
                identity: UseAvailability(use.standing, use.seated) for identity, use in full.uses.items()
            })
            self.assertEqual(replace(fast, uses={}), replace(full, uses={}))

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
            network=ordinary_network(endpoints(floor,room),room.tiles-occupied)
            self.assertTrue(network.connected)
            for tile in network.clear:
                critical=not network.endpoints.issubset(_walk(min(network.endpoints),network.clear-{tile})[0])
                self.assertEqual(network.critical(tile),critical)
