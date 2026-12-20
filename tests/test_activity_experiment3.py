"""Graph-only planning, matched reference and blind separation regression checks."""
from dataclasses import replace
from pathlib import Path
import unittest

import numpy as np
from numpy.random import default_rng

from activity_lab.allocation import Condition, Parameters, allocate as old_allocate
from activity_lab.experiment2 import read_record
from activity_lab.planning3 import RoomGraph, GraphAnalysis, Method3, Settings, analyze, allocate, concentrations
from activity_lab.experiment3 import Case3, graph_input, plan_case
from activity_lab.experiment import architecture, canonical


class GraphTests(unittest.TestCase):
    def graph(self, edges: tuple[tuple[int,int],...], n: int, arrival: int, stair: int) -> RoomGraph:
        return RoomGraph({i:10 for i in range(n)}, {i:tuple(sorted({v if u==i else u for u,v in edges if i in (u,v)})) for i in range(n)},arrival,stair)

    def test_chain_and_landing(self) -> None:
        a = analyze(self.graph(((0,1),(1,2),(2,3)),4,0,2))
        np.testing.assert_array_equal(a.stair_probability,[1,1,1,0])
        self.assertEqual(a.exposure[3],0)
        self.assertGreater(a.exposure[0],a.exposure[3])
        self.assertGreater(a.betweenness[1],a.betweenness[0])
        self.assertAlmostEqual(a.transit[0,3,1],1)
        self.assertEqual(a.transit[0,3,0],0)

    def test_symmetric_alternatives(self) -> None:
        g = self.graph(((0,1),(0,2),(1,3),(2,3)),4,0,3)
        a = analyze(g)
        np.testing.assert_array_equal(a.stair_probability,[1,.5,.5,1])
        self.assertAlmostEqual(a.exposure[1],a.exposure[2])
        self.assertAlmostEqual(a.transit[1,2,0],.5)
        self.assertAlmostEqual(a.transit[1,2,3],.5)
        other = analyze(g)
        np.testing.assert_array_equal(a.transit,other.transit)
        np.testing.assert_array_equal(a.exposure,other.exposure)

    def test_branching_and_high_degree(self) -> None:
        a = analyze(self.graph(((0,1),(1,2),(1,3),(1,4)),5,0,2))
        self.assertGreater(a.exposure[1],a.exposure[0])
        self.assertEqual(a.exposure[3],0)
        self.assertEqual(a.exposure[4],0)
        self.assertAlmostEqual(a.betweenness[1],12/20)

    def test_degenerate_and_highly_connected(self) -> None:
        a = analyze(self.graph((),1,0,0))
        self.assertEqual(a.exposure.tolist(),[.5])
        complete = analyze(self.graph(tuple((i,j) for i in range(4) for j in range(i+1,4)),4,0,1))
        np.testing.assert_array_equal(complete.betweenness,[0,0,0,0])
        np.testing.assert_array_equal(complete.exposure,[.5,.5,0,0])
        with self.assertRaises(ValueError):
            analyze(self.graph((),2,0,1))


