"""Activity and prestige planning, independent room streams and Tower Lab integration."""
from dataclasses import replace
from unittest import TestCase

import numpy as np

from floor_analysis import analyze_floor
from furnishing.assessment import assess_room
from furnishing import (ActivityVector, RoomExposure, RoomGraph, allocate_activities, analyze_exposure,
                        furnish_assigned_room, furnish_floor, plan_prestige, prepare_floor, room_seed)
from furnishing.geometry import occupied_tiles
from furnishing.floor import physical_placement
from furnishing.activities import ACTIVITIES
from furnishing.planning import ACTIVITY_PREFERENCES, DENSITY, RELATIONSHIPS, Array, _DemandExchange
from furnishing.circulation import endpoints, ordinary_network
from generation_seeds import GenerationSeeds
from maze.create import TOWER_STORIES
from tower_lab_scenarios import scenario
from tower_lab_model import Geometry, Settings, run_generation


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


class PrestigeTests(TestCase):
    def test_supplied_activity_shares_and_zero_demand(self) -> None:
        analysis = analyze_floor(scenario("cramped"), exterior_door=(1, 0))

        def prestige(intended: ActivityVector) -> float:
            return furnish_floor(analysis, GenerationSeeds(42), 1, assignments={1: intended}).rooms[1].prestige

        neutral = prestige((0.,)*8)
        self.assertEqual(neutral, prestige((0., 0., 0., 0., 1., 0., 0., 0.)))
        mixed = prestige((0., 0., 0., 0., 1., 0., 1., 0.))
        self.assertGreater(mixed, neutral)
        self.assertEqual(mixed, prestige((0., 0., 0., 0., 2., 0., 2., 0.)))

    def test_passages_reduce_the_gap_more_than_doors_in_either_room_order(self) -> None:
        def gap(scenario_name: str) -> float:
            analysis = analyze_floor(scenario(scenario_name))
            exposure = analyze_exposure(RoomGraph.from_floor(analysis))
            assignments = {r: (0.,)*8 for r in analysis.rooms}
            values = plan_prestige(analysis, exposure, assignments, GenerationSeeds(42), 4)
            reverse = replace(analysis, rooms=dict(reversed(analysis.rooms.items())))
            self.assertEqual(values, plan_prestige(reverse, exposure, assignments, GenerationSeeds(42, 3), 4))
            return abs(values[1] - values[2])

        self.assertLess(gap("shelves-passage"), gap("shelves-door"))


class ProductionFloorTests(TestCase):
    def test_connected_floor_and_order_independence(self) -> None:
        seeds=GenerationSeeds(42)
        analysis = prepare_floor(analyze_floor(scenario("shelves-door")))
        floor=furnish_floor(analysis,seeds,8,allocation_seed=1)
        reversed_floor=furnish_floor(analysis,seeds,8,allocation_seed=1,room_order=list(reversed(sorted(floor.rooms))))
        self.assertEqual(floor,reversed_floor)
        assignments = allocate_activities(analysis.analysis, seeds, 8, allocation_seed=1)
        self.assertEqual(floor, furnish_floor(analysis, seeds, 8, assignments=assignments))
        varied = furnish_floor(analysis, seeds, 8, allocation_seed=1, furnishing_variant=1)
        for rid, room in floor.rooms.items():
            self.assertEqual(room.intended, assignments[rid])
            self.assertTrue(0. <= room.prestige <= 1.)
            self.assertEqual(varied.rooms[rid].prestige, room.prestige)
            self.assertEqual(varied.rooms[rid].intended, room.intended)
            self.assertNotEqual(varied.rooms[rid].seed, room.seed)
            local = analysis.analysis.rooms[rid]
            occupied = {p for item in room.placements for p in occupied_tiles(item.site)}
            clear = local.tiles - occupied
            self.assertEqual(ordinary_network(endpoints(analysis, local), clear).reached, clear)

    def test_ground_and_summit(self) -> None:
        seeds=GenerationSeeds(6)
        base = scenario("shelves-door")
        ground = prepare_floor(analyze_floor(base, exterior_door=(1, 0)))
        self.assertIn(ground.analysis.arrival, ground.approaches)
        self.assertNotIn((1, 0), ground.walkable)
        base.exit = None
        summit = prepare_floor(analyze_floor(base))
        self.assertIsNone(summit.analysis.destination)
        self.assertEqual(summit.landings,{summit.analysis.arrival})
        self.assertIn(summit.lane[-1],summit.analysis.rooms[summit.analysis.destination_room].tiles)
        furnished=furnish_floor(summit,seeds,TOWER_STORIES)
        for rid,local in furnished.rooms.items():
            self.assertEqual(local.prestige, 1.)
            room=summit.analysis.rooms[rid]; occupied={p for item in local.placements for p in occupied_tiles(item.site)}
            self.assertTrue(ordinary_network(endpoints(summit,room),room.tiles-occupied).connected)
        zero={rid:(0.,0.,0.,0.,0.,0.,0.,0.) for rid in summit.analysis.rooms}
        empty=furnish_floor(summit,seeds,TOWER_STORIES,assignments=zero)
        self.assertFalse(empty.placements)
        self.assertTrue(all(not any(assess_room(empty, r).capacities) for r in empty.rooms))

    def test_planned_tower_lab_settings(self) -> None:
        settings = Settings(seed=42, floor=8, room_id=1, planned=True)
        geometries: list[Geometry] = []
        observed = run_generation(settings, geometries.append, lambda _: None)
        geometry = geometries[0]
        seeds = GenerationSeeds(42)
        intended = allocate_activities(geometry.floor.analysis, seeds, 8)[1]
        self.assertEqual(geometry.settings.activities, intended)
        self.assertEqual(geometry.settings.inventory_seed, room_seed(seeds, 8, 1))
        actual = furnish_assigned_room(geometry.floor, 1, intended, room_seed(seeds, 8, 1), prestige=.5)
        assert observed is not None
        self.assertEqual(tuple(map(physical_placement,observed.placements)),actual.placements)
