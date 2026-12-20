"""Graph lottery and physical graphical representation regression tests."""
from pathlib import Path
import unittest
import math
import re
from xml.etree import ElementTree as ET
from collections import defaultdict

import numpy as np
from numpy.random import default_rng

from activity_lab.allocation import select
from activity_lab.experiment4 import ROOT, Case4, plan, read_record
from activity_lab.experiment3 import graph_input
from activity_lab.experiment import architecture, canonical
from activity_lab.planning3 import RoomGraph, analyze, Concentration, Method3, allocate, PREFERENCES, RELATIONSHIPS
from activity_lab.planning4 import distance_kernel, sequential
from activity_lab.graphics4 import drawing_pose, furniture, map_svg, reference_items, reference_svg
from furnishing import Kind, Placement, RectSite, Pose, SizedOffering, Site, occupied_tiles
from furnishing.geometry import poses_for, sizes_for


class PlannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.graph=analyze(RoomGraph({1:10,2:20,3:30},{1:(2,),2:(1,3),3:(2,)},1,3))

    def test_decay_includes_self(self) -> None:
        kernel=distance_kernel(self.graph)
        np.testing.assert_allclose(kernel[0],[1,math.exp(-.5),math.exp(-1)],rtol=1e-15)
        np.testing.assert_array_equal(np.diag(kernel),np.ones(3))

    def test_same_room_and_absent_related(self) -> None:
        totals={'cooking':1.,'eating':1.,'unknown':.1};units=(Concentration('cooking',1.,0.),Concentration('eating',1.,.2),Concentration('unknown',.1,.5))
        r=sequential(self.graph,totals,units,default_rng(3),distance_kernel(self.graph))
        self.assertTrue(all(b==0 for b in r.bonuses[r.order.index(2)]))
        self.assertTrue(any(max(b)>0 for b in r.bonuses))
        empty=sequential(self.graph,{'eating':1.},(Concentration('eating',1.,.5),),default_rng(1),distance_kernel(self.graph))
        self.assertEqual(empty.bonuses,((0.,0.,0.),))

    def test_h2_reference_and_h3_direct_calculation(self) -> None:
        totals={'cooking':3.,'eating':2.,'storage':1.,'bathing':.5}
        units=tuple(Concentration(a,t/2,q) for a,t in totals.items() for q in (.23,.72))
        h2=sequential(self.graph,totals,units,default_rng(45),self.graph.adjacency)
        old=allocate(self.graph,totals,units,Method3.H2,default_rng(45),default_rng(3))
        self.assertEqual(h2.matrix,old.matrix);self.assertEqual(h2.assignments,old.assignments)
        h3=sequential(self.graph,totals,units,default_rng(45),distance_kernel(self.graph))
        self.assertEqual(h2.order,h3.order)
        # Straightforward scalar reference independent of matrix multiplication.
        loads: dict[int,dict[str,float]]={r:defaultdict(float) for r in self.graph.rooms};typical=sum(u.amount for u in units)/3
        expected={}
        for step,i in enumerate(h3.order):
            unit=units[i];related=[b if a==unit.activity else a for a,b in RELATIONSHIPS if unit.activity in (a,b)]
            bonuses=[2*n/(typical+n) for n in [sum(math.exp(-float(self.graph.distances[r,s])/2)*sum(loads[s+1][a] for a in related) for s in range(3)) for r in range(3)]]
            np.testing.assert_allclose(bonuses,h3.bonuses[step],rtol=1e-14,atol=1e-14)
            weights=[float(area)*math.exp(4*PREFERENCES[unit.activity]*float(exp))*math.exp(bonus) for area,exp,bonus in zip(self.graph.areas,self.graph.exposure,bonuses)]
            room=select(weights,unit.quantile)+1;expected[i]=room;loads[room][unit.activity]+=unit.amount
        self.assertEqual(h3.assignments,tuple(expected[i] for i in range(len(units))))
        for name,amount in totals.items():self.assertAlmostEqual(sum(r[name] for r in h3.matrix.values()),amount,places=12)
        self.assertEqual(h3.matrix,sequential(self.graph,totals,units,default_rng(45),distance_kernel(self.graph)).matrix)

    def test_historical_controls(self) -> None:
        g=graph_input(architecture(42,8).floor.analysis);a=analyze(g);kernel=distance_kernel(a)
        historical=read_record(Path('experiments/activity-3/reveal/primary.json.gz'))['cases']
        for method in ('H','H2','J'):
            c=Case4(42,8,method,20261220);result,evidence,_,_=plan(g,a,kernel,c)
            expected=historical[c.key];self.assertEqual(canonical(evidence),expected['plan'])
            for rid,row in result.matrix.items():self.assertEqual(list(row.values()),expected['rooms'][str(rid)]['intended'])


