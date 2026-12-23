"""Deliberate attacks, persistent aggression, and player targeting."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
import tcod
from tcod.event import KeyDown, KeySym, Modifier, Scancode

from actions import ItemAction, MeleeAction, WaitAction
import color
from components.ai import Passive
from components.combat import RangedCombat
from engine import Engine
from entity import Actor
import entity_factories
from furnishing import FurnishedRoom, Kind, Placement, Site, SizedOffering
from game_map import GameMap
from household.ai import HouseholdAI
from household.casting import CAST
from household.environment import Environment, Opportunity
from household.motivation import Activity, Capability, HUMANOID, NEED_SCALE, Need, PROFILES
from household.population import create_resident
from input_handlers import AttackTargetingHandler, BaseEventHandler, MainGameEventHandler, MOVE_KEYS, RestingEventHandler
from maze.basemap import BaseMap, Tile
from savegame import load_game
from setup_game import new_game


def press(handler: BaseEventHandler, key: KeySym, mod: Modifier = Modifier.NONE) -> BaseEventHandler:
    return handler.handle_events(KeyDown(sym=key, mod=mod, scancode=Scancode.UNKNOWN))


class ProvocationTests(TestCase):
    def setUp(self) -> None:
        self.engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        self.player = self.engine.player
        chair = Placement(SizedOffering(1, Kind.CHAIR), Site(1, (6, 3), (6, 3)))
        room = FurnishedRoom(1, (0.,)*8, 42, (chair,), (), None)
        tiles = np.full((14, 9), Tile.FLOOR, dtype=object)
        tiles[2, 2] = Tile.WALL
        self.floor = GameMap(self.engine, BaseMap(tiles, [], []), furnished_rooms={1: room})
        self.engine.game_map = self.floor
        self.player.place(2, 3, self.floor)
        self.engine.update_fov()
        self.floor.household_environment = Environment(
            (Opportunity(Activity.EAT, Capability.DINE, (6, 3), 1., chair, chair),),
            {(x, y): 1 for x in range(14) for y in range(9)}, {1: ((8, 4),)})

    def resident(self, position: tuple[int, int]) -> Actor:
        appearance = CAST[0]
        return create_resident(self.floor, position, appearance.roles[0], appearance,
                               HUMANOID, PROFILES[0], np.random.default_rng(12))

    def test_ctrl_attack_all_translated_direction_bindings(self) -> None:
        for key, (dx, dy) in MOVE_KEYS.items():
            for mod in (Modifier.LCTRL, Modifier.RCTRL | Modifier.SHIFT | Modifier.NUM):
                with self.subTest(key=key, mod=mod):
                    self.setUp()
                    self.player.place(5, 5)
                    self.engine.update_fov()
                    resident = self.resident((5 + dx, 5 + dy))
                    resident.next_ready = 200
                    hp = resident.fighter.hp
                    scancode = Scancode[key.name]
                    translated = KeySym(tcod.lib.SDL_GetKeyFromScancode(scancode, mod, True))
                    MainGameEventHandler(self.engine).handle_events(
                        KeyDown(sym=translated, mod=mod, scancode=scancode))
                    self.assertEqual((self.player.x, self.player.y), (5, 5))
                    self.assertLess(resident.fighter.hp, hp)
                    self.assertTrue(resident.hostile_toward(self.player))
                    self.assertFalse(self.player.hostile_toward(resident))
                    self.assertEqual(self.engine.time, 100)
                    self.assertEqual(resident.next_ready, 200)
                    self.assertIsNone(resident.combat)
                    self.assertFalse(self.engine.visible_threat())

    def test_rejected_attacks_do_not_move_operate_or_provoke(self) -> None:
        handler = MainGameEventHandler(self.engine)
        for direction in (KeySym.RIGHT, KeySym.UP):
            self.assertIs(press(handler, direction, Modifier.CTRL), handler)
        cupboard = entity_factories.pantry_cupboard.spawn(self.floor, 3, 3)
        contents = cupboard.mechanism
        self.assertIs(press(handler, KeySym.RIGHT, Modifier.CTRL), handler)
        self.assertIs(cupboard.mechanism, contents)
        self.assertFalse(self.player.inventory.items)
        self.floor.entities.remove(cupboard)
        stairs = entity_factories.upward_stairs.spawn(self.floor, 3, 3)
        self.assertIs(press(handler, KeySym.RIGHT, Modifier.CTRL), handler)
        self.floor.entities.remove(stairs)
        self.assertEqual((self.player.x, self.player.y), (2, 3))
        resident = self.resident((6, 3))
        resident.combat = RangedCombat()
        self.player.place(5, 2)
        self.engine.update_fov()
        hp = resident.fighter.hp
        self.assertIs(press(handler, KeySym.PAGEDOWN, Modifier.CTRL), handler)
        self.assertFalse(resident.hostile_toward(self.player))
        self.player.place(5, 3)
        self.engine.update_fov()
        self.floor.visible[6, 3] = False
        self.assertIs(press(handler, KeySym.RIGHT, Modifier.CTRL), handler)
        self.assertEqual(resident.fighter.hp, hp)
        self.assertFalse(resident.hostile_toward(self.player))
        self.assertEqual(self.engine.time, 0)
        self.floor.visible[6, 3] = True
        press(handler, KeySym.RIGHT, Modifier.CTRL)
        self.assertTrue(resident.hostile_toward(self.player))
        self.assertLess(resident.fighter.hp, hp)
        self.assertEqual(self.engine.time, 100)

    def test_targeting_navigation_rejection_confirmation_and_cancellation(self) -> None:
        resident = self.resident((3, 3))
        resident.next_ready = 200
        distant = self.resident((7, 3))
        distant.become_hostile_toward(self.player)
        handler = MainGameEventHandler(self.engine)
        targeter = press(handler, KeySym.A)
        assert isinstance(targeter, AttackTargetingHandler)
        self.assertEqual(self.engine.mouse_location, (2, 3))
        self.assertIs(press(targeter, KeySym.RETURN), targeter)
        self.assertIn("yourself", self.engine.message_log.messages[-1].plain_text)
        press(targeter, KeySym.RIGHT)
        self.floor.visible[3, 3] = False
        self.assertEqual(targeter.attack_error((3, 3)), "You can't see that location.")
        self.assertEqual(self.floor.get_names_at_location(3, 3), "")
        self.assertIs(press(targeter, KeySym.RETURN), targeter)
        self.assertEqual(self.engine.time, 0)
        self.assertFalse(resident.hostile_toward(self.player))
        self.floor.visible[3, 3] = True
        self.assertIsNone(targeter.attack_error(self.engine.mouse_location))
        self.assertEqual(targeter.cursor_color, color.status_effect_applied)
        press(targeter, KeySym.RIGHT, Modifier.CTRL)
        self.assertEqual(self.engine.mouse_location, (13, 3))
        self.assertIs(press(targeter, KeySym.RETURN), targeter)
        self.assertEqual(targeter.cursor_color, color.error)
        self.assertEqual(self.engine.time, 0)
        self.assertFalse(resident.hostile_toward(self.player))
        self.assertIsInstance(press(targeter, KeySym.ESCAPE), MainGameEventHandler)
        targeter = press(handler, KeySym.A)
        assert isinstance(targeter, AttackTargetingHandler)
        press(targeter, KeySym.RIGHT)
        hp = resident.fighter.hp
        self.assertIsInstance(press(targeter, KeySym.RETURN), MainGameEventHandler)
        self.assertEqual(self.engine.time, 100)
        self.assertLess(resident.fighter.hp, hp)
        self.assertTrue(resident.hostile_toward(self.player))
        targeter = press(handler, KeySym.A)
        assert isinstance(targeter, AttackTargetingHandler)
        self.assertEqual(self.engine.mouse_location, (3, 3))

    def test_zero_damage_provokes_once_and_noncombatant_permits_rest(self) -> None:
        resident = self.resident((3, 3))
        resident.fighter.base_defense = 99
        resident.next_ready = 1000
        hp = resident.fighter.hp
        handler = MainGameEventHandler(self.engine)
        press(handler, KeySym.RIGHT, Modifier.CTRL)
        self.assertEqual(resident.fighter.hp, hp)
        self.assertTrue(resident.hostile_toward(self.player))
        self.assertEqual(resident.next_ready, 1000)
        self.assertEqual(self.engine.time, 100)
        press(handler, KeySym.RIGHT)
        self.assertEqual((self.player.x, self.player.y), (2, 3))
        self.assertEqual(self.engine.time, 200)
        self.assertEqual(sum("turns hostile!" in m.plain_text for m in self.engine.message_log.messages), 1)
        self.assertFalse(self.engine.visible_threat())
        self.assertIsInstance(press(handler, KeySym.PERIOD, Modifier.SHIFT), RestingEventHandler)
        self.assertEqual(self.engine.time, 200)

    def test_multiple_aggressors_idempotence_and_environmental_damage(self) -> None:
        victim = self.resident((6, 3))
        victim.combat = RangedCombat()
        first = self.resident((5, 3))
        second = self.resident((7, 3))
        victim.fighter.take_damage(1)
        victim.fighter.take_damage(1, attacker=victim)
        victim.fighter.take_damage(0, attacker=first)
        self.assertFalse(victim.hostile_actors)
        self.assertFalse(victim.hostile_toward(victim))
        victim.fighter.take_damage(1, attacker=first)
        self.assertTrue(victim.hostile_toward(first))
        victim.combat.set_target(first)
        victim.combat.path = [(5, 3)]
        victim.combat.readybow = 0
        victim.fighter.take_damage(1, attacker=second)
        victim.fighter.take_damage(1, attacker=first)
        self.assertEqual(victim.hostile_actors, (first, second))
        self.assertIs(victim.combat.target, first)
        self.assertEqual(victim.combat.path, [(5, 3)])
        self.assertEqual(victim.combat.readybow, 0)
        self.assertEqual(victim.next_ready, 0)
        self.assertEqual(self.engine.player.level.current_xp, 0)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "aggressors.sav"
            self.engine.save_as(path)
            resumed = load_game(path)
        loaded = resumed.game_map.get_actor_at_location(6, 3)
        assert loaded is not None and loaded.combat is not None
        loaded_first = resumed.game_map.get_actor_at_location(5, 3)
        loaded_second = resumed.game_map.get_actor_at_location(7, 3)
        assert loaded_first and loaded_second
        self.assertEqual(loaded.hostile_actors, (loaded_first, loaded_second))
        self.assertIs(loaded.combat.target, loaded_first)
        loaded.clear_hostility_toward(loaded_first)
        self.assertFalse(loaded.hostile_toward(loaded_first))
        self.assertTrue(loaded.hostile_toward(loaded_second))

    def test_hostility_outlasts_lost_sight_and_ordinary_activity(self) -> None:
        archer = self.resident((6, 3))
        archer.combat = RangedCombat()
        ai = archer.household_controller
        assert ai is not None
        ai.levels.update({need: 0 for need in ai.levels})
        ai.levels[Need.HUNGER] = NEED_SCALE
        self.player.place(5, 3)
        self.engine.update_fov()
        self.assertTrue(self.engine.perform_player_action(MeleeAction(self.player, 1, 0)))
        self.assertIs(archer.combat.target, self.player)
        self.assertEqual(ai.mode, "fighting")
        # Move the player behind an opaque barrier in this small test floor.
        self.floor.transparent[8, :] = False
        self.player.place(10, 3)
        self.engine.update_fov()
        self.assertFalse(self.floor.visible[6, 3])
        self.assertTrue(self.engine.perform_player_action(WaitAction(self.player)))
        self.assertIsNone(archer.combat.target)
        self.assertTrue(archer.hostile_toward(self.player))
        self.assertEqual(ai.mode, "eating")
        self.player.place(5, 3)
        self.engine.update_fov()
        for _ in range(10):
            if archer.combat.target is not None:
                break
            self.assertTrue(self.engine.perform_player_action(WaitAction(self.player)))
        self.assertIs(archer.combat.target, self.player)
        self.assertEqual(ai.mode, "fighting")

    def test_fireball_provokes_survivors_and_awards_kills(self) -> None:
        bystander = self.resident((3, 4))
        bystander.fighter.max_hp = 30
        bystander.fighter.hp = 30
        bystander.next_ready = 200
        rat = entity_factories.rat.spawn(self.floor, 4, 3)
        scroll = deepcopy(entity_factories.fireball_scroll)
        self.assertTrue(self.player.inventory.add(scroll))
        self.assertTrue(self.engine.perform_player_action(ItemAction(self.player, scroll, (3, 3))))
        self.assertEqual(bystander.fighter.hp, 18)
        self.assertTrue(bystander.hostile_toward(self.player))
        self.assertEqual(self.player.fighter.hp, 18)
        self.assertFalse(self.player.hostile_toward(self.player))
        self.assertFalse(rat.is_alive)
        self.assertEqual(self.player.level.current_xp, rat.level.xp_given)

    def test_old_archery_pickle_name_and_single_aggressor_migrate(self) -> None:
        archer = self.resident((6, 3))
        attacker = self.resident((5, 3))
        archer.combat = RangedCombat()
        archer.combat.readybow = 0
        archer.combat.set_target(attacker)
        vars(archer).pop("hostile_actors")
        vars(archer)["explicit_hostility"] = attacker
        with TemporaryDirectory() as directory:
            path = Path(directory) / "c31.sav"
            # Write the actual name used in C3.1 snapshots.
            old_name = RangedCombat.__qualname__
            try:
                RangedCombat.__qualname__ = "ArcheryCombat"
                self.engine.save_as(path)
            finally:
                RangedCombat.__qualname__ = old_name
            restored = load_game(path)
        loaded = restored.game_map.get_actor_at_location(6, 3)
        loaded_attacker = restored.game_map.get_actor_at_location(5, 3)
        assert loaded is not None and loaded_attacker is not None
        assert isinstance(loaded.combat, RangedCombat)
        self.assertEqual(loaded.combat.readybow, 0)
        self.assertIs(loaded.combat.target, loaded_attacker)
        self.assertTrue(loaded.hostile_toward(loaded_attacker))

    def test_confused_creature_provokes_a_nonplayer_attempt_without_leaking_messages(self) -> None:
        from components.ai import ConfusedEnemy
        attacker = self.resident((5, 4))
        victim = self.resident((6, 4))
        self.floor.visible[:] = False
        attacker.ai = ConfusedEnemy(attacker, Passive(attacker), 1)
        self.engine.rng = np.random.default_rng(12)  # East into the victim.
        attacker.ai.execute()
        self.assertTrue(victim.hostile_toward(attacker))
        self.assertFalse(victim.hostile_toward(self.player))
        self.assertEqual(self.engine.player.level.current_xp, 0)
        self.assertFalse(self.engine.message_log.messages)


class DeliberateDemoTests(TestCase):
    def test_real_demo_both_ordinary_attack_controls(self) -> None:
        for targeting in (False, True):
            with self.subTest(targeting=targeting):
                engine = new_game(seed=42, hostility_demo=8)
                archer = engine.hostility_demo_archer
                assert archer is not None and isinstance(archer.ai, HouseholdAI)
                ai = archer.ai
                handler: BaseEventHandler = MainGameEventHandler(engine)
                for key in (KeySym.PERIOD, KeySym.PERIOD, *([KeySym.LEFT]*5),
                            KeySym.END, KeySym.DOWN, KeySym.DOWN):
                    handler = press(handler, key)
                self.assertEqual((engine.player.x, engine.player.y), (21, 8))
                self.assertEqual(ai.position, (22, 8))
                self.assertEqual(ai.mode, "eating")
                self.assertFalse(archer.hostile_toward(engine.player))
                readiness = archer.next_ready
                if targeting:
                    handler = press(handler, KeySym.A)
                    self.assertIsInstance(handler, AttackTargetingHandler)
                    self.assertEqual(engine.time, 1000)
                    handler = press(handler, KeySym.RIGHT)
                    handler = press(handler, KeySym.RETURN)
                else:
                    handler = press(handler, KeySym.RIGHT, Modifier.CTRL)
                self.assertEqual(engine.time, 1100)
                self.assertTrue(archer.hostile_toward(engine.player))
                self.assertEqual(archer.fighter.hp, 6)
                self.assertEqual(ai.mode, "fighting")
                self.assertEqual(archer.next_ready, readiness + 100)
                self.assertIs(archer.ai, ai)
                self.assertIsNone(ai.goal)
                if targeting:
                    # The adjoining room breaks sight. Return without another attack.
                    assert archer.combat is not None
                    for key in (*([KeySym.PAGEDOWN]*6), KeySym.RIGHT, KeySym.RIGHT):
                        handler = press(handler, key)
                    self.assertEqual((engine.player.x, engine.player.y), (29, 14))
                    self.assertIsNone(archer.combat.target)
                    self.assertTrue(archer.hostile_toward(engine.player))
                    self.assertNotEqual(ai.mode, "fighting")
                    for key in (KeySym.PAGEDOWN, KeySym.DOWN, KeySym.HOME, KeySym.HOME):
                        handler = press(handler, key)
                    self.assertIs(archer.combat.target, engine.player)
                    self.assertEqual(ai.mode, "fighting")
                else:
                    press(handler, KeySym.RIGHT)
                    self.assertEqual(archer.fighter.hp, 2)
                    self.assertEqual(engine.time, 1200)
                    self.assertEqual((engine.player.x, engine.player.y), (21, 8))
