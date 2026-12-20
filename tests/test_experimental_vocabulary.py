from unittest import TestCase

from activity_lab.vocabulary import assess_expanded
from furnishing import Kind, InventorySettings, Placement, Pose, RectSite, Site, SizedOffering, furnish_room
from furnishing.experimental import EXTRA_KINDS
from furnishing.geometry import BedPose, RoomAccess, poses_for, sizes_for
from test_furnishing_geometry import fixture


class ExpandedVocabularyTests(TestCase):
    def test_old_vector_and_padded_vector_match(self) -> None:
        floor = fixture()
        old = furnish_room(floor,1,InventorySettings((.7,.4,.3,.6),29))
        padded = furnish_room(floor,1,InventorySettings((.7,.4,.3,.6,0,0,0,0),29))
        self.assertEqual(old,padded)
        self.assertFalse(any(p.offering.kind in EXTRA_KINDS for p in old[0].placements))

    def test_every_new_kind_has_legal_geometry(self) -> None:
        floor = fixture()
        room = floor.analysis.rooms[1]
        for kind in EXTRA_KINDS:
            state = RoomAccess(floor,room,())
            for size in sizes_for(kind):
                legal = [state.inspect(kind,anchor,pose) for pose in poses_for(SizedOffering(1,kind,size))
                         for anchor in sorted(room.tiles)]
                self.assertTrue(any(isinstance(site,Site) for site in legal), (kind,size))

    def test_bed_head_and_access(self) -> None:
        floor = fixture()
        room = floor.analysis.rooms[1]
        pose = BedPose(1,2,"north")
        site = RoomAccess(floor,room,()).inspect(Kind.BED,(5,3),pose)
        assert isinstance(site,RectSite)
        self.assertNotIn((5,2),site.interactions)
        self.assertIn((4,3),site.interactions)
        p = Placement(SizedOffering(1,Kind.BED,(1,2)),site)
        actual = assess_expanded(floor,1,(p,))
        self.assertEqual(actual["sleeping_places"],1)
        self.assertEqual(actual["expanded_opportunities"]["sleeping"][0]["capacity"],1)
        # All remaining access points are covered by blocking objects. Measurement
        # is independent of the generator and must report no sleeping opportunity.
        block = tuple(Placement(SizedOffering(i+2,Kind.CHEST),Site(1,point,point))
                      for i,point in enumerate(sorted(site.interactions)))
        self.assertEqual(assess_expanded(floor,1,(p,*block))["sleeping_places"],0)

    def test_new_capacity_uses_physical_access(self) -> None:
        floor = fixture(11,9)
        room = floor.analysis.rooms[1]
        items: list[Placement] = []
        for kind, anchor, pose, size in (
            (Kind.BATHTUB,(3,3),Pose(1,2),(1,2)),
            (Kind.WASHSTAND,(7,1),Pose(),(1,1)),
            (Kind.SETTEE,(3,9),Pose(3,1,"south"),(1,3)),
            (Kind.ARMCHAIR,(8,5),Pose(),(1,1)),
            (Kind.CHEST,(10,7),Pose(),(1,1)),
        ):
            site = RoomAccess(floor,room,items).inspect(kind,anchor,pose)
            assert isinstance(site,Site),(kind,site)
            items.append(Placement(SizedOffering(len(items)+1,kind,size),site))
        result = assess_expanded(floor,1,items)
        self.assertEqual(result["bathing_facilities"],2)
        self.assertEqual(result["comfortable_seats"],4)
        self.assertEqual(result["storage_facilities"],1)
        state = RoomAccess(floor,room,items)
        self.assertEqual(state.free,state.reached)
        self.assertTrue(state.ordinary.network.connected)
