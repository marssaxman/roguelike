"""Experiment 4 motives, selective relief, actual journeys and spatial observations."""

from unittest import TestCase

import numpy as np

from household.decision import decide, RULES, experimental_benefits, TRAVEL_COST
from household.discomfort import URGENCY
from household.environment import Activity, Environment, Opportunity, generate_scene
from household.habituation import CONFIGURATIONS, BASELINE
from household.motivation import (VARIANTS, EXERCISE, EXERCISE_RATE, activity_relief,
                                  novelty, room_novelty)
from household.report import report
from household.simulation import Simulation, make_people
from household.spatial import location_grid
from household.trace import Trace
from test_household_lab import floor, resident


class MotivationTests(TestCase):
    def test_absent_and_satisfied_interests(self) -> None:
        points = {(i*4,0) for i in range(6)}
        people = [resident(i,(i*4,0),(200_000,200_000,200_000,200_000)) for i in range(6)]
        sim = Simulation(floor(points), people, BASELINE, URGENCY, variant=VARIANTS["personalities"])
        ada,basil = people[:2]
        ada.levels[4] = 0
        self.assertTrue(ada.present[4])
        self.assertFalse(basil.present[4])
        self.assertEqual(basil.levels[4],0)
        sim.advance_to(100)
        self.assertGreater(ada.levels[4],0)
        self.assertEqual(basil.levels[4],0)
        self.assertEqual(basil.weights[4],0.)
        needs = basil.metrics.report(sim.time,basil.need_names,basil.present)["needs"]
        assert isinstance(needs, dict)
        self.assertNotIn("Reading",needs)

    def test_selective_rest_satisfaction(self) -> None:
        goal = Opportunity(Activity.REST,(0,0))
        env = floor({(0,0)},(goal,))
        results=[]
        for config in (CONFIGURATIONS["strong"],BASELINE):
            actor=resident(0,(0,0),(0,900_000,0,0))
            sim=Simulation(env,[actor],config,URGENCY,variant=VARIANTS["appetites"])
            actor.levels[5]=900_000
            actor.growth=(0,)*7
            sim.advance_to(1800)
            results.append(actor.levels[:])
        self.assertEqual(results[0][1],results[1][1])
        self.assertGreater(results[0][5],results[1][5])
        actor=resident(0,(0,0),(800_000,0,500_000,0))
        Simulation(env,[actor],CONFIGURATIONS["strong"],URGENCY,variant=VARIANTS["selective"])
        food=Opportunity(Activity.EAT,(0,0))
        amounts=activity_relief(actor,food,RULES[Activity.EAT].satisfaction,.25)
        self.assertEqual(amounts[:3],(.8,.04,.01))

    def test_exercise_actual_incidental_and_deliberate_movement(self) -> None:
        env=floor({(0,0),(1,0)})
        for activity in (Activity.EAT,Activity.WALK):
            actor=resident(0,(0,0),(0,0,0,0))
            sim=Simulation(env,[actor],BASELINE,URGENCY,variant=VARIANTS["exercise"])
            actor.levels[EXERCISE]=500_000
            actor.plan=Opportunity(activity,(1,0))
            actor.path=[(1,0)]
            actor.travel_deadline=2000
            sim.advance_to(100)
            self.assertEqual(actor.levels[EXERCISE],500_000-100*EXERCISE_RATE)
            self.assertEqual(actor.spatial.exercise_relief,100*EXERCISE_RATE)
            self.assertEqual(actor.spatial.traffic,{(1,0):1})
            self.assertEqual(actor.spatial.occupancy,{(1,0):100})
        actor=resident(0,(0,0),(0,0,0,0))
        blocker=resident(1,(1,0),(0,0,0,0))
        sim=Simulation(env,[actor,blocker],BASELINE,URGENCY,variant=VARIANTS["exercise"])
        actor.levels[EXERCISE]=500_000
        actor.plan=Opportunity(Activity.WALK,(1,0))
        actor.path=[(1,0)]
        actor.travel_deadline=2000
        sim.advance_to(100)
        self.assertGreater(actor.levels[EXERCISE],500_000)
        self.assertEqual(actor.spatial.exercise_relief,0)
        self.assertFalse(actor.spatial.traffic)

    def test_curiosity_memory_and_combined_score(self) -> None:
        env=Environment(frozenset({(0,0),(1,0),(2,0),(3,0)}),frozenset(),
                        (Opportunity(Activity.EAT,(3,0)),),{(0,0):1,(2,0):2,(3,0):2})
        actor=resident(0,(0,0),(900_000,0,0,0))
        sim=Simulation(env,[actor],BASELINE,URGENCY,variant=VARIANTS["combined"])
        actor.levels[EXERCISE]=800_000
        self.assertEqual(room_novelty(actor,1,100000,env),0.)
        self.assertEqual(room_novelty(actor,2,0,env),1.)
        self.assertGreater(novelty(0,30000),novelty(0,100))
        decision,path=decide(actor,[actor],env,BASELINE,0,sim.scoring)
        chosen=decision.chosen
        self.assertEqual(chosen.opportunity,env.opportunities[0])
        self.assertEqual(path,[(1,0),(2,0),(3,0)])
        self.assertAlmostEqual(chosen.utility,sum(chosen.benefits)+chosen.curiosity+chosen.exercise-chosen.steps*TRAVEL_COST)
        _,exercise,_=experimental_benefits(actor,env.opportunities[0],1000,1.,sim.scoring,env,0)
        self.assertAlmostEqual(exercise,actor.weights[EXERCISE]*.8**2)
        sim.step()
        self.assertNotIn(2,actor.last_visits)
        sim.advance_to(100)
        self.assertEqual(actor.last_visits[2],100)
        self.assertEqual(room_novelty(actor,2,sim.time,env),0.)
        self.assertLess(room_novelty(actor,1,sim.time,env),.01)
        self.assertAlmostEqual(actor.spatial.curiosity_realized,actor.curiosity_strength)

    def test_walk_can_win_without_productive_affordances(self) -> None:
        points = frozenset((x,0) for x in range(15))
        env = Environment(points,frozenset(),(),{p:1 if p[0]<4 else 2 for p in points})
        for variant in ("exercise","curiosity"):
            actor=resident(0,(0,0),(0,0,0,0))
            sim=Simulation(env,[actor],BASELINE,URGENCY,variant=VARIANTS[variant])
            actor.levels[:]=[0]*7
            if variant == "exercise":
                actor.levels[EXERCISE]=1_000_000
            decision,path=decide(actor,[actor],env,BASELINE,0,sim.scoring)
            self.assertIsNotNone(decision.chosen.opportunity)
            assert decision.chosen.opportunity
            self.assertIs(decision.chosen.opportunity.activity,Activity.WALK)
            self.assertGreater(len(path),0)
            if variant == "exercise":
                self.assertGreater(decision.chosen.exercise,0)
            else:
                self.assertGreater(decision.chosen.curiosity,0)

    def test_replay_and_spatial_raster(self) -> None:
        scene=generate_scene(42,8)
        trace=Trace(0)
        a=Simulation(scene.environment,make_people(scene.environment,42,8,6),CONFIGURATIONS["strong"],URGENCY,
                     variant=VARIANTS["personalities"],trace=trace)
        b=Simulation(scene.environment,make_people(scene.environment,42,8,6),CONFIGURATIONS["strong"],URGENCY,
                     variant=VARIANTS["personalities"])
        self.assertEqual(a.initial_people,b.initial_people)
        self.assertEqual(a.initial_people,Simulation(scene.environment,make_people(scene.environment,42,8,6)).initial_people)
        a.advance_to(20000)
        for tick in range(137,20000,137):
            b.advance_to(tick)
        b.advance_to(20000)
        self.assertEqual(report(scene,a)["experiment4_fingerprint"],report(scene,b)["experiment4_fingerprint"])
        for person in a.people:
            self.assertEqual(sum(person.spatial.occupancy.values()),20000)
            self.assertEqual(sum(person.spatial.traffic.values()),sum(person.spatial.movement.values()))
        self.assertEqual(sum(p.spatial.traffic.total() for p in a.people),a.traffic.total()-len(a.people))
        self.assertEqual(trace.report(a)["present"],a.people[0].present)
        grid=location_grid((5,3),[[(4,1,200),(1,2,50)],[(4,1,100)]],100)
        self.assertEqual(grid.shape,(3,5))
        self.assertEqual(grid[1,4],3.)
        self.assertEqual(grid[2,1],.5)
        self.assertAlmostEqual(float(np.sum(grid)),3.5)


class MotivationViewerTests(TestCase):
    def test_variant_switch_and_overlay_preserve_scene_and_clock(self) -> None:
        from tcod import lib
        from tcod.sdl.render import new_renderer
        from tcod.sdl.video import new_window
        from household.viewer import Lab
        from sdl_support import software_video
        from tower_lab_view import Canvas
        with software_video():
            window = new_window(1280,850,flags=lib.SDL_WINDOW_HIDDEN)
            renderer = new_renderer(window,driver="software",vsync=0)
            lab = Lab(window,Canvas(renderer),42,8,6)
            scene,initial = lab.scene,lab.simulation.initial_people
            for _ in range(8):
                lab.change_variant()
                self.assertIs(lab.scene,scene)
                self.assertEqual(lab.simulation.initial_people,initial)
            assert lab.variant
            self.assertEqual(lab.variant.name,"personalities")
            lab.simulation.advance_to(5000)
            before=report(scene,lab.simulation)
            lab.toggle_novelty()
            lab.draw(present=False)
            self.assertEqual(before,report(scene,lab.simulation))
            self.assertEqual(renderer.read_pixels(format="RGB").shape,(850,1280,3))
            lab.buttons.clear()
