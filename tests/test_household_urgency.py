"""Finite-discomfort scoring, urgency measurements and actual replay traces."""

from unittest import TestCase

from household.decision import decide, utility, contributions, MOVE_TICKS, NEED_SCALE
from household.discomfort import ORIGINAL, SCORING, UNIFORM, URGENCY
from household.environment import Activity, Opportunity, generate_scene
from household.habituation import ACTIVITIES, CONFIGURATIONS
from household.report import report
from household.simulation import Simulation, make_people
from household.trace import Trace
from household.viewer import Lab
from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window
from tower_lab_view import Canvas
from sdl_support import software_video
from test_household_lab import floor, resident


class DiscomfortTests(TestCase):
    def test_curve_bounds_and_marginal(self) -> None:
        for model in (UNIFORM, URGENCY):
            for curve in model.curves:
                values = [curve.value(i / 1000) for i in range(1001)]
                self.assertEqual(values[0], 0)
                self.assertTrue(all(0 <= a <= b <= curve.value(1.) for a, b in zip(values, values[1:])))
                self.assertTrue(all(curve.marginal(i / 1000) >= 0 for i in range(1001)))
                self.assertAlmostEqual(curve.marginal(.4),
                                       (curve.value(.400001) - curve.value(.399999)) / .000002, places=8)

    def test_finite_difference_cap_weight_quality_and_habituation(self) -> None:
        actor = resident(0, (0, 0), (500_000, 0, 0, 0))
        food = Opportunity(Activity.EAT, (0, 0), quality=.5)
        self.assertAlmostEqual(utility(actor, food, 0, scoring=ORIGINAL), .5*.4)
        self.assertAlmostEqual(utility(actor, food, 0, scoring=UNIFORM), .5**2-.1**2)
        self.assertAlmostEqual(utility(actor, food, 2, .5, UNIFORM), .5**2-.3**2-2*.012)
        actor.levels[0] = 100_000
        self.assertAlmostEqual(utility(actor, food, 0, .5, UNIFORM), .1**2)
        self.assertAlmostEqual(utility(actor, food, 0, .5, ORIGINAL), .1**2)
        self.assertEqual(URGENCY.benefit(0, .7, 1.2, 0.), 0.)
        self.assertAlmostEqual(URGENCY.benefit(0, .7, 1.2, 2.), 1.2*URGENCY.curves[0].value(.7))

    def test_habituated_prediction_and_competing_needs(self) -> None:
        point = (0, 0)
        food, reading = Opportunity(Activity.EAT, point), Opportunity(Activity.READ, point)
        env = floor({point}, (food, reading))
        actor = resident(0, point, (350_000, 0, 650_000, 0))
        config = CONFIGURATIONS["strong"]
        actor.habituation.anchor_values = tuple(.85 if a is Activity.EAT else 0. for a in ACTIVITIES)
        decision, _ = decide(actor, [actor], env, config, scoring=URGENCY)
        self.assertEqual(decision.chosen.opportunity, reading)
        actor.levels[0] = 1_000_000
        decision, _ = decide(actor, [actor], env, config, scoring=URGENCY)
        self.assertEqual(decision.chosen.opportunity, food)
        chosen = decision.chosen
        self.assertAlmostEqual(chosen.utility, sum(contributions(decision.needs, actor.weights, food,
                                                                 chosen.effectiveness, URGENCY)))
        self.assertLess(chosen.utility, chosen.baseline_utility)
        decision, _ = decide(actor, [actor], floor({point}, (reading,)), config, scoring=URGENCY, diagnostics=True)
        self.assertEqual(decision.chosen.opportunity, reading)
        self.assertEqual(decision.relief_options[0], (0., 0., 0.))

    def test_episode_measurement_with_crossing_and_saturation(self) -> None:
        actor = resident(0, (0, 0), (790_000, 0, 0, 0), (1000, 0, 0, 0))
        sim = Simulation(floor({(0, 0)}), [actor], scoring=URGENCY)
        sim.advance_to(400)
        metrics = actor.urgency_metrics
        self.assertEqual(metrics.maximum_ticks[0], 190)
        self.assertEqual(actor.metrics.severe_ticks[0], 390)
        self.assertEqual(len(metrics.episodes[0]), 1)
        self.assertEqual((metrics.episodes[0][0].start, metrics.episodes[0][0].end), (10., 400.))
        self.assertIsNone(metrics.episodes[0][0].first_relief)
        self.assertEqual(metrics.choice_reasons[0]["no_substantial_affordance"], 1)
        self.assertEqual(metrics.severe_modes[0]["Idle"], 390)

    def test_nominal_activity_beginning_and_actual_ineffectiveness(self) -> None:
        point = (0, 0)
        actor = resident(0, point, (900_000, 0, 0, 0), (100, 0, 0, 0))
        actor.habituation.anchor_values = tuple(.99 if a is Activity.EAT else 0. for a in ACTIVITIES)
        sim = Simulation(floor({point}, (Opportunity(Activity.EAT, point),)), [actor],
                         CONFIGURATIONS["strong-long"], URGENCY)
        sim.advance_to(1800)
        metrics = actor.urgency_metrics
        self.assertEqual(metrics.episodes[0][0].first_relief, 0.)
        self.assertGreater(metrics.choice_reasons[0]["selected_habituated"], 0)
        self.assertGreater(metrics.ineffective_completions[0]["Eat (relieving)"], 0)

    def test_trace_records_integrated_segments_and_historical_choices(self) -> None:
        scene = generate_scene(42, 8)
        config = CONFIGURATIONS["strong"]
        first = Simulation(scene.environment, make_people(scene.environment, 42, 8, 6), config, URGENCY)
        trace = Trace(4)
        second = Simulation(scene.environment, make_people(scene.environment, 42, 8, 6), config, URGENCY, trace=trace)
        original = Simulation(scene.environment, make_people(scene.environment, 42, 8, 6))
        self.assertEqual(first.initial_people, original.initial_people)
        first.advance_to(50_000)
        second.advance_to(50_000)
        self.assertEqual(report(scene, first), report(scene, second))
        self.assertEqual(trace.segments[0][0], 0)
        self.assertEqual(trace.segments[-1][1], second.time)
        self.assertEqual(trace.segments[-1][4], tuple(second.people[4].levels))
        recorded: dict[str, int] = {}
        for segment in trace.segments:
            a, b, levels, rates, end, _, mode, *_ = segment
            self.assertEqual(end, tuple(max(0, min(NEED_SCALE, n+r*(b-a))) for n,r in zip(levels, rates)))
            recorded[mode] = recorded.get(mode, 0) + b-a
        self.assertEqual(recorded, second.people[4].metrics.mode_ticks)
        selections = second.people[4].metrics.selection_history
        traced_selections = [d for d in trace.decisions if d["alternatives"][0]["activity"] != "Idle"]
        self.assertEqual(len(selections), len(traced_selections))
        for selection, decision in zip(selections, traced_selections):
            self.assertEqual(selection.needs, decision["needs"])
            self.assertEqual(selection.utility, decision["alternatives"][0]["utility"])
        third = Simulation(scene.environment, make_people(scene.environment, 42, 8, 6), config, URGENCY)
        for tick in range(37, 50_000, 37):
            third.advance_to(tick)
        third.advance_to(50_000)
        self.assertEqual(report(scene, first)["experiment3_fingerprint"], report(scene, third)["experiment3_fingerprint"])

    def test_viewer_scoring_switch_preserves_initial_conditions(self) -> None:
        with software_video():
            window = new_window(1280, 850, flags=lib.SDL_WINDOW_HIDDEN)
            renderer = new_renderer(window, driver="software", vsync=0)
            lab = Lab(window, Canvas(renderer), 42, 8, 6)
            scene = lab.scene
            initial = lab.simulation.initial_people
            for name in ("uniform", "urgency", "original"):
                lab.change_scoring()
                self.assertEqual(lab.scoring, SCORING[name])
                self.assertIs(lab.scene, scene)
                self.assertEqual(lab.simulation.initial_people, initial)
                self.assertEqual(lab.simulation.time, 0)
                lab.simulation.advance_to(50 * MOVE_TICKS)
                lab.draw(present=False)
            lab.buttons.clear()
            del lab, renderer, window
