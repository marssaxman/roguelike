"""Physical door transactions, local knowledge and lifecycle."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from actions import Action, BumpAction, MeleeAction, MovementAction, WaitAction
from components.ai import NavigationAction, Passive
from doors import install_doors, route_cost
from engine import Engine
from entity import Actor
import entity_factories
from exceptions import Impossible
from game_map import GameMap
from household.alarm import Alarm, ALARM_TICKS, hearing_cells, learn, warning_action
from household.ai import HouseholdAI
from household.environment import Environment, Opportunity, Routes
from household.motivation import Activity, Capability, HUMANOID, Need
from maze.basemap import BaseMap, Tile
from perception import can_see
from savegame import SaveError, load_game
from setup_game import new_game


class DoorTests(TestCase):
    def setUp(self) -> None:
        self.player = deepcopy(entity_factories.player)
        self.engine = Engine(self.player, np.random.default_rng(42))
        tiles = np.full((13, 7), Tile.FLOOR, dtype=object)
        tiles[5, :] = Tile.WALL
        tiles[5, 3] = Tile.DOOR
        self.floor = GameMap(self.engine, BaseMap(tiles, [], []))
        install_doors(self.floor)
        self.door = self.floor.door_at[5, 3]
        self.engine.activate_floor(self.floor)
        self.player.place(4, 3, self.floor)
        self.engine.update_fov()

    def command(self, action: Action, ticks: int) -> None:
        start = self.engine.time
        self.assertTrue(self.engine.perform_player_action(action))
        self.assertEqual(self.engine.time - start, ticks)

    def test_ordinary_deliberate_and_careful_traversal(self) -> None:
        player = self.player
        self.command(BumpAction(player, 1, 0), 100)
        self.assertTrue(self.door.is_open)
        self.assertEqual((player.x, player.y), (4, 3))
        self.command(BumpAction(player, 1, 0), 100)
        self.command(WaitAction(player), 100)
        self.assertTrue(self.door.is_open)
        self.command(BumpAction(player, 1, 0), 100)
        self.assertTrue(self.door.is_open)
        self.command(MeleeAction(player, -1, 0), 100)
        self.assertFalse(self.door.is_open)
        self.command(MeleeAction(player, -1, 0), 100)
        self.command(MeleeAction(player, -1, 0), 100)
        self.command(BumpAction(player, -1, 0, careful=True), 200)
        self.assertEqual((player.x, player.y), (5, 3))
        self.command(BumpAction(player, -1, 0, careful=True), 200)
        self.assertFalse(self.door.is_open)
        self.assertIs(self.floor.door_at[5, 3], self.door)
        self.assertIs(self.floor.base_map.tiles[5, 3], Tile.DOOR)
        self.assertTrue(self.floor.walkable[5, 3])

    def test_failed_steps_and_occupied_exchange(self) -> None:
        player = self.player
        with self.assertRaises(Impossible):
            MovementAction(player, 2, 0, careful=True).execute()
        self.assertFalse(self.door.is_open)
        BumpAction(player, 1, 0, careful=True).execute()
        with self.assertRaises(Impossible):
            BumpAction(player, 0, 1, careful=True).execute()
        self.assertTrue(self.door.is_open)
        resident = entity_factories.silly.spawn(self.floor, 6, 3)
        resident.ai = Passive(resident)
        self.assertEqual(BumpAction(player, 1, 0, careful=True).execute(), 150)
        self.assertEqual((resident.x, resident.y), (5, 3))
        self.assertTrue(self.door.is_open)
        with self.assertRaises(Impossible):
            self.door.operate(player)
        hp = resident.fighter.hp
        MeleeAction(player, -1, 0).execute()
        self.assertLess(resident.fighter.hp, hp)
        self.assertTrue(resident.hostile_toward(player))
        self.assertTrue(self.door.is_open)

    def test_atomic_adjacent_doors_and_adjusted_duration(self) -> None:
        self.floor.base_map.tiles[6, 3] = Tile.DOOR
        self.floor._derive_terrain_masks()
        install_doors(self.floor)
        second = self.floor.door_at[6, 3]
        BumpAction(self.player, 1, 0, careful=True).execute()
        with patch.object(Actor, 'action_duration', autospec=True, side_effect=lambda actor, ticks: ticks * 2):
            self.assertEqual(BumpAction(self.player, 1, 0, careful=True).execute(), 500)
        self.assertFalse(self.door.is_open)
        self.assertTrue(second.is_open)
        self.assertEqual((self.player.x, self.player.y), (6, 3))

    def test_visibility_memory_and_rest(self) -> None:
        enemy = entity_factories.orc.spawn(self.floor, 6, 3)
        self.assertFalse(can_see(enemy, self.player))
        self.assertFalse(can_see(self.player, enemy))
        self.door.operate(enemy)
        self.assertTrue(can_see(enemy, self.player))
        self.assertTrue(self.floor.player_sees(enemy))
        self.assertIn((5, 3), self.floor.remembered_open_doors)
        self.door.operate(enemy)
        self.assertFalse(can_see(enemy, self.player))
        self.assertTrue(self.floor.explored[6, 3])

        # An NPC opens during the actual scheduler while the player is resting.
        class Opener(Passive):
            def perform(inner_self) -> int:
                return MovementAction(inner_self.entity, -1, 0).execute()
        enemy.ai = Opener(enemy)
        enemy.combat = None
        self.player.fighter.hp -= 1
        # A second hostile is revealed in the same batch.
        threat = entity_factories.orc.spawn(self.floor, 8, 3)
        seen = []
        class Observer(Passive):
            def perform(inner_self) -> int:
                seen.append(can_see(inner_self.entity, self.player))
                return 100
        threat.ai = Observer(threat)
        threat.combat = None
        # Opener is itself a threat after opening, but suppress combat selection.
        from components.combat import MeleeCombat
        threat.combat = MeleeCombat()
        with patch.object(MeleeCombat, "choose_action", return_value=None):
            self.command(WaitAction(self.player), 100)
        self.assertEqual(seen, [True])
        self.assertTrue(self.engine.last_wait_interrupted)

    def test_weighted_sound_and_witnesses(self) -> None:
        self.assertIn((6, 3), hearing_cells(self.floor, (4, 3)))
        self.assertNotIn((10, 3), hearing_cells(self.floor, (4, 3)))
        self.assertNotIn((5, 2), hearing_cells(self.floor, (4, 3)))
        speaker = entity_factories.soldier.spawn(self.floor, 3, 3)
        listener = entity_factories.archer.spawn(self.floor, 10, 3)
        report = Alarm(self.player, (4, 3), 0, ALARM_TICKS)
        learn(speaker, report)
        self.assertIsNone(warning_action(speaker))
        self.door.operate(self.player)
        warning = warning_action(speaker)
        assert warning is not None
        warning.execute()
        self.assertIs(listener.alarm, report)
        # Closed path costs more than the five-step route around the wall end.
        self.door.operate(self.player)
        self.floor.terrain_walkable[5, 2] = True
        self.assertIn((9, 3), hearing_cells(self.floor, (4, 3)))

    def test_routes_retain_pending_step_and_animal_reconsiders(self) -> None:
        self.player.place(1, 1)
        self.engine.update_fov()
        resident = entity_factories.silly.spawn(self.floor, 4, 3)
        routes = Routes(resident)
        route = routes.approach((7, 3))
        assert route is not None
        self.assertEqual(route[0], 400)
        path = routes.path((7, 3), route[1])
        self.assertEqual(path[0], (5, 3))
        step = NavigationAction(resident, path[0], path=path)
        self.assertEqual(step.execute(), 100)
        self.assertEqual(path[0], (5, 3))
        self.assertEqual((resident.x, resident.y), (4, 3))
        self.assertEqual(step.execute(), 100)
        self.assertNotEqual(path[0], (5, 3))
        self.assertEqual((resident.x, resident.y), (5, 3))
        resident.place(6, 3)
        self.door.operate(resident)
        rat = entity_factories.rat.spawn(self.floor, 4, 3)
        self.assertEqual(route_cost(rat)[5, 3], 0)
        self.assertIsNone(Routes(rat).approach((7, 3)))
        with self.assertRaises(Impossible):
            MovementAction(rat, 1, 0).execute()
        self.door.operate(resident)
        self.assertEqual(route_cost(rat)[5, 3], 1)
        self.assertIsNotNone(Routes(rat).approach((7, 3)))

    def test_household_opening_retains_goal_and_does_not_exercise(self) -> None:
        self.player.place(1, 1)
        self.engine.update_fov()
        actor = entity_factories.silly.spawn(self.floor, 4, 3)
        actor.ai = ai = HouseholdAI(actor)
        personality = replace(HUMANOID.sample(np.random.default_rng(11)), closes_doors=True)
        ai.configure(HUMANOID, personality, np.random.default_rng(12))
        goal = Opportunity(Activity.WALK, Capability.WALK, (7, 3))
        self.floor.household_environment = Environment((goal,), {}, {})
        ai.goal = goal
        ai.path = [(5, 3), (6, 3), (7, 3)]
        ai.travel_deadline = 2000
        ai.activity_remaining = 500
        self.assertEqual(ai.perform(), 100)
        self.assertEqual(ai.path[0], (5, 3))
        self.assertIs(ai.goal, goal)
        self.assertGreaterEqual(ai.pending_rates[Need.EXERCISE], 0)
        self.assertEqual(ai.perform(), 100)
        self.assertEqual(ai.position, (5, 3))
        self.assertEqual(ai.perform(), 200)
        self.assertFalse(self.door.is_open)

    def test_combat_pursuit_and_investigation_open_door(self) -> None:
        actor = entity_factories.soldier.spawn(self.floor, 6, 3)
        combat = actor.combat
        assert combat is not None and actor.ai is not None
        combat.set_target(self.player)
        combat.last_seen = (4, 3)
        combat.path = [(5, 3), (4, 3)]
        action = combat.choose_action(actor.ai)
        assert action is not None
        self.assertEqual(combat.path[0], (5, 3))
        action.execute()
        self.assertTrue(self.door.is_open)
        self.assertEqual(combat.path[0], (5, 3))
        action = combat.choose_action(actor.ai)
        assert action is not None
        action.execute()
        self.assertEqual((actor.x, actor.y), (5, 3))
        actor.place(6, 3)
        self.door.operate(actor)
        from components.combat import MeleeCombat
        actor.combat = combat = MeleeCombat()
        learn(actor, Alarm(self.player, (4, 3), 0, ALARM_TICKS))
        action = combat.choose_action(actor.ai)
        assert action is not None
        action.execute()
        self.assertTrue(self.door.is_open)
        self.assertEqual(combat.path[0], (5, 3))

    def test_save_open_occupied_door_and_suspension(self) -> None:
        BumpAction(self.player, 1, 0, careful=True).execute()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "door.sav"
            self.engine.save_as(path)
            loaded = load_game(path)
        door = loaded.game_map.door_at[5, 3]
        self.assertTrue(door.is_open)
        self.assertFalse(door.parent.blocks_movement)
        self.assertTrue(loaded.game_map.transparent[5, 3])
        self.assertEqual((loaded.player.x, loaded.player.y), (5, 3))

    def test_rejects_occupied_closed_door(self) -> None:
        self.player.place(5, 3)
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(SaveError, "closed doorway"):
                self.engine.save_as(Path(directory) / "door.sav")

    def test_generated_doors_and_suspension(self) -> None:
        engine = new_game(seed=42)
        for floor in engine.game_world.tower:
            positions = {tuple(map(int, p)) for p in np.argwhere(floor.base_map.tiles == Tile.DOOR)}
            self.assertEqual(set(floor.door_at), positions)
            for point, door in floor.door_at.items():
                self.assertFalse(door.is_open)
                self.assertIsNone(floor.get_actor_at_location(*point))
                self.assertNotIn(point, floor.furniture_at)
        floor = engine.game_map
        door = next(iter(floor.door_at.values()))
        door.set_open(True)
        engine.game_world.go_to_next_level()
        self.assertTrue(engine.perform_player_action(WaitAction(engine.player)))
        self.assertTrue(door.is_open)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "tower.sav"
            engine.save_as(path)
            engine = load_game(path)
        floor = engine.game_world.tower[0]
        door = floor.door_at[door.position]
        self.assertTrue(door.is_open)
        engine.game_world.go_to_prev_level()
        self.assertTrue(door.is_open)
        self.assertTrue(floor.transparent[door.position])

    def test_unseen_change_preserves_last_observed_art_and_route(self) -> None:
        from household.environment import environment
        self.door.operate(self.player)
        original_environment = environment(self.floor)
        # An actor plans while the door is out of sight behind another wall.
        self.floor.transparent[2, :] = False
        self.player.place(1, 3)
        self.engine.update_fov()
        self.assertFalse(self.floor.visible[5, 3])
        resident = entity_factories.silly.spawn(self.floor, 1, 1)
        assert resident.ai is not None
        operator = entity_factories.silly.spawn(self.floor, 6, 3)
        path = resident.ai.get_path_to(7, 3)
        self.assertIn((5, 3), path)
        self.door.operate(operator)
        self.assertIn((5, 3), self.floor.remembered_open_doors)
        self.assertEqual(resident.ai.get_path_to(7, 3), path)
        self.assertIs(environment(self.floor), original_environment)
        self.player.place(4, 3)
        self.engine.update_fov()
        self.assertNotIn((5, 3), self.floor.remembered_open_doors)

    def test_closed_door_prevents_witnessing(self) -> None:
        victim = entity_factories.soldier.spawn(self.floor, 4, 4)
        witness = entity_factories.soldier.spawn(self.floor, 6, 3)
        MeleeAction(self.player, 0, 1).execute()
        self.assertIsNotNone(victim.alarm)
        self.assertIsNone(witness.alarm)
        self.door.operate(self.player)
        MeleeAction(self.player, 0, 1).execute()
        self.assertIsNotNone(witness.alarm)

    def test_furniture_and_door_combined_costs(self) -> None:
        from furnishing import FurnishedRoom, Kind, Placement, Pose, RectSite, SizedOffering
        table = Placement(SizedOffering(1, Kind.WORKTABLE, (1, 2)),
                          RectSite(1, (6, 3), (1, 3), Pose(1, 2)))
        self.floor.furnished_rooms = {1: FurnishedRoom(1, (0.,)*8, 42, (table,), (), None)}
        self.floor._derive_terrain_masks()
        self.player.place(6, 3)
        self.engine.update_fov()
        self.assertEqual(BumpAction(self.player, -1, 0, careful=True).execute(), 200)
        self.assertEqual(BumpAction(self.player, 1, 0, careful=True).execute(), 300)
        self.assertFalse(self.door.is_open)

    def test_burglar_in_bedroom_resident_opens_door_in_ordinary_play(self) -> None:
        engine = new_game(seed=42)
        player, floor = engine.player, engine.game_map
        for dx, dy, careful in ((1, 1, False), (1, 1, False), (1, 1, True), (-1, 1, True)):
            self.assertTrue(engine.perform_player_action(BumpAction(player, dx, dy, careful=careful)))
        door = floor.door_at[46, 4]
        self.assertEqual((player.x, player.y), (45, 5))
        self.assertFalse(door.is_open)
        for _ in range(20):
            self.assertTrue(engine.perform_player_action(WaitAction(player)))
            if door.is_open:
                break
        self.assertTrue(door.is_open)
        self.assertEqual(player.fighter.hp, 30)
        # The guard opens the door on the way to rest, before seeing the burglar.
        guard = floor.get_actor_at_location(45, 3)
        assert guard is not None and guard.household_controller is not None and guard.combat is not None
        self.assertEqual(guard.name, "Guard")
        self.assertEqual(guard.household_controller.mode, "walking")
        self.assertIsNone(guard.combat.target)

    def test_save_during_household_opening_retains_pending_waypoint(self) -> None:
        self.player.place(1, 1)
        self.engine.update_fov()
        actor = entity_factories.silly.spawn(self.floor, 4, 3)
        actor.ai = ai = HouseholdAI(actor)
        ai.configure(HUMANOID, HUMANOID.sample(np.random.default_rng(11)), np.random.default_rng(12))
        ai.goal = Opportunity(Activity.WALK, Capability.WALK, (7, 3))
        ai.path = [(5, 3), (6, 3), (7, 3)]
        ai.travel_deadline = 2000
        ai.activity_remaining = 500
        self.command(WaitAction(self.player), 100)
        self.assertTrue(self.door.is_open)
        self.assertEqual(ai.path[0], (5, 3))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "journey.sav"
            self.engine.save_as(path)
            loaded = load_game(path)
        restored = next(a for a in loaded.game_map.actors if a.schedule_id == actor.schedule_id)
        assert isinstance(restored.ai, HouseholdAI)
        self.assertEqual(restored.ai.path, ai.path)
        self.assertEqual(restored.next_ready, actor.next_ready)
        self.assertTrue(loaded.perform_player_action(WaitAction(loaded.player)))
        self.assertEqual((restored.x, restored.y), (5, 3))
        self.assertEqual(restored.ai.path[0], (6, 3))

    def test_attack_cursor_can_target_door(self) -> None:
        from tcod.event import KeyDown, KeySym, Modifier, Scancode
        from input_handlers import AttackTargetingHandler, MainGameEventHandler
        handler = MainGameEventHandler(self.engine)
        targeting = handler.ev_keydown(KeyDown(sym=KeySym.A, scancode=Scancode.A, mod=Modifier.NONE))
        self.assertIsInstance(targeting, AttackTargetingHandler)
        assert isinstance(targeting, AttackTargetingHandler)
        self.assertIsNone(targeting.attack_error((5, 3)))
        self.assertIsNotNone(targeting.attack_error((6, 3)))
        self.command(targeting.on_index_selected((5, 3)), 100)
        self.assertTrue(self.door.is_open)
        self.assertEqual((self.player.x, self.player.y), (4, 3))
