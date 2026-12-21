from collections import Counter
from random import Random
from unittest import TestCase
from unittest.mock import patch

from furnishing import Kind, Placement, Pose, Site, SizedOffering, FurnishedFloor
from furnishing.geometry import RoomAccess, RejectedPose, poses_for, wall_backed, occupied_tiles
from furnishing.connectivity import RoomBits
from furnishing.model import Rejection
from furnishing.inventory import InventorySettings, decision_weights
from furnishing.assemblies import AssemblyKind
from furnishing.floor import furnish_assigned_room
from furnishing.activities import assess_activities
from placement_lab.catalogue import RoomCatalogue, Statistics, anchors_mask, lottery
from placement_lab.cases import synthetic, vector_for
from placement_lab.demand import demand_weights
from placement_lab.engine import furnish, acquire
from furnishing.model import _walk

class CatalogueTests(TestCase):
    def test_chair_cannot_be_the_only_way_to_a_corner(self) -> None:
        floor = synthetic("rect-5x5").floor
        room = floor.analysis.rooms[1]
        # Landings (1,1) and (5,5) stay connected. The bare corner
        # (1,5) would be accessible only by crossing a chair.
        chair = RoomAccess(floor, room, ()).inspect(Kind.CHAIR, (1,4), Pose())
        assert isinstance(chair, Site)
        placed = [Placement(SizedOffering(1, Kind.CHAIR), chair)]
        state = RoomAccess(floor, room, placed)
        for kind in (Kind.CHAIR, Kind.WORKTABLE):
            self.assertEqual(state.inspect(kind, (2,5), Pose()),
                             RejectedPose(Rejection.ISOLATES_FLOOR, (1,5)))
        self.assertIsInstance(state.inspect(Kind.CHAIR, (3,5), Pose()), Site)

    def test_erosion_exhaustive_small_masks(self) -> None:
        tiles=[(x,y) for x in range(3) for y in range(3)]
        for mask in range(1,1<<len(tiles)):
            interior=frozenset(p for i,p in enumerate(tiles) if mask>>i&1)
            bits=RoomBits(interior)
            for pose in (Pose(),Pose(2,1),Pose(1,2),Pose(2,2),Pose(3,1)):
                self.assertEqual(bits.decode(anchors_mask(bits,pose.offsets)),
                                 frozenset(p for p in interior if pose.footprint(p)<=interior))

    def test_wall_support_and_intrinsic_candidates(self) -> None:
        for name in ('L','pillar','neck','junction'):
            arch=synthetic(name)
            room=arch.floor.analysis.rooms[1]
            cat=RoomCatalogue(arch.floor,room,Statistics())
            state=RoomAccess(arch.floor,room,())
            for kind,size in ((Kind.BOOKCASE,(1,3)),(Kind.SETTEE,(1,2)),
                              (Kind.BED,(2,3)),(Kind.WORKTABLE,(2,3)),(Kind.CHAIR,(1,1))):
                partition=cat.compile(kind,size)
                actual={(c.anchor,c.pose) for c in partition.candidates}
                self.assertEqual(len(actual),len(partition.candidates))
                for pose in poses_for(SizedOffering(1,kind,size)):
                    for anchor in room.tiles:
                        result=state.inspect(kind,anchor,pose)
                        if isinstance(result,Site):
                            self.assertIn((anchor,pose),actual)
                for index,c in enumerate(partition.candidates):
                    self.assertTrue(c.footprint<=room.tiles)
                    self.assertFalse(c.footprint&cat.protected)
                    if wall_backed(c.pose):
                        self.assertIn(c.anchor,state.supported_anchors(c.pose))
                    for point in c.footprint:
                        self.assertTrue(partition.occupies[point] & (1<<index))

    def test_late_partition_and_field_match_eager(self) -> None:
        arch=synthetic('rect-9x9');room=arch.floor.analysis.rooms[1]
        eager=RoomCatalogue(arch.floor,room,Statistics())
        late=RoomCatalogue(arch.floor,room,Statistics())
        p=eager.compile(Kind.WORKTABLE,(2,3))
        eager.influence(Kind.WORKTABLE)
        site=RoomAccess(arch.floor,room,()).inspect(Kind.RANGE,(1,5),Pose())
        assert isinstance(site,Site)
        item=Placement(SizedOffering(1,Kind.RANGE),site)
        for cat in (eager,late):cat.commit([item])
        q=late.compile(Kind.WORKTABLE,(2,3))
        self.assertEqual(p.available,q.available)
        self.assertEqual(eager.influence(Kind.WORKTABLE),late.influence(Kind.WORKTABLE))
        for i,c in enumerate(p.candidates):
            if c.footprint & (eager.occupied|eager.faces):
                self.assertFalse(p.available & (1<<i))

    def test_deferred_weights_and_conditioned_lottery(self) -> None:
        arch=synthetic('rect-5x5')
        settings=InventorySettings((.5,1,.2,.3,.1,.2,.3,.4),1)
        weights,stop=demand_weights(arch.floor,1,(),settings,Counter(),frozenset())
        original=decision_weights(arch.floor,1,(),settings,0,lambda:None)
        self.assertEqual([d.weight for d in weights],[d.weight for d in original.demands])
        self.assertEqual(stop,original.stop_weight)
        # Remove one inadmissible option, preserving the relative weights
        # of the remaining option and STOP. Independent deterministic draws.
        rng=Random(981);outcomes: Counter[int]=Counter()
        for _ in range(12000):
            values=[7.,2.,3.]
            draw=lottery(values,rng)
            if draw==0: draw=lottery(values[1:],rng)+1
            outcomes[draw]+=1
        self.assertLess(abs(outcomes[1]/12000-.4),.015)

    def test_failed_assembly_does_not_commit(self) -> None:
        arch=synthetic('rect-5x5')
        cat=RoomCatalogue(arch.floor,arch.floor.analysis.rooms[1],Statistics())
        with patch('placement_lab.engine.grow_assembly',return_value=[]):
            result=acquire(cat,AssemblyKind.DINING_SET,1,2.,1.,Random(29))
        self.assertEqual(result,[])
        self.assertEqual(cat.placed,[])
        self.assertEqual(cat.occupied,set())
        self.assertTrue(any(p.available for p in cat.partitions.values()))

    def test_exact_rejection_is_monotonic(self) -> None:
        arch=synthetic('rect-5x5')
        cat=RoomCatalogue(arch.floor,arch.floor.analysis.rooms[1],Statistics())
        p=cat.compile(Kind.CHAIR,(1,1))
        with patch.object(RoomAccess,'inspect',return_value=RejectedPose(Rejection.ISOLATES_FLOOR)):
            self.assertEqual(acquire(cat,Kind.CHAIR,1,1.,0.,Random(29)),[])
        self.assertEqual(p.available,0)
        self.assertEqual(cat.occupied,set())
        self.assertEqual(acquire(cat,Kind.CHAIR,1,1.,0.,Random(29)),[])

    def test_stop_and_physical_replay(self) -> None:
        arch=synthetic('rect-5x5')
        stats=Statistics()
        empty=furnish(arch.floor,1,(0.,)*8,12,stats)
        self.assertEqual(empty.placements,())
        self.assertEqual(stats.counts['compiled'],0)
        for name in ('rect-3x5','L','pillar','neck','junction'):
            arch=synthetic(name)
            vector=vector_for(arch,False)
            first=furnish(arch.floor,1,vector,127)
            self.assertEqual(first,furnish(arch.floor,1,vector,127))
            local=arch.floor.analysis.rooms[1]
            endpoints=(arch.floor.landings|arch.floor.approaches)&local.tiles
            occupied: set[tuple[int,int]]=set()
            blockers: set[tuple[int,int]]=set()
            for p in first.placements:
                cells=occupied_tiles(p.site)
                self.assertTrue(cells<=local.tiles)
                self.assertFalse(cells&(occupied|endpoints))
                occupied.update(cells)
                if p.offering.kind is not Kind.CHAIR:blockers.update(cells)
            self.assertEqual(_walk(min(endpoints),local.tiles-blockers)[0].keys(),local.tiles-blockers)
            self.assertEqual(local.tiles-occupied, _walk(min(endpoints),local.tiles-occupied)[0].keys())
            self.assertEqual(assess_activities(arch.floor,1,first.placements),
                             assess_activities(arch.floor,1,furnish(arch.floor,1,vector,127).placements))

class BlindPresentationTests(TestCase):
    def test_anonymous_pair_has_no_case_metadata(self) -> None:
        from placement_lab.gallery import gallery
        arch=synthetic('rect-5x5')
        vector=vector_for(arch,False)
        a=furnish_assigned_room(arch.floor,1,vector,31)
        b=furnish(arch.floor,1,vector,31)
        html,mapping=gallery('Blind test',[(arch,1,[(
            {'method':'A','tower':42,'seed':31},list(a.placements)),
            ({'method':'B','tower':42,'seed':31},list(b.placements))])],111,'Q')
        self.assertEqual(len(mapping),2)
        self.assertEqual({r['method'] for r in mapping},{'A','B'})
        self.assertNotIn('data-method',html)
        self.assertNotIn('data-seed',html)
        self.assertNotIn('data-tower',html)
        self.assertNotIn('"method":',html)
        for record in mapping:self.assertIn(record['id'],html)
        self.assertEqual(gallery('Blind test',[(arch,1,[
            ({'method':'A','tower':42,'seed':31},list(a.placements)),
            ({'method':'B','tower':42,'seed':31},list(b.placements))])],111,'Q')[1],mapping)