class GraphicsTests(unittest.TestCase):
    def test_catalogue_footprints_and_orientation(self) -> None:
        ns={'s':'http://www.w3.org/2000/svg'}
        for kind in Kind:
            self.assertTrue(reference_items(kind))
            for size in sizes_for(kind):
                offer=SizedOffering(0,kind,size)
                for pose in poses_for(offer):
                    item=Placement(offer,RectSite(1,(0,0),(0,0),pose));d=drawing_pose(item)
                    self.assertEqual((d.height,d.width) if d.rotation%180 else (d.width,d.height),(pose.width,pose.height))
                    self.assertEqual(len(occupied_tiles(item.site)),pose.width*pose.height)
                    if pose.back:self.assertEqual(d.rotation,{'north':0,'east':90,'south':180,'west':270}[pose.back])
                    root=ET.fromstring(reference_svg(item));g=root.find('s:g',ns);self.assertIsNotNone(g)
                    assert g is not None
                    self.assertEqual(g.attrib['data-kind'],kind.value)
                    self.assertEqual(g.attrib['data-width'],str(pose.width));self.assertEqual(g.attrib['data-height'],str(pose.height))
                    self.assertEqual(g.attrib['transform'],'translate(1 1)')
                    for element in root.iter():
                        for k,v in element.attrib.items():
                            self.assertNotIn('nan',v.lower());self.assertNotIn('inf',v.lower())
                            if k in ('width','height','rx','r'):self.assertGreaterEqual(float(v),0)
        for kind in (Kind.CUPBOARD,Kind.DESK,Kind.RANGE,Kind.ARMCHAIR,Kind.WASHSTAND,Kind.BEDSIDE_STAND):
            for face,rotation in (((0,1),0),((-1,0),90),((0,-1),180),((1,0),270)):
                self.assertEqual(drawing_pose(Placement(SizedOffering(0,kind),Site(1,(0,0),face))).rotation,rotation)
        self.assertEqual(drawing_pose(Placement(SizedOffering(0,Kind.CHAIR),Site(1,(0,0),(0,0)))).rotation,0)

    def test_all_floor_graphics_and_blind_mappings(self) -> None:
        from activity_lab.presentation4 import mapping_for,blind
        from activity_lab.presentation2 import geometry_cache2,geometry_for,placements
        p=read_record(ROOT/'reveal/primary.json.gz')['cases'];r=read_record(ROOT/'reveal/replication.json.gz')['cases'];records={**p,**r};geoms=geometry_cache2(records)
        for key,record in records.items():
            items=placements(record);svg=map_svg(geometry_for(record,geoms),items)
            self.assertEqual(svg.count('class="furniture"'),len(items));ET.fromstring(svg)
            self.assertEqual(sum(len(occupied_tiles(x.site)) for x in items),sum(room['occupied'] for room in record['rooms'].values()))
        mapping=read_record(ROOT/'reveal/mapping.json');self.assertEqual(mapping,mapping_for(p));identities: set[str]=set()
        for name,file,room,optional,total in (('rooms','blind-rooms.html',True,False,32),('floors','blind-floors.html',False,False,16),('optional','blind-extended.html',False,True,16)):
            entries=mapping[name];self.assertEqual(len(entries),total);html=(ROOT/file).read_text();self.assertEqual(html,blind(p,entries,room,optional))
            # The full self-contained bytes reproduce; inspect all markup except embedded image bytes.
            clean=re.sub(r'data:image/png;base64,[^\"]+','',html)
            for x in entries:
                self.assertNotIn(x['id'],identities);identities.add(x['id']);self.assertIn(x['id'],clean);self.assertNotIn(x['case'],clean)
            for forbidden in ('allocation_seed','room_seed','application/json','betweenness','mapping.json','reveal/index.html','H3','20261220','20261221'):
                self.assertNotIn(forbidden,clean)
        reveal=(ROOT/'reveal/index.html').read_text()
        self.assertTrue(all(identity in reveal for identity in identities))
        self.assertTrue(all(key in reveal for key in records))

if __name__=='__main__':unittest.main()
