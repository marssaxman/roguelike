"""Production graph planning, independent room streams and production integration."""
from unittest import TestCase

import numpy as np

from floor_analysis import analyze_floor
from furnishing.assessment import assess_room
from furnishing import (RoomExposure, RoomGraph, allocate_activities, analyze_exposure, furnish_floor,
                        prepare_floor, room_seed, FURNISHING_REVISION)
from furnishing.geometry import occupied_tiles
from furnishing.activities import ACTIVITIES
from furnishing.planning import ACTIVITY_PREFERENCES, DENSITY, RELATIONSHIPS, Array, _DemandExchange
from furnishing.circulation import endpoints, ordinary_network
from generation_seeds import GenerationSeeds, Stream, GENERATOR_REVISION
from maze.create import tower, TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE
from tower_lab_model import Settings, prepare_geometry, run_generation
from furnishing.floor import physical_placement
from furnishing import InventoryDecision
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

def objective(graph: RoomExposure, demand: Array) -> float:
    """Evaluate the full objective directly, counting each room edge once."""
    capacity = DENSITY * graph.areas
    proportions = demand / capacity[:, None]
    preferences = np.array([ACTIVITY_PREFERENCES[name][1] for name in ACTIVITIES])
    score = float(np.sum(demand * (proportions + 4 * graph.exposure[:, None] * preferences)))
    degrees = graph.adjacency.sum(axis=1)
    for r, t in zip(*np.nonzero(np.triu(graph.adjacency, k=1))):
        weight = 0.5 * (capacity[r] / degrees[r] + capacity[t] / degrees[t])
        for first, second in RELATIONSHIPS:
            i, j = ACTIVITIES.index(first), ACTIVITIES.index(second)
            score += weight * (proportions[r, i] * proportions[t, j]
                               + proportions[r, j] * proportions[t, i])
    return score


class DemandExchangeTests(TestCase):
    def setUp(self) -> None:
        self.graph = analyze_exposure(RoomGraph(
            {4: 20, 1: 40, 3: 60, 2: 30},
            {1: (2, 3), 2: (1, 3, 4), 3: (1, 2, 4), 4: (2, 3)}, 1, 4))
        self.seeds = GenerationSeeds(42)

    def test_conservation_and_specialization(self) -> None:
        assignments = allocate_activities(self.graph, self.seeds, 4)
        self.assertEqual(tuple(assignments), (1, 2, 3, 4))
        demand = np.array(list(assignments.values()))
        capacity = DENSITY * self.graph.areas
        fractions = np.array([ACTIVITY_PREFERENCES[name][0] for name in ACTIVITIES])
        self.assertTrue(np.all(demand >= 0))
        np.testing.assert_allclose(demand.sum(axis=1), capacity, rtol=1e-12)
        np.testing.assert_allclose(demand.sum(axis=0), capacity.sum() * fractions, rtol=1e-12)
        self.assertGreater(objective(self.graph, demand),
                           objective(self.graph, capacity[:, None] * fractions))

    def test_independent_streams(self) -> None:
        actual = allocate_activities(self.graph, self.seeds, 4)
        self.assertEqual(actual, allocate_activities(self.graph, GenerationSeeds(42), 4))
        self.assertEqual(actual, allocate_activities(self.graph, GenerationSeeds(42, 99), 4))
        self.assertNotEqual(actual, allocate_activities(self.graph, self.seeds, 5))
        self.assertNotEqual(actual, allocate_activities(self.graph, GenerationSeeds(43), 4))
        self.assertNotEqual(actual, allocate_activities(self.graph, self.seeds, 4, allocation_seed=1))
        self.assertEqual(room_seed(self.seeds, 4, 2), room_seed(GenerationSeeds(42, 99), 4, 2))
        self.assertNotEqual(room_seed(self.seeds, 4, 2), room_seed(self.seeds, 4, 3))
        self.assertEqual(GENERATOR_REVISION, 13)
        self.assertEqual(FURNISHING_REVISION, 6)

    def test_single_room_keeps_initial_fractions(self) -> None:
        graph = analyze_exposure(RoomGraph({8: 35}, {8: ()}, 8, 8))
        expected = tuple(35 * DENSITY * ACTIVITY_PREFERENCES[name][0] for name in ACTIVITIES)
        self.assertEqual(allocate_activities(graph, self.seeds, 4), {8: expected})

    def test_incremental_scores_and_gradient_updates(self) -> None:
        chain = analyze_exposure(RoomGraph({1: 20, 2: 40, 3: 60}, {1: (2,), 2: (1, 3), 3: (2,)}, 1, 3))
        for graph in (chain, self.graph):
            plan = _DemandExchange(graph)
            # The first exchange uses a complementary pair on an edge.
            # The second spans nonadjacent rooms with shared neighbors.
            last = len(graph.rooms) - 1
            proposals = [(0, 1, 0, 1), (0, last, 2, 3), (1, 0, 1, 0),
                         (1, last, 4, 5), (0, 1, 7, 0), (1, 2, 6, 4)]
            for r, t, i, j in proposals:
                with self.subTest(rooms=graph.rooms, proposal=(r, t, i, j)):
                    before = np.array(plan.demand)
                    candidate = before.copy()
                    q = 0.04
                    candidate[r, i] -= q
                    candidate[r, j] += q
                    candidate[t, i] += q
                    candidate[t, j] -= q
                    expected = objective(graph, candidate) - objective(graph, before)
                    self.assertAlmostEqual(plan.exchange(r, t, i, j, q), expected, places=12)
                    np.testing.assert_array_equal(plan.demand, candidate if expected > 1e-11 else before)


