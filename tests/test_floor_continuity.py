"""All bare floor stays connected, including pockets beyond a usable route."""
from unittest import TestCase

from floor_analysis import analyze_floor
from furnishing import (BedPose, InventorySettings, Kind, Placement, Pose, RectSite, Site,
                        SizedOffering, furnish_room, prepare_floor)
from furnishing.circulation import endpoints, ordinary_network
from furnishing.geometry import RoomAccess, RejectedPose, occupied_tiles, sizes_for
from furnishing.model import Rejection, _walk
from maze.basemap import Builder, Position
from tower_lab_model import Settings, prepare_geometry
from test_furnishing_geometry import fixture, rectangular_floor


class FloorContinuityTests(TestCase):
    def test_six_tile_aisle(self) -> None:
        base = rectangular_floor(3, 11).build()
        base.entry, base.exit = (1, 3), (3, 2)
        floor = prepare_floor(analyze_floor(base))
        room = floor.analysis.rooms[1]
        table=RoomAccess(floor,room,()).inspect(Kind.WORKTABLE,(1,6),Pose(2,6))
        assert isinstance(table,RectSite)
        placed=(Placement(SizedOffering(1,Kind.WORKTABLE,(2,6)),table),)
        state=RoomAccess(floor,room,placed)
        clear=room.tiles-occupied_tiles(table)-Pose(2,3).footprint((2,3))
        self.assertTrue(ordinary_network(endpoints(floor,room),clear).connected)
        self.assertEqual(clear-_walk(min(endpoints(floor,room)),clear)[0].keys(),frozenset((3,y) for y in range(6,12)))
        self.assertEqual(state.inspect(Kind.WORKTABLE,(2,3),Pose(2,3)),RejectedPose(Rejection.ISOLATES_FLOOR,(3,6)))
        self.assertIsInstance(state.inspect(Kind.WORKTABLE,(1,1),Pose(1,2)),RectSite)

    def test_chair_and_solid_corner_barricades(self) -> None:
        floor=fixture(5,5);room=floor.analysis.rooms[1]
        for first,second in ((Kind.CHAIR,Kind.CHAIR),(Kind.WORKTABLE,Kind.CHAIR),(Kind.CHAIR,Kind.WORKTABLE)):
            site=RoomAccess(floor,room,()).inspect(first,(1,4),Pose())
            assert isinstance(site,Site)
            state=RoomAccess(floor,room,(Placement(SizedOffering(1,first),site),))
            self.assertEqual(state.inspect(second,(2,5),Pose()),RejectedPose(Rejection.ISOLATES_FLOOR,(1,5)))
            self.assertIsInstance(state.inspect(Kind.CHAIR,(3,5),Pose()),Site)

    def test_dead_end_single_opening(self) -> None:
        builder=Builder((7,10))
        for x in range(1,6):
            for y in range(1,6):builder.place_floor(x,y,1)
            builder.place_horz_wall(x,6,1,2)
            for y in (7,8):builder.place_floor(x,y,2)
        builder.open_door(3,6,1,2)
        base=builder.build();base.entry,base.exit=(1,7),(5,7)
        floor=prepare_floor(analyze_floor(base));room=floor.analysis.rooms[1]
        self.assertEqual(len(endpoints(floor,room)),1)
        first=RoomAccess(floor,room,()).inspect(Kind.CHAIR,(1,4),Pose())
        assert isinstance(first,Site)
        state=RoomAccess(floor,room,(Placement(SizedOffering(1,Kind.CHAIR),first),))
        self.assertEqual(state.inspect(Kind.CHAIR,(2,5),Pose()),RejectedPose(Rejection.ISOLATES_FLOOR,(1,5)))

    def test_empty_and_rerouted_narrow_rooms(self) -> None:
        floor=prepare_geometry(Settings(scenario="three-endpoints")).floor
        room=floor.analysis.rooms[1]
        empty=RoomAccess(floor,room,())
        self.assertEqual(empty.ordinary_clear,empty.ordinary_reached)
        self.assertEqual(empty.inspect(Kind.CHAIR,(4,5),Pose()),RejectedPose(Rejection.BLOCKS_CIRCULATION,(4,6)))
        layout,_=furnish_room(floor,1,InventorySettings((1,1,1,1),47))
        state=RoomAccess(floor,room,layout.placements)
        self.assertEqual(state.ordinary_clear,state.ordinary_reached)
        self.assertEqual(state.reached,state.free)

    def check_isolation(self, width: int, height: int, entry: Position, exit: Position | None,
                        placements: list[tuple[Kind, Position, Pose]], pocket: Position) -> None:
        base = rectangular_floor(width, height).build()
        base.entry, base.exit = entry, exit
        floor = prepare_floor(analyze_floor(base))
        room = floor.analysis.rooms[1]
        prefix: list[Placement] = []
        for kind, anchor, pose in placements[:-1]:
            site = RoomAccess(floor, room, prefix).inspect(kind, anchor, pose)
            assert isinstance(site, Site)
            size = next(s for s in sizes_for(kind) if sorted(s) == sorted((pose.width, pose.height)))
            prefix.append(Placement(SizedOffering(len(prefix) + 1, kind, size), site))

        kind, anchor, pose = placements[-1]
        state = RoomAccess(floor, room, prefix)
        clear = state.ordinary_clear - pose.footprint(anchor)
        reached, _ = _walk(entry, clear)
        self.assertTrue(state.endpoints.issubset(reached))
        self.assertIn(pocket, clear - reached.keys())
        self.assertEqual(state.inspect(kind, anchor, pose), RejectedPose(Rejection.ISOLATES_FLOOR, pocket))

    def test_table_traps_floor_beside_a_chair(self) -> None:
        self.check_isolation(11, 11, (1, 8), (11, 1), [
            (Kind.BED, (8, 2), BedPose(2, 3, "south")),
            (Kind.BED, (6, 7), BedPose(3, 2, "west")),
            (Kind.ARMCHAIR, (10, 4), Pose()),
            (Kind.CABINET, (9, 1), Pose()),
            (Kind.CHAIR, (1, 4), Pose()),
            (Kind.WORKTABLE, (2, 4), Pose(6, 2)),
        ], (1, 1))

    def test_table_seals_off_storage_corner(self) -> None:
        self.check_isolation(11, 7, (1, 7), (3, 7), [
            (Kind.CUPBOARD, (10, 7), Pose()),
            (Kind.BED, (4, 2), BedPose(1, 2, "north")),
            (Kind.WASHSTAND, (7, 7), Pose()),
            (Kind.CABINET, (2, 2), Pose()),
            (Kind.CHAIR, (1, 6), Pose()),
            (Kind.RANGE, (11, 1), Pose()),
            (Kind.BED, (7, 1), BedPose(2, 3, "north")),
            (Kind.CHEST, (4, 6), Pose(1, 2)),
            (Kind.RANGE, (11, 7), Pose()),
            (Kind.WORKTABLE, (2, 5), Pose(4, 1)),
        ], (1, 1))

    def test_chair_cuts_off_far_end_of_narrow_room(self) -> None:
        self.check_isolation(7, 3, (1, 1), None, [
            (Kind.WORKTABLE, (3, 1), Pose(3, 2)),
            (Kind.CHAIR, (2, 1), Pose()),
            (Kind.CHAIR, (4, 3), Pose()),
        ], (5, 3))

    def test_second_table_closes_gap_in_narrow_room(self) -> None:
        self.check_isolation(7, 3, (1, 1), None, [
            (Kind.WORKTABLE, (3, 1), Pose(1, 2)),
            (Kind.CHAIR, (4, 1), Pose()),
            (Kind.CHAIR, (2, 2), Pose()),
            (Kind.CHAIR, (2, 1), Pose()),
            (Kind.CHAIR, (4, 2), Pose()),
            (Kind.WORKTABLE, (5, 2), Pose(3, 1)),
        ], (5, 1))
