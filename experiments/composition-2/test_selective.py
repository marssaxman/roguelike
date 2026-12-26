"""Focused room-level tests using real geometry, catalogues and physical records."""
from __future__ import annotations

from random import Random
from unittest import TestCase

from cases import STRESS
from furnishing import (
    BedPose, FurnishedFloor, FurnishedRoom, Kind, Placement, Pose, Site, SizedOffering,
    furnish_assigned_room,
)
from furnishing.assessment import assess_activities
from furnishing.catalogue import Candidate, RoomCatalogue
from furnishing.geometry import RoomAccess
from furnishing_checks import audit
from gallery import Compositor
from layout import generate, group_items, unpack_room
from metrics import evaluate, inventory
from review import render, stress, template
from sdl_support import software_video
from selective import acquire, bedside, moved_seats, reflow
from study import EXTRA, MODES, fixture, furnish, probe


class SelectiveTests(TestCase):
    def test_production_reference_and_determinism(self) -> None:
        for case in (STRESS[1],STRESS[7],STRESS[10],STRESS[11],STRESS[13],EXTRA[1]):
            with self.subTest(case=case.name):
                _,floor=case.build()
                a=furnish_assigned_room(floor,1,case.demand,case.seed)
                original,cat=acquire(floor,1,case.demand,case.seed)
                self.assertEqual(a,original)
                first,work=reflow(original,cat,observe=True)
                second,record=furnish(floor,1,case.demand,case.seed,"E")
                self.assertEqual(first,second)
                self.assertEqual(inventory(a),inventory(first))
                self.assertEqual(first.stop_reason,a.stop_reason)
                self.assertLessEqual(work.checks,18)
                self.assertEqual(work.builds,0)
                self.assertEqual(work.hits,len(work.visited)-int(work.veto["removal disconnects"]))
                self.assertEqual(record["prior"],a)
                audit(FurnishedFloor(floor,{1:first}))
                self.assertEqual(furnish(floor,1,case.demand,case.seed,"D")[0],
                                 generate(floor,1,case.demand,case.seed,"D")[0])

    def test_large_contact_and_competing_assemblies(self) -> None:
        for case in (STRESS[18],EXTRA[0]):
            _,floor=case.build()
            original=fixture(case,floor)
            assert original
            result,record=furnish(floor,1,case.demand,case.seed,"E",original)
            self.assertEqual(evaluate(floor,original)["touch"],1)
            self.assertEqual(evaluate(floor,result)["touch"],0)
            self.assertEqual(inventory(original),inventory(result))
            self.assertGreater(record["work"]["accepted"],0)
            before=assess_activities(floor,1,original.placements)
            after=assess_activities(floor,1,result.placements)
            self.assertTrue(all(a<=b for a,b in zip(before.capacities,after.capacities)))
            audit(FurnishedFloor(floor,{1:result}))

    def test_rigid_transpose(self) -> None:
        case=EXTRA[0]
        _,floor=case.build()
        original=fixture(case,floor)
        assert original
        group=group_items(original.placements,original.assemblies)[0]
        pose=Pose(2,6)
        c=Candidate((6,6),pose,pose.footprint((6,6)),(6,8),0.)
        self.assertEqual(moved_seats(group,c),((8,7),(8,10)))

    def test_desirable_contacts_do_not_trigger_reflow(self) -> None:
        case=STRESS[18]
        _,floor=case.build()
        items:list[Placement]=[]
        for kind,size,point,pose in (
                (Kind.BOOKCASE,(1,2),(5,3),Pose(2,1,"north")),
                (Kind.BOOKCASE,(1,2),(7,3),Pose(2,1,"north")),
                (Kind.BED,(2,3),(12,3),BedPose(2,3,"north")),
                (Kind.BEDSIDE_STAND,(1,1),(11,3),Pose())):
            site=RoomAccess(floor,floor.analysis.rooms[1],items).inspect(kind,point,pose)
            assert isinstance(site,Site)
            items.append(Placement(SizedOffering(len(items)+1,kind,size),site))
        original=FurnishedRoom(1,case.demand,case.seed,tuple(items),(),"fixture")
        self.assertEqual(bedside(original.placements),{(3,4)})
        result,stats=reflow(original,RoomCatalogue(floor,floor.analysis.rooms[1]))
        self.assertIs(result,original)
        self.assertFalse(stats.flags)
        self.assertEqual(stats.builds,0)
        audit(FurnishedFloor(floor,{1:result}))

    def test_empty_pass_through(self) -> None:
        _,floor=STRESS[0].build()
        original,cat=acquire(floor,1,(0.,)*8,17)
        result,stats=reflow(original,cat)
        self.assertIs(result,original)
        self.assertFalse(stats.flags)
        self.assertEqual(stats.assessments,0)

    def test_archive_and_stale_exclusions(self) -> None:
        case=STRESS[13]
        _,floor=case.build()
        original,cat=acquire(floor,1,case.demand,case.seed)
        expected,_=reflow(original,cat)
        for partition in cat.partitions.values():
            partition.available=0
        actual,_=reflow(original,cat)
        self.assertEqual(expected,actual)
        self.assertEqual(actual,unpack_room(probe(case,"E",1)["room"]))

    def test_crowding_correction(self) -> None:
        row=probe(STRESS[19],"A",1)
        m=row["metrics"]
        self.assertGreater(m["remote"],.3*m["area"])
        self.assertGreater(m["excess"],.3)
        self.assertEqual(m["crowded_open"],1)

    def test_gallery(self) -> None:
        scene=stress(1,[probe(STRESS[1],mode,1) for mode in MODES])
        with software_video():
            renderer=Compositor()
            try:
                card,ref=render(renderer,scene,Random(13),"S")
            finally:
                renderer.art.release_textures()
        self.assertEqual(set(card),{"id","views","w","h","protected"})
        self.assertEqual(len(card["views"]),3)
        self.assertEqual(sorted(ref["order"]),list(MODES))
        self.assertIn("i<3;i++",template())
        self.assertIn("^[1-3]$",template())
