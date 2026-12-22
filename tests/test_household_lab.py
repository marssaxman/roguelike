"""Clock, decisions, occupancy, real furnishing integration and SDL observation."""

from unittest import TestCase

from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from furnishing import Kind, occupied_tiles
from household.decision import IDLE_TICKS, NEED_SCALE, RULES, decide
from household.environment import Activity, Environment, Opportunity, generate_scene
from household.metrics import integrate_need
from household.report import report
from household.simulation import Inhabitant, Simulation, make_people
from household.viewer import Lab
from maze.basemap import Position
from sdl_support import software_video
from tower_lab_view import Canvas


def floor(points: set[Position], opportunities: tuple[Opportunity, ...] = (),
          seats: frozenset[Position] = frozenset()) -> Environment:
    return Environment(frozenset(points), seats, opportunities, {p: 1 for p in points | seats})


def resident(identity: int, position: Position, levels: tuple[int, ...],
             growth: tuple[int, ...] = (0, 0, 0, 0)) -> Inhabitant:
    return Inhabitant(identity, f"Actor {identity}", position, list(levels), growth, (1., 1., 1., 1.))


class HouseholdCoreTests(TestCase):
    def test_clock_integrates_activity_over_duration_and_metrics(self) -> None:
        point = (1, 1)
        env = floor({point}, (Opportunity(Activity.EAT, point),))
        actor = resident(0, point, (800_000, 0, 0, 0), (30, 20, 35, 25))
        sim = Simulation(env, [actor])
        sim.step()
        rule = RULES[Activity.EAT]
        self.assertEqual((sim.time, actor.ready, actor.mode), (0, rule.duration, "Eat"))
        relief = round(.8 * NEED_SCALE / rule.duration)
        sim.advance_to(400)
        self.assertEqual(actor.levels[0], 800_000+(30-relief)*400)
        self.assertEqual(actor.metrics.mode_ticks["Eat"], 400)
        self.assertEqual(actor.metrics.completions["Eat"], 0)
        sim.advance_to(rule.duration)
        self.assertEqual(actor.metrics.completions["Eat"], 1)
        self.assertEqual(actor.metrics.mode_ticks["Eat"], rule.duration)
        self.assertEqual(sum(actor.metrics.mode_ticks.values()), sim.time)
        self.assertEqual(actor.ready, rule.duration + IDLE_TICKS)

    def test_clamped_integral_and_severe_need_durations(self) -> None:
        self.assertEqual(integrate_need(700_000, 1000, 400), (1_000_000, 355_000_000., 300.))
        self.assertEqual(integrate_need(900_000, -1000, 1000), (0, 405_000_000., 100.))
        self.assertEqual(integrate_need(800_000, 0, 200), (800_000, 160_000_000., 200.))

    def test_unavailable_and_unreachable_opportunities(self) -> None:
        near = Opportunity(Activity.EAT, (1, 0))
        far = Opportunity(Activity.EAT, (4, 0))
        other_site = Opportunity(Activity.EAT, (2, 0))
        env = floor({(0,0), (1,0), (2,0), (4,0)}, (near, far, other_site))
        actor = resident(0, (0,0), (900_000,0,0,0))
        blocker = resident(1, (2,0), (0,0,0,0))
        decision, path = decide(actor, [actor, blocker], env)
        self.assertEqual(decision.chosen.opportunity, near)
        self.assertEqual(path, [(1,0)])
        self.assertGreaterEqual(decision.unavailable, 1)
        self.assertGreaterEqual(decision.unreachable, 1)
        self.assertEqual(sum(c.opportunity is not None and c.opportunity.activity == Activity.EAT
                             for c in decision.alternatives), 1)

    def test_seat_reservation_collision_and_ordinary_routes(self) -> None:
        seat = (1,1)
        env = floor({(0,0), (1,0), (2,0), (0,1), (2,1)},
                    (Opportunity(Activity.EAT, seat, (1,1), Kind.WORKTABLE, seated=True),), frozenset({seat}))
        first = resident(0, (0,0), (950_000,0,0,0))
        second = resident(1, (2,0), (950_000,0,0,0))
        sim = Simulation(env, [first, second])
        sim.step()
        self.assertEqual(first.position, (0,1))  # cardinal approach before chair entry
        self.assertEqual(first.ready, 100)
        sim.step()
        self.assertEqual(second.mode, "Idle")
        self.assertIsNone(second.plan)
        self.assertGreater(second.metrics.unavailable_options, 0)
        sim.step()
        self.assertEqual(first.position, seat)
        self.assertEqual(first.ready, 200)
        sim.step()
        self.assertEqual(first.mode, "Eat")
        for _ in range(30):
            sim.step()
            self.assertNotEqual(first.position, second.position)
        self.assertNotIn(seat, env.routes((0,0), set()).distances)

    def test_furnishing_capacity_applies_across_positions(self) -> None:
        first = Opportunity(Activity.SLEEP, (0,0), (1,7), Kind.BED)
        second = Opportunity(Activity.SLEEP, (2,0), (1,7), Kind.BED)
        env = floor({(x, 0) for x in range(3)}, (first, second))
        people = [resident(0, (0,0), (0,950_000,0,0)), resident(1, (2,0), (0,950_000,0,0))]
        sim = Simulation(env, people)
        sim.step()
        sim.step()
        self.assertEqual(people[0].mode, "Sleep")
        self.assertEqual(people[1].mode, "Idle")
        self.assertIsNone(people[1].plan)

    def test_adjacent_chairs_require_an_ordinary_approach(self) -> None:
        origin, destination = (0,1), (1,1)
        target = Opportunity(Activity.REST, destination, seated=True)
        env = floor({(0,0), (1,0)}, (target,), frozenset({origin, destination}))
        routes = env.routes(origin, set())
        self.assertEqual(routes.approach(target), (3, (1,0)))
        self.assertEqual(routes.path(target, (1,0)), [(0,0), (1,0), destination])

    def test_blocked_goal_is_abandoned_and_social_target_is_not_chased(self) -> None:
        goal = Opportunity(Activity.EAT, (2,0))
        env = floor({(0,0), (1,0), (2,0), (5,0)}, (goal,))
        actor = resident(0, (0,0), (950_000,0,0,0))
        other = resident(1, (1,0), (0,0,0,0))
        sim = Simulation(env, [actor, other])
        actor.plan = goal
        actor.path = [(1,0), (2,0)]
        actor.travel_deadline = 2000
        sim.advance_to(200)
        self.assertEqual(actor.metrics.failed_routes, 3)
        self.assertEqual(actor.metrics.abandonments["Eat"], 1)
        self.assertIsNone(actor.plan)
        self.assertEqual(actor.position, (0,0))
        actor.plan = Opportunity(Activity.COMPANY, actor.position, companion=1)
        other.position = (5,0)
        sim.advance_to(500)
        self.assertEqual(actor.metrics.abandonments["Company"], 1)
        self.assertIsNone(actor.plan)

    def test_empty_environment_keeps_running_with_unsatisfied_needs(self) -> None:
        actor = resident(0, (0,0), (0,0,0,0), (50,50,50,50))
        sim = Simulation(floor({(0,0)}), [actor])
        sim.advance_to(30_000)
        self.assertEqual(actor.levels, [NEED_SCALE] * 4)
        self.assertEqual(actor.metrics.mode_ticks, {"Idle": 30_000})
        self.assertEqual(actor.metrics.severe_ticks, [14_000.] * 4)
        self.assertEqual(sim.time, 30_000)

    def test_production_floor_and_chunked_determinism(self) -> None:
        scene = generate_scene(42,8)
        env = scene.environment
        occupied = {p for item in scene.furnished.placements for p in occupied_tiles(item.site)}
        self.assertFalse(env.walkable & occupied)
        self.assertEqual(env.walkable, scene.furnished.architecture.walkable - occupied)
        self.assertEqual(set(o.activity for o in env.opportunities), set(Activity) - {Activity.COMPANY, Activity.WALK})
        for option in env.opportunities:
            self.assertIn(option.position, env.seats if option.seated else env.walkable)
        first = Simulation(env, make_people(env,42,8,6))
        second = Simulation(env, make_people(env,42,8,6))
        first.advance_to(35_000)
        for tick in range(37,35_000,37):
            second.advance_to(tick)
        second.advance_to(35_000)
        self.assertEqual(report(scene, first)["fingerprint"], report(scene, second)["fingerprint"])
        self.assertEqual(len({person.position for person in first.people}), 6)
        for person in first.people:
            self.assertEqual(sum(person.metrics.mode_ticks.values()), first.time)
            self.assertEqual(sum(person.metrics.room_ticks.values()), first.time)
            self.assertTrue(all(0 <= value <= NEED_SCALE for value in person.levels))


