"""Focused regression checks for general reflow, its safeguard and the viewer."""
from __future__ import annotations

from unittest import TestCase

from cases import STRESS, architecture, plan
from furnishing import FurnishedFloor, Kind, Pose, furnish_assigned_room, room_seed
from furnishing_checks import audit
from generation_seeds import GenerationSeeds
from general import Field, POLICY, SAFEGUARD, distances, reflow
from layout import Pressure, edge_masks, generate
from metrics import inventory, evaluate
from selective import acquire, bedside, supported, unrelated, reflow as selective
from experiment import CHALLENGES, furnish, study
from galleries import template
from validate import paths


class GeneralTests(TestCase):
    def test_controls_and_determinism(self) -> None:
        for case in (STRESS[1],STRESS[7],STRESS[9],STRESS[10],STRESS[13],CHALLENGES[21]):
            _,floor=case.build()
            a=furnish_assigned_room(floor,1,case.demand,case.seed)
            original,cat=acquire(floor,1,case.demand,case.seed)
            self.assertEqual(a,original)
            self.assertEqual(furnish(floor,1,case.demand,case.seed,"D")[0],
                             generate(floor,1,case.demand,case.seed,"D")[0])
            self.assertEqual(furnish(floor,1,case.demand,case.seed,"E")[0],selective(a,cat)[0])
            for mode in ("F","F+"):
                with self.subTest(case=case.name,mode=mode):
                    result,row=furnish(floor,1,case.demand,case.seed,mode)
                    self.assertEqual(row["prior"],a)
                    self.assertEqual(inventory(result),inventory(a))
                    self.assertEqual(row["work"]["builds"],0)
                    self.assertLessEqual(row["work"]["checks"],POLICY.visits*POLICY.shortlist)
                    audit(FurnishedFloor(floor,{1:result}))
                    result2,_=reflow(a,cat,safeguard=SAFEGUARD if mode=="F+" else None,observe=True)
                    self.assertEqual(result,result2)

    def test_pressure_equivalence(self) -> None:
        case=STRESS[17]
        _,floor=case.build()
        a,cat=acquire(floor,1,case.demand,case.seed)
        old,new=Pressure(cat,a.placements),Field(cat,a.placements)
        for (kind,size),part in cat.partitions.items():
            for c in part.candidates:
                edges=edge_masks(cat,c.anchor,c.pose)
                self.assertEqual(old.value(kind,c.pose,edges),new.value(kind,c.pose,edges))
        for kind in Kind:
            for p in sorted(cat.room.tiles):
                edges=edge_masks(cat,p,Pose())
                self.assertEqual(old.value(kind,Pose(),edges),new.value(kind,Pose(),edges))

    def test_discard_acquisition_exclusions(self) -> None:
        case=STRESS[13]
        _,floor=case.build()
        a,cat=acquire(floor,1,case.demand,case.seed)
        result,stats=reflow(a,cat)
        self.assertGreater(stats.hits,0)
        for part in cat.partitions.values():
            part.available=0
        self.assertEqual(reflow(a,cat)[0],result)

    def test_rigid_assemblies_and_large_contacts(self) -> None:
        for case in (STRESS[18],CHALLENGES[20]):
            _,floor=case.build()
            original=study.fixture(case,floor)
            assert original
            for mode in ("F","F+"):
                result,row=furnish(floor,1,case.demand,case.seed,mode,original)
                self.assertEqual(inventory(original),inventory(result))
                self.assertEqual(evaluate(floor,original)["touch"],1)
                self.assertEqual(evaluate(floor,result)["touch"],0)
                audit(FurnishedFloor(floor,{1:result}))

    def test_desirable_contacts(self) -> None:
        self.assertFalse(unrelated(Kind.BOOKCASE,Kind.BOOKCASE))
        self.assertFalse(unrelated(Kind.WORKTABLE,Kind.CHAIR))
        self.assertTrue(unrelated(Kind.WORKTABLE,Kind.WORKTABLE))
        floor,intent=plan(architecture(6),6,10)
        original,cat=acquire(floor,1,intent[1],room_seed(GenerationSeeds(6),10,1))
        self.assertEqual(bedside(original.placements),{(1,3)})
        self.assertTrue(supported(cat,original.placements[0]))
        for guard in (None,SAFEGUARD):
            result,_=reflow(original,cat,safeguard=guard)
            self.assertTrue(bedside(original.placements)<=bedside(result.placements))
            self.assertEqual(result.placements[0],original.placements[0])
            self.assertEqual(result.placements[2],original.placements[2])

    def test_guard_thresholds(self) -> None:
        self.assertFalse(SAFEGUARD.severe(1,3))
        self.assertFalse(SAFEGUARD.severe(10,14))
        self.assertTrue(SAFEGUARD.severe(8,12))
        self.assertTrue(SAFEGUARD.severe(22,30))
        self.assertFalse(SAFEGUARD.severe(8,10))
        self.assertFalse(SAFEGUARD.severe(10,12))
        self.assertTrue(SAFEGUARD.severe(8,12))

    def test_shortest_paths_against_coordinate_flood(self) -> None:
        for case in (STRESS[0],STRESS[7],STRESS[9],STRESS[10],STRESS[11],STRESS[12]):
            _,floor=case.build()
            room,cat=acquire(floor,1,case.demand,case.seed)
            result,stats=reflow(room,cat,safeguard=SAFEGUARD)
            clear=cat.bits.all_mask&~cat.bits.encode(p for item in result.placements for p in item.site.occupied)
            old=paths(floor,room)
            actual=distances(cat.bits,clear,cat.protected)
            self.assertEqual(paths(floor,result),actual)
            self.assertFalse(any(SAFEGUARD.severe(old[p],n) for p,n in actual.items()))
            if len(cat.protected)<2:
                self.assertEqual(stats.guard_checks,0)

    def test_room_without_demand(self) -> None:
        _,floor=STRESS[0].build()
        original,cat=acquire(floor,1,(0.,)*8,17)
        result,stats=reflow(original,cat,safeguard=SAFEGUARD)
        self.assertIs(result,original)
        self.assertEqual(stats.considered,0)
        self.assertEqual(stats.guard_checks,0)

    def test_viewer_counts(self) -> None:
        self.assertIn("i<2;i++",template(True))
        self.assertIn("^[1-2]$",template(True))
        self.assertIn("function walkPath",template(True))
        self.assertIn("i<3;i++",template(False))
        self.assertNotIn("function walkPath",template(False))
