"""Production graph planning, independent room streams and historical fixtures."""
from hashlib import sha256
import json
from math import fsum, isclose
from unittest import TestCase

import numpy as np

from floor_analysis import analyze_floor
from furnishing import (AllocationDraw, RoomGraph, allocate_activities, analyze_exposure, furnish_floor,
                        prepare_floor, room_seed, Kind, RectSite)
from furnishing.geometry import size_of, occupied_tiles
from furnishing.planning import ACTIVITY_PREFERENCES, DENSITY
from furnishing.circulation import endpoints, ordinary_network
from generation_seeds import GenerationSeeds, Stream, GENERATOR_REVISION
from maze.create import tower, TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE
from tower_lab_model import ObservedDecision, Settings, prepare_geometry, run_generation
from furnishing.floor import physical_placement
from furnishing import furnish_assigned_room


class ExposureTests(TestCase):
    def test_diamond_splits_tied_paths(self) -> None:
        graph=RoomGraph({1:20,2:20,3:20,4:20},{1:(2,3),2:(1,4),3:(1,4),4:(2,3)},1,4)
        a=analyze_exposure(graph)
        np.testing.assert_array_equal(a.journey,[1,.5,.5,1])
        np.testing.assert_array_equal(a.background,[1/12]*4)
        np.testing.assert_array_equal(a.exposure,(a.background+a.journey)/2)

    def test_chain_and_single_room(self) -> None:
        a=analyze_exposure(RoomGraph({1:10,2:15,3:20},{1:(2,),2:(1,3),3:(2,)},1,3))
        np.testing.assert_array_equal(a.background,[0,1/3,0])
        np.testing.assert_array_equal(a.journey,[1,1,1])
        b=analyze_exposure(RoomGraph({8:1},{8:()},8,8))
        np.testing.assert_array_equal(b.exposure,[.5])
        with self.assertRaises(ValueError):
            analyze_exposure(RoomGraph({1:1,2:1},{1:(),2:()},1,2))

    def test_adjacency_demand_and_independent_streams(self) -> None:
        graph=RoomGraph({1:20,2:40,3:60},{1:(2,),2:(1,3),3:(2,)},1,3)
        exposure=analyze_exposure(graph); draws: list[AllocationDraw]=[]
        seeds=GenerationSeeds(42)
        actual=allocate_activities(exposure,seeds,4,observer=draws.append)
        self.assertEqual(actual,allocate_activities(exposure,GenerationSeeds(42,99),4))
        self.assertNotEqual(actual,allocate_activities(exposure,seeds,5))
        for i,(ratio,_) in enumerate(ACTIVITY_PREFERENCES.values()):
            self.assertTrue(isclose(fsum(v[i] for v in actual.values()),120*DENSITY*ratio,rel_tol=1e-12))
        # This fixed nontrivial fixture checks the sequential destinations and
        # the original concentration-order aggregation, including no self bonus.
        self.assertEqual(len(draws),len({d.index for d in draws}))
        self.assertEqual([(d.index,d.room) for d in draws],
                         [(27,3),(11,3),(26,1),(0,2),(22,2),(21,3),(5,2),(23,3),
                          (2,2),(10,1),(20,2),(25,1),(12,3),(8,3),(16,3),(3,2),
                          (17,3),(1,3),(18,3),(24,1),(4,2),(9,3),(15,3),(19,2),
                          (6,2),(7,1),(13,2),(14,3)])
        self.assertEqual(room_seed(seeds,4,2),room_seed(GenerationSeeds(42,99),4,2))
        self.assertNotEqual(room_seed(seeds,4,2),room_seed(seeds,4,3))
        self.assertEqual(GENERATOR_REVISION,1)



class ProductionFloorTests(TestCase):
    def test_connected_floor_and_order_independence(self) -> None:
        seeds=GenerationSeeds(42)
        analysis=prepare_geometry(Settings(seed=42,floor=8)).floor
        floor=furnish_floor(analysis,seeds,8,allocation_seed=20261220)
        reversed_floor=furnish_floor(analysis,seeds,8,allocation_seed=20261220,room_order=list(reversed(sorted(floor.rooms))))
        self.assertEqual(floor,reversed_floor)
        self.assertEqual([(a.kind.value,a.members) for a in floor.rooms[6].assemblies],
                         [("dining set",(2,3,4)),("writing station",(6,7))])
        rows=[]
        for rid,room in floor.rooms.items():
            physical=[]
            for item in room.placements:
                site=item.site; pose=site.pose if isinstance(site,RectSite) else None
                physical.append([item.offering.id,item.offering.kind.value,size_of(item.offering),site.position,site.working_face,
                                 [pose.width,pose.height,pose.back] if pose else None])
                if isinstance(site,RectSite):self.assertFalse(site.available)
            local = analysis.analysis.rooms[rid]
            occupied = {p for item in room.placements for p in occupied_tiles(item.site)}
            clear = local.tiles - occupied
            self.assertEqual(ordinary_network(endpoints(analysis, local), clear).reached, clear)
            rows.append([rid,room.intended,room.seed,physical,floor.assess_room(rid).capacities,room.stop_reason])
        # Experiment-four inputs regenerated with fully connected bare floor.
        self.assertEqual(sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest(),
                         'ee47f3b178d9c67f91aff81af2c2dfe21d15d7ec9cbb94a6d038363a00e62f92')

    def test_ground_and_summit(self) -> None:
        seeds=GenerationSeeds(6)
        base=tower(TOWER_SHAPE,TOWER_STORIES,TOWER_BOX_SIZE,seeds.rng(Stream.GEOMETRY))
        ground=prepare_floor(analyze_floor(base.levels[0],exterior_door=base.exterior_door))
        self.assertIn(ground.analysis.arrival,ground.approaches)
        self.assertNotIn(base.exterior_door,ground.walkable)
        summit=prepare_floor(analyze_floor(base.levels[-1]))
        self.assertIsNone(summit.analysis.destination)
        self.assertEqual(summit.landings,{summit.analysis.arrival})
        self.assertIn(summit.lane[-1],summit.analysis.rooms[summit.analysis.destination_room].tiles)
        furnished=furnish_floor(summit,seeds,10)
        for rid,local in furnished.rooms.items():
            room=summit.analysis.rooms[rid]; occupied={p for item in local.placements for p in occupied_tiles(item.site)}
            self.assertTrue(ordinary_network(endpoints(summit,room),room.tiles-occupied).connected)
        zero={rid:(0.,0.,0.,0.,0.,0.,0.,0.) for rid in summit.analysis.rooms}
        empty=furnish_floor(summit,seeds,10,assignments=zero)
        self.assertFalse(empty.placements)
        self.assertTrue(all(not any(empty.assess_room(r).capacities) for r in empty.rooms))

    def test_planned_tower_lab_settings(self) -> None:
        geometry=prepare_geometry(Settings(seed=42,floor=8,room_id=5,planned=True))
        seeds=GenerationSeeds(42)
        self.assertEqual(geometry.settings.activities,allocate_activities(geometry.floor.analysis,seeds,8)[5])
        self.assertEqual(geometry.settings.inventory_seed,room_seed(seeds,8,5))
        actual = furnish_assigned_room(geometry.floor,5,allocate_activities(geometry.floor.analysis,seeds,8)[5],
                                       room_seed(seeds,8,5))
        frames: list[ObservedDecision] = []
        observed = run_generation(Settings(seed=42,floor=8,room_id=5,planned=True),lambda _:None,frames.append)
        assert observed is not None
        self.assertEqual(tuple(map(physical_placement,observed.placements)),actual.placements)
