"""Habituation is isolated, time-based, and observable in the same lab."""

import json
from math import exp
from pathlib import Path
from unittest import TestCase

from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from household.decision import NEED_SCALE, RULES, decide, utility
from household.environment import Activity, Opportunity, generate_scene
from household.habituation import (ACTIVITIES, ACTIVITY_INDEX, BASELINE, CONFIGURATIONS, Habituation,
                                   mean_effectiveness)
from household.metrics import PersonMetrics
from household.report import report
from household.simulation import Simulation, make_people
from household.viewer import Lab
from sdl_support import software_video
from test_household_lab import floor, resident
from tower_lab_view import Canvas

STRONG = CONFIGURATIONS["strong"]


class HabituationTests(TestCase):
    def test_rise_recovery_independence_and_bounds(self) -> None:
        history = Habituation()
        eat = ACTIVITY_INDEX[Activity.EAT]
        rest = ACTIVITY_INDEX[Activity.REST]
        history.transition(Activity.EAT, 0, STRONG)
        values = history.values_at(STRONG.rise_ticks, STRONG)
        self.assertAlmostEqual(values[eat], 1 - exp(-1))
        self.assertEqual(values[rest], 0.)
        # Reading the state does not move its anchor or change later results.
        self.assertEqual(history.anchor_tick, 0)
        history.transition(Activity.REST, STRONG.rise_ticks, STRONG)
        later = history.values_at(STRONG.rise_ticks + STRONG.recovery_ticks, STRONG)
        self.assertAlmostEqual(later[eat], values[eat] * exp(-1))
        self.assertAlmostEqual(later[rest], 1 - exp(-STRONG.recovery_ticks / STRONG.rise_ticks))
        very_late = history.values_at(10**9, STRONG)
        self.assertTrue(all(0 <= value <= 1 for value in very_late))
        self.assertEqual(very_late[rest], 1.)
        history.transition(None, 10**9, STRONG)
        self.assertEqual(history.values_at(2 * 10**9, STRONG), (0.,) * len(ACTIVITIES))

    def test_prediction_includes_recovery_and_rise(self) -> None:
        history = Habituation()
        history.transition(Activity.EAT, 0, STRONG)
        tick = 2000
        duration = RULES[Activity.EAT].duration
        initial = 1-exp(-1)
        expected = mean_effectiveness(initial, duration, STRONG.strength(Activity.EAT), STRONG.rise_ticks)
        immediate = history.predicted(Activity.EAT, tick, 0, duration, STRONG)
        delayed = history.predicted(Activity.EAT, tick, 4000, duration, STRONG)
        self.assertAlmostEqual(immediate, expected)
        self.assertGreater(delayed, immediate)
        blocks = history.relief_factors(Activity.EAT, tick, duration, 100, STRONG)
        self.assertAlmostEqual(sum(blocks) / len(blocks), immediate)
        self.assertGreater(blocks[0], blocks[-1])
        self.assertEqual(history.predicted(Activity.EAT, tick, 0, duration, CONFIGURATIONS["social"]), 1.)

    def test_utility_limits_satisfaction_after_habituation(self) -> None:
        point = (0,0)
        actor = resident(0, point, (200_000,0,0,0))
        opportunity = Opportunity(Activity.EAT, point)
        # Relief .8 * .4 still exceeds need .2. This is the min operation's expected order.
        self.assertAlmostEqual(utility(actor, opportunity, 0, .4), utility(actor, opportunity, 0))
        self.assertAlmostEqual(utility(actor, opportunity, 0, .1), .2 * .08)
        actor.levels[0] = 500_000
        actor.habituation.anchor_values = tuple(.99 if a is Activity.EAT else 0. for a in ACTIVITIES)
        decision, _ = decide(actor, [actor], floor({point}, (opportunity,)), STRONG, 0)
        self.assertIsNone(decision.chosen.opportunity)
        self.assertEqual(decision.baseline_chosen.opportunity, opportunity)
        eat = next(c for c in decision.alternatives if c.opportunity == opportunity)
        self.assertLess(eat.utility, eat.baseline_utility)
        self.assertLess(eat.effectiveness, 1.)

    def test_actual_satisfaction_and_fixed_block_subdivision(self) -> None:
        point = (0,0)
        env = floor({point}, (Opportunity(Activity.EAT, point),))
        baseline_actor = resident(0, point, (950_000,0,0,0))
        baseline = Simulation(env, [baseline_actor])
        baseline.advance_to(900)
        first_actor = resident(0, point, (950_000,0,0,0))
        second_actor = resident(0, point, (950_000,0,0,0))
        first = Simulation(env, [first_actor], STRONG)
        second = Simulation(env, [second_actor], STRONG)
        first.advance_to(900)
        for tick in range(13, 900, 13):
            second.advance_to(tick)
        second.advance_to(900)
        self.assertEqual(first_actor.levels, second_actor.levels)
        self.assertGreater(first_actor.levels[0], baseline_actor.levels[0])
        predicted = mean_effectiveness(0., 900, STRONG.strength(Activity.EAT), STRONG.rise_ticks)
        # Rounding each fixed block's per-tick rate incurs <= 0.5 millionths/tick.
        self.assertAlmostEqual((950_000-first_actor.levels[0])/NEED_SCALE, .8*predicted, delta=.00045)
        self.assertEqual(first_actor.habituation.values_at(900, STRONG), second_actor.habituation.values_at(900, STRONG))
        self.assertEqual(first_actor.metrics.mode_ticks, second_actor.metrics.mode_ticks)
        for a,b in zip(first_actor.metrics.need_integrals, second_actor.metrics.need_integrals):
            self.assertAlmostEqual(a,b,delta=1e-5)

    def test_passive_company_unchanged(self) -> None:
        env = floor({(0,0), (1,0)})
        def simulate(config: str) -> Simulation:
            people = [resident(i, point, (0,0,0,0), (0,0,0,25)) for i, point in enumerate(((0,0),(1,0)))]
            simulation = Simulation(env, people, CONFIGURATIONS[config])
            simulation.advance_to(200)
            return simulation
        before, after = simulate("baseline"), simulate("strong")
        self.assertEqual([p.levels for p in before.people], [p.levels for p in after.people])
        self.assertEqual(after.people[0].levels[3], 2000)
        self.assertEqual(after.people[0].metrics.company_ticks, 200)

    def test_sequence_metrics_ignore_travel_and_idle(self) -> None:
        metrics = PersonMetrics()
        metrics.activity_starts = [(10, Activity.EAT), (1100, Activity.EAT), (2000, Activity.READ),
                                   (4000, Activity.EAT), (6000, Activity.EAT)]
        summary = metrics.variation_report()
        self.assertEqual(summary["distinct_activities"], 2)
        self.assertEqual(summary["consecutive_repetitions"], {"Eat": 2})
        self.assertEqual(summary["longest_repetition_streak"], 2)
        self.assertEqual(summary["activity_pairs"], 4)
        self.assertEqual(summary["repeat_intervals_ticks"], {
            "Eat": {"count": 3, "min": 1090, "median": 2000, "p90": 2900, "max": 2900},
            "Rest": {"count": 0}, "Sleep": {"count": 0}, "Read": {"count": 0}, "Company": {"count": 0},
        })

    def test_seeded_replay_and_old_baseline_fingerprint(self) -> None:
        scene = generate_scene(42,8)
        env = scene.environment
        baseline = Simulation(env, make_people(env,42,8,6), BASELINE)
        baseline.advance_to(10000)
        recorded = json.loads(Path("experiments/household-1/seed-42-floor-8-first-100.json").read_text())
        self.assertEqual(report(scene, baseline)["fingerprint"], recorded["fingerprint"])
        first = Simulation(env, make_people(env,42,8,6), STRONG)
        second = Simulation(env, make_people(env,42,8,6), STRONG)
        self.assertEqual(first.initial_people, baseline.initial_people)
        first.advance_to(70_000)
        for tick in range(37,70_000,37):
            second.advance_to(tick)
        second.advance_to(70_000)
        self.assertEqual(report(scene,first)["experiment2_fingerprint"], report(scene,second)["experiment2_fingerprint"])
        for person in first.people:
            self.assertEqual(sum(person.metrics.selections.values()), len(person.metrics.selection_history))
            self.assertTrue(all(0 <= h <= 1 for h in person.habituation.values_at(first.time, STRONG)))


class HabituationViewerTests(TestCase):
    def test_config_switch_keeps_scene_and_restarts_paired_people(self) -> None:
        with software_video():
            window = new_window(1280,850,flags=lib.SDL_WINDOW_HIDDEN)
            renderer = new_renderer(window,driver="software",vsync=0)
            lab = Lab(window,Canvas(renderer),42,8,6)
            scene = lab.scene
            initial = lab.simulation.initial_people
            lab.simulation.advance_to(10_000)
            lab.playing = True
            lab.change_configuration()
            self.assertEqual(lab.config.name,"moderate")
            self.assertIs(lab.scene,scene)
            self.assertEqual(lab.simulation.time,0)
            self.assertFalse(lab.playing)
            self.assertEqual(lab.simulation.initial_people,initial)
            lab.simulation.advance_to(10_000)
            lab.draw(present=False)
            self.assertEqual(renderer.read_pixels(format="RGB").shape,(850,1280,3))
            for _ in range(len(CONFIGURATIONS)-1):
                lab.change_configuration()
            self.assertEqual(lab.config,BASELINE)
            self.assertEqual(lab.simulation.initial_people,initial)
