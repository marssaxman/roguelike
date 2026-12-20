"""Deterministic tests for semantic-free allocation."""

from math import fsum, isfinite
from unittest import TestCase

from numpy.random import default_rng

from activity_lab.allocation import Condition, Parameters, allocate, incremental_sequence, select, weight


class AllocationTests(TestCase):
    def test_conservation_nonnegative_and_replay(self) -> None:
        areas = {1:3, 8:17, 12:41, 9:12}
        totals = {"zero":0., "fraction":.13, "many":2.83, "large":15.17}
        for condition in Condition:
            original = allocate(areas,totals,condition,Parameters(),default_rng(92))
            self.assertEqual(original,allocate(areas,totals,condition,Parameters(),default_rng(92)))
            for activity,total in totals.items():
                assigned = [r[activity] for r in original.matrix.values()]
                self.assertTrue(all(isfinite(x) and x>=0 for x in assigned))
                self.assertAlmostEqual(fsum(assigned),total,delta=max(1e-12,total*1e-12))
                self.assertAlmostEqual(fsum(original.quantities[activity]),total,delta=max(1e-12,total*1e-12))
            self.assertEqual(original.draws["zero"],0)
            if condition is not Condition.F:
                self.assertEqual(original.draws["fraction"],1)
                self.assertIn(.13,original.quantities["fraction"])
            else:
                self.assertTrue(all(n<=128 for n in original.draws.values()))

    def test_empty_and_invalid_inputs(self) -> None:
        for condition in Condition:
            self.assertEqual(allocate({1:9},{"a":0.},condition,Parameters(),default_rng(1)).matrix,{1:{"a":0.}})
            self.assertEqual(allocate({},{"a":0.},condition,Parameters(),default_rng(1)).matrix,{})
            self.assertEqual(allocate({1:9},{},condition,Parameters(),default_rng(1)).matrix,{1:{}})
            with self.assertRaises(ValueError):
                allocate({},{"x":1.},condition,Parameters(),default_rng(1))
            with self.assertRaises(ValueError):
                allocate({1:0},{"x":1.},condition,Parameters(),default_rng(1))
            for invalid in (float("nan"),float("inf"),-1.):
                with self.assertRaises(ValueError):
                    allocate({1:9},{"x":invalid},condition,Parameters(),default_rng(1))

    def test_opaque_vocabulary_and_semantic_renaming(self) -> None:
        areas = {"first":11,"second":60,"third":7}
        totals = {i: (i+1)/7 for i in range(13)}
        renamed = {f"opaque-{13-i}":value for i,value in totals.items()}
        for condition in Condition:
            left = allocate(areas,totals,condition,Parameters(),default_rng(12))
            right = allocate(areas,renamed,condition,Parameters(),default_rng(12))
            self.assertEqual(list(left.matrix),list(right.matrix))
            for room in areas:
                self.assertEqual(tuple(left.matrix[room].values()),tuple(right.matrix[room].values()))
            self.assertEqual(tuple(left.draws.values()),tuple(right.draws.values()))

    def test_weight_and_limiting_relationships(self) -> None:
        p = Parameters()
        self.assertEqual(weight(Condition.A,10,1.,2.,p),1.)
        self.assertEqual(weight(Condition.B,10,1.,2.,p),10.)
        self.assertEqual(weight(Condition.C,100,0.,3.,p),50.)
        self.assertLess(weight(Condition.C,100,0.,3.,p),weight(Condition.C,100,0.,0.,p))
        self.assertEqual(weight(Condition.D,100,1.,3.,p),300.)
        self.assertEqual(weight(Condition.E,100,1.,3.,p),150.)
        self.assertEqual(weight(Condition.D,100,0.,3.,p),100.)
        areas, totals = {1:11,2:31,3:71},{"a":3.83,"b":2.05}
        for conditions,params in (((Condition.B,Condition.C,Condition.D,Condition.E),Parameters(alpha=0,crowding=0)),
                                  ((Condition.D,Condition.E),Parameters(crowding=0)),
                                  ((Condition.C,Condition.E),Parameters(alpha=0))):
            runs = [allocate(areas,totals,c,params,default_rng(9)) for c in conditions]
            self.assertTrue(all(run==runs[0] for run in runs))

    def test_shared_quantiles_and_area_selection(self) -> None:
        areas = {1:1,2:3,3:6}
        totals = {"a":2.25,"b":1.13}
        p = Parameters()
        sequence = incremental_sequence(tuple(totals.values()),p.q,default_rng(7))
        self.assertEqual(sequence,incremental_sequence(tuple(totals.values()),p.q,default_rng(7)))
        expected = {rid:{"a":0.,"b":0.} for rid in areas}
        for condition in (Condition.A,Condition.B):
            expected = {rid:{"a":0.,"b":0.} for rid in areas}
            for activity,amount,q in sequence:
                room = ((1 if q<1/3 else 2 if q<2/3 else 3) if condition is Condition.A else
                        (1 if q<.1 else 2 if q<.4 else 3))
                expected[room][tuple(totals)[activity]] += amount
            self.assertEqual(allocate(areas,totals,condition,p,default_rng(7)).matrix,expected)
        quantities = [allocate(areas,totals,c,p,default_rng(7)).quantities for c in (Condition.A,Condition.B,Condition.C,Condition.D,Condition.E)]
        self.assertTrue(all(q==quantities[0] for q in quantities))
        self.assertEqual([select([1.,3.,6.],q) for q in (.0,.099,.1,.399,.4,.999)],[0,0,1,1,2,2])

    def test_stick_breaking_conservation_and_bound(self) -> None:
        result = allocate({1:1,2:99},{"big":1e90,"small":1e-9},Condition.F,Parameters(q=1e-12),default_rng(4))
        for name,total in (("big",1e90),("small",1e-9)):
            self.assertLessEqual(result.draws[name],128)
            self.assertAlmostEqual(fsum(result.quantities[name])/total,1.,delta=1e-12)
            self.assertAlmostEqual(fsum(r[name] for r in result.matrix.values())/total,1.,delta=1e-12)
