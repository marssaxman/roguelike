from random import Random
from unittest import TestCase
from unittest.mock import patch

from furnishing import Kind, Placement, Pose, Site, SizedOffering
from furnishing.catalogue import RoomCatalogue, anchors_mask
from furnishing.connectivity import RoomBits
from furnishing.geometry import RoomAccess, RejectedPose, poses_for
from furnishing.model import Rejection
from furnishing.placement import acquire
from tower_lab_model import prepare_geometry, Settings
from test_furnishing_geometry import fixture


class CatalogueTests(TestCase):
    def test_anchors_handle_gaps_and_edges(self) -> None:
        tiles=[(x,y) for x in range(3) for y in range(3)]
        for mask in (0b111111111, 0b111101111, 0b001001111):
            interior=frozenset(p for i,p in enumerate(tiles) if mask>>i&1)
            bits=RoomBits(interior)
            for pose in (Pose(),Pose(2,1),Pose(1,2),Pose(2,2),Pose(3,1)):
                self.assertEqual(bits.decode(anchors_mask(bits,pose.offsets)),
                                 frozenset(p for p in interior if pose.footprint(p)<=interior))

    def test_lazy_intrinsic_geometry_and_reverse_indices(self) -> None:
        for name in ("l-shaped","three-endpoints","narrow"):
            floor=prepare_geometry(Settings(scenario=name)).floor
            room=floor.analysis.rooms[1]
            catalogue=RoomCatalogue(floor,room)
            self.assertFalse(catalogue.partitions)
            state=RoomAccess(floor,room,())
            for kind,size in ((Kind.BOOKCASE,(1,3)),(Kind.BED,(2,3)),(Kind.CHAIR,(1,1)),(Kind.WORKTABLE,(2,3))):
                partition=catalogue.compile(kind,size)
                actual={(c.anchor,c.pose) for c in partition.candidates}
                for pose in poses_for(SizedOffering(1,kind,size)):
                    for anchor in room.tiles:
                        if isinstance(state.inspect(kind,anchor,pose),Site):
                            self.assertIn((anchor,pose),actual)
                for index,c in enumerate(partition.candidates):
                    self.assertTrue(c.footprint<=room.tiles)
                    self.assertFalse(c.footprint&catalogue.protected)
                    for point in c.footprint:
                        self.assertTrue(partition.occupies[point]&(1<<index))

    def test_late_partition_matches_eager_exclusions_and_influence(self) -> None:
        floor=fixture(9,9);room=floor.analysis.rooms[1]
        eager=RoomCatalogue(floor,room);late=RoomCatalogue(floor,room)
        partition=eager.compile(Kind.WORKTABLE,(2,3))
        eager.influence(Kind.WORKTABLE)
        site=RoomAccess(floor,room,()).inspect(Kind.RANGE,(1,5),Pose())
        assert isinstance(site,Site)
        item=Placement(SizedOffering(1,Kind.RANGE),site)
        for catalogue in (eager,late):
            catalogue.commit([item])
        other=late.compile(Kind.WORKTABLE,(2,3))
        self.assertEqual(partition.available,other.available)
        self.assertEqual(eager.influence(Kind.WORKTABLE),late.influence(Kind.WORKTABLE))
        for i,c in enumerate(partition.candidates):
            if c.footprint&(eager.occupied|eager.faces):
                self.assertFalse(partition.available&(1<<i))

    def test_monotonic_exact_rejection(self) -> None:
        floor=fixture(5,5);catalogue=RoomCatalogue(floor,floor.analysis.rooms[1])
        partition=catalogue.compile(Kind.CHAIR,(1,1))
        with patch.object(RoomAccess,'inspect',return_value=RejectedPose(Rejection.ISOLATES_FLOOR)):
            self.assertFalse(acquire(catalogue,Kind.CHAIR,1,1.,0.,Random(29)))
        self.assertEqual(partition.available,0)
        self.assertFalse(catalogue.occupied)
        self.assertFalse(acquire(catalogue,Kind.CHAIR,1,1.,0.,Random(29)))