class ProductionFloorTests(TestCase):
    def test_connected_floor_and_order_independence(self) -> None:
        seeds=GenerationSeeds(42)
        analysis=prepare_geometry(Settings(seed=42,floor=8)).floor
        floor=furnish_floor(analysis,seeds,8,allocation_seed=20261220)
        reversed_floor=furnish_floor(analysis,seeds,8,allocation_seed=20261220,room_order=list(reversed(sorted(floor.rooms))))
        self.assertEqual(floor,reversed_floor)
        assignments = allocate_activities(analysis.analysis, seeds, 8, allocation_seed=20261220)
        self.assertEqual(floor, furnish_floor(analysis, seeds, 8, assignments=assignments))
        varied = furnish_floor(analysis, seeds, 8, allocation_seed=20261220, furnishing_variant=1)
        for rid, room in floor.rooms.items():
            self.assertEqual(room.intended, assignments[rid])
            self.assertEqual(varied.rooms[rid].intended, room.intended)
            self.assertNotEqual(varied.rooms[rid].seed, room.seed)
            local = analysis.analysis.rooms[rid]
            occupied = {p for item in room.placements for p in occupied_tiles(item.site)}
            clear = local.tiles - occupied
            self.assertEqual(ordinary_network(endpoints(analysis, local), clear).reached, clear)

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
        self.assertTrue(all(not any(assess_room(empty, r).capacities) for r in empty.rooms))

    def test_planned_tower_lab_settings(self) -> None:
        geometry=prepare_geometry(Settings(seed=42,floor=8,room_id=5,planned=True))
        seeds=GenerationSeeds(42)
        self.assertEqual(geometry.settings.activities,allocate_activities(geometry.floor.analysis,seeds,8)[5])
        self.assertEqual(geometry.settings.inventory_seed,room_seed(seeds,8,5))
        actual = furnish_assigned_room(geometry.floor,5,allocate_activities(geometry.floor.analysis,seeds,8)[5],
                                       room_seed(seeds,8,5))
        frames: list[InventoryDecision] = []
        observed = run_generation(Settings(seed=42,floor=8,room_id=5,planned=True),lambda _:None,frames.append)
        assert observed is not None
        self.assertEqual(tuple(map(physical_placement,observed.placements)),actual.placements)
