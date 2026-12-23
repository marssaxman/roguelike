"""Directional attitudes, combat overrides, and independent creature perception."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from actions import BumpAction, ItemAction, WaitAction
from components.ai import ConfusedEnemy, HostileArcher, Passive
from components.combat import RangedCombat, MeleeCombat
from engine import Engine
from entity import Actor, CreatureKind
import entity_factories
from furnishing import FurnishedRoom, Kind, Placement, Site, SizedOffering
from furniture_movement import LEAVE_FURNITURE_TICKS
from game_map import GameMap
from household.ai import HouseholdAI
from household.casting import CAST, HOUSE_CAT
from household.environment import Environment, Opportunity
from household.hostility_demo import toggle_archer
from household.motivation import Activity, Capability, CAT, CAT_PERSONALITY, HUMANOID, NEED_SCALE, Need, PROFILES
from household.population import create_resident
from maze.basemap import BaseMap, Tile
from perception import can_see
from savegame import load_game
from setup_game import new_game


class HostilityTests(TestCase):
    def setUp(self) -> None:
        self.engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        self.player = self.engine.player
        self.chair = Placement(SizedOffering(1, Kind.CHAIR), Site(1, (6, 3), (6, 3)))
        room = FurnishedRoom(1, (0.,)*8, 42, (self.chair,), (), None)
        self.floor = GameMap(self.engine, BaseMap(np.full((14, 9), Tile.FLOOR, dtype=object), [], []),
                             furnished_rooms={1: room})
        self.engine.game_map = self.floor
        self.player.place(2, 3, self.floor)
        self.engine.update_fov()
        self.floor.household_environment = Environment(
            (Opportunity(Activity.EAT, Capability.DINE, (6, 3), 1., self.chair, self.chair),
             Opportunity(Activity.REST, Capability.REST, (6, 3), .7, self.chair, self.chair)),
            {(x, y): 1 for x in range(14) for y in range(9)}, {1: ((8, 4),)})

    def resident(self, position: tuple[int, int], *, cat: bool = False) -> Actor:
        appearance = HOUSE_CAT if cat else CAST[0]
        return create_resident(self.floor, position, appearance.roles[0], appearance,
                               CAT if cat else HUMANOID, CAT_PERSONALITY if cat else PROFILES[0],
                               np.random.default_rng(12))

    def wait(self, count: int = 1) -> None:
        for _ in range(count):
            self.assertTrue(self.engine.perform_player_action(WaitAction(self.player)))

    def test_directional_disposition_and_neutral_combat_capability(self) -> None:
        archer = self.resident((3, 3))
        archer.combat = RangedCombat()
        self.assertFalse(archer.hostile_toward(self.player))
        self.assertIsNone(archer.combat.target)
        self.assertFalse(self.engine.visible_threat())
        self.assertTrue(self.engine.perform_player_action(BumpAction(self.player, 1, 0)))
        self.assertEqual((self.player.x, self.player.y), (3, 3))
        archer.place(4, 3)
        clock = self.engine.time, archer.next_ready
        archer.become_hostile_toward(self.player)
        self.assertEqual((self.engine.time, archer.next_ready), clock)
        self.assertTrue(archer.hostile_toward(self.player))
        self.assertFalse(self.player.hostile_toward(archer))
        self.assertIsNone(archer.combat.target)
        self.assertTrue(self.engine.visible_threat())
        hp = archer.fighter.hp
        self.assertTrue(self.engine.perform_player_action(BumpAction(self.player, 1, 0)))
        self.assertLess(archer.fighter.hp, hp)
        for _ in range(4):
            if archer.combat.target is not None:
                break
            self.wait()
        self.assertIs(archer.combat.target, self.player)
        archer.clear_hostility_toward(self.player)
        self.assertIsNone(archer.combat.target)
        self.assertFalse(self.engine.visible_threat())

    def test_lunch_interrupts_at_readiness_and_resumes_after_shooting(self) -> None:
        archer = self.resident((6, 3))
        archer.combat = RangedCombat()
        ai = archer.household_controller
        assert ai is not None
        ai.levels.update({need: 0 for need in ai.levels})
        ai.levels[Need.HUNGER] = NEED_SCALE
        personality, appetites = ai.personality, ai.appetites.copy()
        self.wait()
        self.assertEqual(ai.mode, "eating")
        ai.sync()
        initial_hunger = ai.levels[Need.HUNGER]
        meal_rate = ai.pending_rates[Need.HUNGER]
        remaining = archer.next_ready - self.engine.time
        clock = self.engine.time, archer.next_ready
        archer.become_hostile_toward(self.player)
        self.assertEqual((self.engine.time, archer.next_ready), clock)
        self.wait(remaining // 100)
        self.assertEqual(ai.mode, "eating")
        self.wait()
        ai.sync()
        self.assertEqual(ai.mode, "fighting")
        self.assertIsNone(ai.goal)
        self.assertFalse(ai.path)
        self.assertEqual(ai.activity_remaining, 0)
        growth = appetites[Need.HUNGER].growth
        self.assertEqual(ai.levels[Need.HUNGER], initial_hunger + meal_rate * remaining + growth * 100)
        self.assertEqual(ai.pending_rates[Need.HUNGER], growth)
        self.assertIs(archer.combat.target, self.player)
        before = self.player.fighter.hp
        self.wait()
        self.assertEqual(self.player.fighter.hp, before - 4)
        self.assertIs(archer.ai, ai)
        self.assertEqual(ai.personality, personality)
        self.assertEqual(ai.appetites, appetites)
        self.assertIn(1, ai.last_visits)
        archer.clear_hostility_toward(self.player)
        self.assertIsNone(archer.combat.target)
        self.wait()
        self.assertEqual(ai.mode, "eating")
        self.assertEqual(ai.position, (6, 3))

    def test_combat_leaves_chair_using_physical_recovery(self) -> None:
        archer = self.resident((6, 3))
        archer.combat = MeleeCombat()
        ai = archer.household_controller
        assert ai is not None
        archer.become_hostile_toward(self.player)
        self.wait()
        self.assertNotEqual(ai.position, (6, 3))
        self.assertEqual(archer.next_ready, LEAVE_FURNITURE_TICKS)
        self.assertEqual(ai.mode, "fighting")
        self.assertEqual(ai.pending_ticks, LEAVE_FURNITURE_TICKS)

    def test_scrolls_select_incoming_hostility(self) -> None:
        archer = self.resident((4, 3))
        archer.combat = RangedCombat()
        automatic = deepcopy(entity_factories.Death_Scroll)
        self.assertTrue(self.player.inventory.add(automatic))
        self.assertFalse(self.engine.perform_player_action(ItemAction(self.player, automatic, (4, 3))))
        self.assertIn(automatic, self.player.inventory.items)
        scroll = deepcopy(entity_factories.confusion_scroll)
        self.assertTrue(self.player.inventory.add(scroll))
        ordinary = archer.ai
        self.assertFalse(self.engine.perform_player_action(ItemAction(self.player, scroll, (2, 3))))
        self.assertEqual(self.engine.time, 0)
        self.assertTrue(self.engine.perform_player_action(ItemAction(self.player, scroll, (4, 3))))
        assert isinstance(archer.ai, ConfusedEnemy)
        self.assertIs(archer.ai.previous_ai, ordinary)
        self.assertIsInstance(archer.combat, RangedCombat)
        self.assertTrue(archer.hostile_toward(self.player))
        self.wait(10)
        self.assertIs(archer.ai, ordinary)
        self.assertTrue(archer.hostile_toward(self.player))

    def test_confusion_overrides_combat_and_preserves_household(self) -> None:
        archer = self.resident((6, 3))
        archer.combat = RangedCombat()
        ai = archer.household_controller
        assert ai is not None
        archer.become_hostile_toward(self.player)
        self.wait()
        self.assertIs(archer.combat.target, self.player)
        age = ai.age
        archer.ai = ConfusedEnemy(archer, ai, 1)
        self.wait(2)
        self.assertIs(archer.ai, ai)
        self.assertGreater(ai.age, age)
        self.assertIs(archer.combat.target, self.player)
        self.wait()
        self.assertEqual(ai.mode, "fighting")

    def test_nonplayer_target_perception_and_cat_hunting(self) -> None:
        tiles = np.full((14, 9), Tile.FLOOR, dtype=object)
        tiles[3, :] = Tile.WALL
        self.floor = GameMap(self.engine, BaseMap(tiles, [], []))
        self.engine.activate_floor(self.floor)
        self.player.place(1, 3, self.floor)
        self.engine.update_fov()
        cat = self.resident((5, 4), cat=True)
        rat = entity_factories.rat.spawn(self.floor, 9, 4)
        armored = entity_factories.armored_rat.spawn(self.floor, 5, 2)
        self.assertTrue(cat.hostile_toward(rat))
        self.assertFalse(cat.hostile_toward(armored))
        self.assertFalse(cat.hostile_toward(self.player))
        self.assertFalse(rat.hostile_toward(cat))
        self.assertIs(cat.creature_kind, CreatureKind.CAT)
        self.assertIsNone(cat.combat)  # Ordinary population does not hunt.
        self.assertFalse(self.floor.visible[cat.x, cat.y])
        self.assertTrue(can_see(cat, rat))
        self.assertFalse(can_see(cat, self.player))
        cat.combat = MeleeCombat()
        cat.fighter.base_power = 3
        xp = self.player.level.current_xp
        self.wait()
        self.assertIs(cat.combat.target, rat)
        self.assertNotEqual((cat.x, cat.y), (5, 4))
        self.wait(10)
        self.assertFalse(rat.is_alive)
        self.assertTrue(rat.hostile_toward(cat))
        self.assertTrue(armored.is_alive)
        self.assertIsNone(cat.combat.target)
        self.assertEqual(self.player.level.current_xp, xp)
        self.assertFalse(any("attacks" in m.plain_text or "turns hostile" in m.plain_text
                             for m in self.engine.message_log.messages))
        household = cat.household_controller
        assert household is not None
        self.assertNotEqual(household.mode, "fighting")

    def test_explicit_nonplayer_target_lost_sight_removed_or_off_floor(self) -> None:
        # An interior wall blocks the target on the far side, but an opening
        # below it allows ordinary pathfinding.
        tiles = np.full((14, 9), Tile.FLOOR, dtype=object)
        tiles[8, :6] = Tile.WALL
        self.floor = GameMap(self.engine, BaseMap(tiles, [], []))
        self.engine.activate_floor(self.floor)
        self.player.place(2, 1, self.floor)
        self.engine.update_fov()
        attacker = self.resident((5, 3))
        target = self.resident((7, 3))
        attacker.combat = MeleeCombat()
        attacker.become_hostile_toward(target)
        self.assertFalse(attacker.hostile_toward(self.player))
        self.assertFalse(target.hostile_toward(attacker))
        target.ai = Passive(target)
        self.wait()
        self.assertIs(attacker.combat.target, target)
        actual_sighting = attacker.combat.last_seen
        remaining_route = attacker.combat.path.copy()
        target.place(10, 3)
        self.assertFalse(can_see(attacker, target))
        self.wait()
        if remaining_route:
            self.assertEqual((attacker.x, attacker.y), remaining_route[0])
            self.assertEqual(attacker.combat.last_seen, actual_sighting)
        else:
            self.assertIsNone(attacker.combat.target)
        self.assertNotEqual(attacker.combat.last_seen, (10, 3))
        other_floor = GameMap(self.engine, BaseMap(np.full((14, 9), Tile.FLOOR, dtype=object), [], []))
        target.place(7, 3, other_floor)
        self.wait()
        self.assertIsNone(attacker.combat.target)
        self.assertTrue(attacker.hostile_toward(target))
        target.place(7, 3, self.floor)
        self.wait()
        self.floor.entities.remove(target)
        self.wait()
        self.assertIsNone(attacker.combat.target)
        attacker.clear_hostility_toward(target)
        self.assertFalse(attacker.hostile_toward(target))

    def test_player_kills_still_award_experience(self) -> None:
        rat = entity_factories.rat.spawn(self.floor, 3, 3)
        rat.combat = None
        hp = rat.fighter.hp
        self.player.fighter.base_power = hp
        self.assertTrue(self.engine.perform_player_action(BumpAction(self.player, 1, 0)))
        self.assertFalse(rat.is_alive)
        self.assertEqual(self.player.level.current_xp, rat.level.xp_given)

    def test_legacy_archer_under_confusion_restores_combat_state(self) -> None:
        archer = entity_factories.archer.spawn(self.floor, 7, 3)
        legacy = HostileArcher(archer)
        legacy.readybow = 0
        legacy.path = [(6, 3), (5, 3)]
        archer.ai = ConfusedEnemy(archer, legacy, 2)
        for key in ("combat", "hostile_actors", "hostile_to_player", "creature_kind", "hostile_kind"):
            vars(archer).pop(key, None)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.sav"
            self.engine.save_as(path)
            restored = load_game(path)
        loaded = restored.game_map.get_actor_at_location(7, 3)
        assert loaded is not None and isinstance(loaded.ai, ConfusedEnemy)
        self.assertIsInstance(loaded.ai.previous_ai, Passive)
        self.assertNotIsInstance(loaded.ai.previous_ai, HostileArcher)
        assert isinstance(loaded.combat, RangedCombat)
        self.assertEqual(loaded.combat.readybow, 0)
        self.assertEqual(loaded.combat.path, [(6, 3), (5, 3)])
        self.assertIs(loaded.combat.target, restored.player)
        self.assertTrue(loaded.hostile_toward(restored.player))


class DemonstrationTests(TestCase):
    def test_lunch_shot_save_and_resume_on_real_generated_floor(self) -> None:
        engine = new_game(seed=42, hostility_demo=8)
        archer = engine.hostility_demo_archer
        assert archer is not None and isinstance(archer.ai, HouseholdAI)
        ai = archer.ai
        for _ in range(2):
            self.assertTrue(engine.perform_player_action(WaitAction(engine.player)))
        self.assertEqual(ai.mode, "eating")
        self.assertFalse(archer.hostile_toward(engine.player))
        self.assertIsNotNone(engine.game_map.furniture_at.get(ai.position))
        clock = engine.time
        toggle_archer(engine)
        self.assertEqual(engine.time, clock)
        for _ in range(4):
            self.assertTrue(engine.perform_player_action(WaitAction(engine.player)))
        self.assertEqual(engine.player.fighter.hp, 26)
        self.assertEqual(ai.mode, "fighting")
        assert archer.combat is not None
        self.assertIs(archer.combat.target, engine.player)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "engagement.sav"
            engine.save_as(path)
            loaded = load_game(path)
        restored = loaded.hostility_demo_archer
        assert restored is not None and isinstance(restored.ai, HouseholdAI) and restored.combat is not None
        self.assertIs(restored.combat.target, loaded.player)
        self.assertEqual(restored.combat.last_seen, archer.combat.last_seen)
        self.assertEqual(restored.next_ready, archer.next_ready)
        self.assertEqual(restored.ai.levels, ai.levels)
        # Suspending the engaged floor and returning preserves relative readiness.
        before_age = restored.ai.age
        before_delay = restored.next_ready - loaded.time
        loaded.game_world.go_to_prev_level()
        self.assertTrue(loaded.perform_player_action(WaitAction(loaded.player)))
        loaded.game_world.go_to_next_level()
        loaded.update_fov()
        self.assertEqual(restored.ai.age, before_age)
        self.assertEqual(restored.next_ready - loaded.time, before_delay)
        self.assertIs(restored.combat.target, loaded.player)
        for run in (engine, loaded):
            toggle_archer(run)
            self.assertTrue(run.perform_player_action(WaitAction(run.player)))
            resident = run.hostility_demo_archer
            assert resident is not None and isinstance(resident.ai, HouseholdAI)
            self.assertEqual(resident.ai.mode, "eating")
            self.assertEqual(resident.ai.position, (22, 8))
            self.assertFalse(resident.hostile_toward(run.player))
