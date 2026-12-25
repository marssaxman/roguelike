"""All bare floor stays connected. Historical bad layouts are permanent fixtures."""
import json
from pathlib import Path
from unittest import TestCase

from floor_analysis import analyze_floor
from furnishing import Kind, Placement, Pose, RectSite, SizedOffering, Site, BedPose, prepare_floor, furnish_room, InventorySettings
from furnishing.circulation import endpoints, ordinary_network
from furnishing.geometry import RoomAccess, RejectedPose, occupied_tiles
from furnishing.model import FurnishingFloor, Rejection, _walk
from maze.basemap import Builder
from tower_lab_model import Settings, prepare_geometry
from test_furnishing_geometry import fixture


def archived_gallery_room() -> FurnishingFloor:
    """R-494570 has two open passages at the southwest corner of room 14."""
    builder = Builder((17, 22))
    for x in range(5, 16):
        for y in range(13, 20):
            builder.place_floor(x, y, 14)
        builder.place_pillar(x, 12)
        builder.place_horz_wall(x, 20, 14, 20)
    for y in range(13, 20):
        builder.place_vert_wall(4, y, 13, 14)
        builder.place_pillar(16, y)
    builder.place_floor(3, 19, 13)
    builder.place_floor(7, 21, 20)
    builder.open_passage(4, 19, 13, 14)
    builder.open_passage(7, 20, 14, 20)
    base = builder.build()
    base.entry, base.exit = (3, 19), (7, 21)
    return prepare_floor(analyze_floor(base))


class FloorContinuityTests(TestCase):
    def test_archived_six_tile_aisle(self) -> None:
        floor=prepare_geometry(Settings(seed=42,floor=8)).floor
        room=floor.analysis.rooms[5]
        table=RoomAccess(floor,room,()).inspect(Kind.WORKTABLE,(17,26),Pose(2,6))
        assert isinstance(table,RectSite)
        placed=(Placement(SizedOffering(1,Kind.WORKTABLE,(2,6)),table),)
        state=RoomAccess(floor,room,placed)
        clear=room.tiles-occupied_tiles(table)-Pose(2,3).footprint((18,23))
        self.assertTrue(ordinary_network(endpoints(floor,room),clear).connected)
        self.assertEqual(clear-_walk(min(endpoints(floor,room)),clear)[0].keys(),frozenset((19,y) for y in range(26,32)))
        self.assertEqual(state.inspect(Kind.WORKTABLE,(18,23),Pose(2,3)),RejectedPose(Rejection.ISOLATES_FLOOR,(19,26)))
        self.assertIsInstance(state.inspect(Kind.WORKTABLE,(17,21),Pose(1,2)),RectSite)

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

    def test_four_gallery_failures(self) -> None:
        path=Path(__file__).parent/'fixtures/isolated-floor.json'
        cases=json.loads(path.read_text())
        for case in cases:
            with self.subTest(case=case['id']):
                if case['id'] == 'R-494570':
                    floor = archived_gallery_room()
                else:
                    floor = prepare_geometry(Settings(seed=case['tower'], floor=case['level'])).floor
                rid=case['room'];room=floor.analysis.rooms[rid]
                items=[]
                for identity,name,size,anchor,face,orientation in case['placements']:
                    kind=Kind(name);site: Site
                    if orientation is None:
                        site=Site(rid,tuple(anchor),tuple(face))
                    else:
                        pose=(BedPose if kind is Kind.BED else Pose)(*orientation)
                        site=RectSite(rid,tuple(anchor),tuple(face),pose)
                    items.append(Placement(SizedOffering(identity,kind,tuple(size)),site))
                clear=room.tiles-{p for item in items for p in occupied_tiles(item.site)}
                lost=clear-_walk(min(endpoints(floor,room)),clear)[0].keys()
                self.assertEqual(lost,{tuple(p) for p in case['lost']})
                prefix: list[Placement]=[]
                for index,item in enumerate(items):
                    site=item.site
                    result=RoomAccess(floor,room,prefix).inspect(item.offering.kind,site.position,site.pose if isinstance(site,RectSite) else Pose())
                    if isinstance(result,RejectedPose):
                        expected=case['first_rejection']
                        self.assertEqual(index,expected['index'])
                        self.assertEqual(result.reason.name,expected['reason'])
                        self.assertEqual(result.point,tuple(expected['point']))
                        break
                    prefix.append(item)
                else:
                    self.fail("Historical disconnected floor was accepted")
