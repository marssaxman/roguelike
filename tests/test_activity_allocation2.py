from math import fsum
from unittest import TestCase

from numpy.random import default_rng

from activity_lab.allocation import Condition, Parameters, allocate
from activity_lab.allocation2 import Method, beta_fraction, distribute


class ExperimentTwoAllocatorTests(TestCase):
    def test_original_algorithms_bitwise_replay(self) -> None:
        areas = {1:17, 2:30, 3:56}
        totals = {"one":1.75, "two":.13}
        for method in (Method.A,Method.B,Method.E,Method.F):
            self.assertEqual(distribute(areas,totals,method,Parameters(),default_rng(29)),
                             allocate(areas,totals,Condition(method.value),Parameters(),default_rng(29)))

    def test_beta_transform_coupling_and_conservation(self) -> None:
        for q in (0., .1, .5, .9, .999):
            fraction = beta_fraction(q)
            self.assertAlmostEqual(1-(1-fraction)**2,q)
            self.assertLessEqual(fraction,q)
        areas = {1:9,2:49,3:121}
        totals = {"opaque":3.7,"empty":0.,"remainder":.013}
        p = Parameters()
        run = distribute(areas,totals,Method.G,p,default_rng(22))
        self.assertEqual(run,distribute(areas,totals,Method.G,p,default_rng(22)))
        for a,total in totals.items():
            self.assertAlmostEqual(fsum(row[a] for row in run.matrix.values()),total,delta=1e-12)
            self.assertLessEqual(run.draws[a],128)
        old = distribute(areas,totals,Method.F,p,default_rng(22))
        q = float(default_rng(22).random())
        self.assertEqual(old.quantities["opaque"][0],totals["opaque"]*q)
        self.assertEqual(run.quantities["opaque"][0],totals["opaque"]*beta_fraction(q))

    def test_g_opaque_renaming(self) -> None:
        areas = {1:15,2:30,3:9}
        a = distribute(areas,{1:2.,2:3.},Method.G,Parameters(),default_rng(91))
        b = distribute(areas,{"cooking":2.,"bathing":3.},Method.G,Parameters(),default_rng(91))
        self.assertEqual([tuple(row.values()) for row in a.matrix.values()],[tuple(row.values()) for row in b.matrix.values()])