class AllocationTests(unittest.TestCase):
    def fixture(self) -> GraphAnalysis:
        return analyze(RoomGraph({10:5,20:15,30:12},{10:(20,),20:(10,30),30:(20,)},10,20))

    def test_capture_exact_reference_and_zero_preferences(self) -> None:
        g = self.fixture()
        totals = {'q':2.51,'z':.11,'w':0.}
        units = concentrations(totals,default_rng(31))
        original = old_allocate(dict(zip(g.rooms,map(int,g.areas))),totals,Condition.F,Parameters(),default_rng(31))
        for method in (Method3.F,Method3.H,Method3.H2):
            plan = allocate(g,totals,units,method,default_rng(12),default_rng(96),Settings(beta=0,adjacency=0))
            self.assertEqual(plan.matrix,original.matrix)
        self.assertEqual({a:tuple(u.amount for u in units if u.activity==a) for a in totals},original.quantities)

    def test_methods_deterministic_and_conserve(self) -> None:
        g = self.fixture()
        totals = {'cooking':3.5,'eating':2.2,'sleeping':3.2,'bathing':.4,'other':0.}
        units = concentrations(totals,default_rng(2))
        for method in Method3:
            def run() -> tuple[dict[int,dict[str,float]],tuple[int,...],int,tuple[float,...]]:
                result = allocate(g,totals,units,method,default_rng(3),default_rng(4),Settings(sweeps=3))
                self.assertEqual(len(result.assignments),len(units))
                self.assertTrue(all(r in g.rooms for r in result.assignments))
                for name,total in totals.items():
                    self.assertAlmostEqual(sum(row[name] for row in result.matrix.values()),total,places=12)
                self.assertTrue(all(v>=0 for row in result.matrix.values() for v in row.values()))
                return result.matrix,result.assignments,result.accepted,result.traffic
            self.assertEqual(run(),run())

    def test_empty_demand_single_room(self) -> None:
        g = analyze(RoomGraph({1:1},{1:()},1,1))
        for method in Method3:
            self.assertEqual(allocate(g,{'unused':0.},(),method,default_rng(0),default_rng(1)).matrix,{1:{'unused':0.}})
            total = {'unknown':1.3}
            units = concentrations(total,default_rng(2))
            result = allocate(g,total,units,method,default_rng(3),default_rng(4),Settings(sweeps=1))
            self.assertAlmostEqual(result.matrix[1]['unknown'],1.3)

    def test_graph_only_interface_and_historical_f(self) -> None:
        graph = graph_input(architecture(42,8).floor.analysis)
        self.assertEqual(set(vars(graph)),{'areas','neighbors','arrival','stair'})
        a = analyze(graph)
        old = read_record(Path('experiments/activity-2/reveal/primary.json.gz'))['cases']
        case = Case3(42,8,Method3.F,20261220)
        result,evidence,_ = plan_case(graph,a,case)
        historic = old[case.key]
        self.assertEqual(canonical(result.quantities),historic['quantities'])
        self.assertEqual([list(v.values()) for _,v in sorted(result.matrix.items())],
                         [historic['rooms'][str(r)]['intended'] for r in a.rooms])
        self.assertEqual(len(evidence['assignments']),sum(result.draws.values()))

    def test_h2_no_adjacency_equivalent_to_h(self) -> None:
        g = self.fixture()
        totals = {'cooking':2.5,'eating':2.5,'sleeping':3.1}
        units = concentrations(totals,default_rng(5))
        settings = replace(Settings(),adjacency=0.)
        a = allocate(g,totals,units,Method3.H,default_rng(6),default_rng(7),settings)
        b = allocate(g,totals,units,Method3.H2,default_rng(8),default_rng(7),settings)
        self.assertEqual(a.assignments,b.assignments)
        self.assertEqual(a.matrix,b.matrix)


class GalleryTests(unittest.TestCase):
    def test_blind_mapping_and_exact_images(self) -> None:
        from activity_lab.presentation3 import blind, mapping_for
        from PIL import Image
        from io import BytesIO
        import re
        import base64
        root = Path('experiments/activity-3')
        data = read_record(root/'reveal/primary.json.gz')['cases']
        mapping = read_record(root/'reveal/mapping.json')
        self.assertEqual(mapping,mapping_for(data))
        all_ids: set[str] = set()
        for kind,name,room,optional,count in (('rooms','blind-rooms.html',True,False,42),
                ('floors','blind-floors.html',False,False,21),('optional','blind-replication.html',False,True,28)):
            entries = mapping[kind]
            self.assertEqual(len(entries),count)
            html = (root/name).read_text()
            self.assertEqual(html,blind(data,entries,room,optional))
            # Strip image bytes to inspect all actual markup, then inspect PNG metadata.
            images = re.findall(r'data:image/png;base64,([^\"]+)',html)
            self.assertEqual(len(images),count)
            markup = re.sub(r'data:image/png;base64,[^\"]+','',html)
            for item in entries:
                self.assertNotIn(item['id'],all_ids)
                all_ids.add(item['id'])
                self.assertIn(item['id'],markup)
                self.assertNotIn(item['case'],markup)
            for forbidden in ('allocation_seed','room_seed','application/json','intended','betweenness','mapping.json','reveal/index.html'):
                self.assertNotIn(forbidden,markup)
            for blob in images:
                with Image.open(BytesIO(base64.b64decode(blob))) as im:
                    self.assertEqual(im.info,{})
                    self.assertEqual(im.width%28,0)
                    self.assertEqual(im.height%28,0)


if __name__=='__main__':
    unittest.main()