class HouseholdViewerTests(TestCase):
    def test_draw_inspect_step_speed_restart_and_floor_change(self) -> None:
        with software_video():
            window = new_window(1280,850,flags=lib.SDL_WINDOW_HIDDEN)
            renderer = new_renderer(window,driver="software",vsync=0)
            lab = Lab(window,Canvas(renderer),42,8,6)
            lab.draw(present=False)
            self.assertEqual(renderer.read_pixels(format="RGB").shape, (850,1280,3))
            lab.click(lab.center(lab.simulation.people[2].position))
            self.assertEqual(lab.selected, 2)
            lab.single_step()
            self.assertEqual(lab.simulation.actions, 1)
            lab.toggle_play()
            lab.change_speed(3)
            self.assertTrue(lab.tick(.1))
            self.assertGreater(lab.simulation.actions, 1)
            lab.draw(present=False)
            self.assertIsNotNone(lab.simulation.people[0].decision)
            point = lab.center(lab.person.position)
            lab.view.zoom_at(*point, 2.)
            self.assertEqual(lab.view.pick(*point), lab.person.position)
            lab.fit()
            self.assertEqual(lab.view.zoom, 1.)
            lab.reload()
            self.assertEqual(lab.simulation.time, 0)
            self.assertEqual(lab.simulation.actions, 0)
            self.assertEqual(lab.seed, 42)
            lab.change_floor(1)
            self.assertEqual(lab.floor, 9)
            lab.seed_text = "6"
            lab.reload()
            self.assertEqual(lab.seed, 6)
            lab.draw(present=False)
