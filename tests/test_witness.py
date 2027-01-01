"""Local aggression reports, warnings, guard duty and ordinary investigation."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from actions import BumpAction, ItemAction, MeleeAction, WaitAction
from components.combat import RangedCombat
from engine import Engine
from entity import Actor
import entity_factories
from exceptions import Impossible
from furnishing import FurnishedRoom, Kind, Placement, Site, SizedOffering
from game_map import GameMap
from graphics import AlarmEffect
from household.alarm import ALARM_TICKS, Alarm, WarnAction, hearing_cells, learn, useful, warning_action
from household.casting import CAST, HOUSE_CAT
from household.environment import Environment, Opportunity
from household.motivation import Activity, Capability, CAT, HUMANOID, NEED_SCALE, Need
from household.population import create_resident
from household.security import configure_guard
from maze.basemap import BaseMap, Builder, Tile
from perception import can_see
from savegame import load_game


class WitnessTests(TestCase):
    def setUp(self) -> None:
        self.engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        self.player = self.engine.player
        builder = Builder((19, 11))
        for x in range(19):
            for y in range(11):
                if x == 8 and y < 8:
                    builder.place_pillar(x, y)
                else:
                    builder.place_floor(x, y, 1)
        base = builder.build()
        base.entry = (1, 1)
        station = Placement(SizedOffering(1, Kind.GUARD_STATION), Site(1, (14, 3), (13, 3)))
        room = FurnishedRoom(1, (0.,)*8, .5, 42, (station,), (), None)
        self.floor = GameMap(self.engine, base, furnished_rooms={1: room})
        self.engine.activate_floor(self.floor)
        self.player.place(2, 3, self.floor)
        self.engine.update_fov()
        self.floor.household_environment = Environment(
            (Opportunity(Activity.WATCH, Capability.WATCH, (13, 3), 1., station),
             Opportunity(Activity.SEEK, Capability.SEEK, (13, 4), 1., station),
             Opportunity(Activity.SEEK, Capability.SEEK, (12, 3), 1., station),
             Opportunity(Activity.EAT, Capability.DINE, (11, 4))),
            {(x, y): 1 for x in range(19) for y in range(11)}, {1: ((5, 4),)})

    def resident(self, position: tuple[int, int]) -> Actor:
        appearance = CAST[0]
        return create_resident(self.floor, position, appearance.roles[0], appearance,
                               HUMANOID, HUMANOID.sample(np.random.default_rng(11)), np.random.default_rng(12))

    def guard(self, position: tuple[int, int]) -> Actor:
        actor = entity_factories.archer.spawn(self.floor, *position)
        configure_guard(actor, np.random.default_rng(11), np.random.default_rng(12))
        return actor

    def wait(self, count: int = 1) -> None:
        for _ in range(count):
            self.assertTrue(self.engine.perform_player_action(WaitAction(self.player)))

    def test_creature_capabilities(self) -> None:
        for prototype, protected, reports, security in (
            (entity_factories.player, False, False, False),
            (entity_factories.silly, False, False, False),
            (entity_factories.orc, True, True, False),
            (entity_factories.wizard, True, True, False),
            (entity_factories.troll, True, False, False),
            (entity_factories.giant, True, False, False),
            (entity_factories.guard, True, True, True),
            (entity_factories.soldier, True, True, True),
            (entity_factories.archer, True, True, True),
            (entity_factories.rat, False, False, False),
            (entity_factories.armored_rat, False, False, False),
        ):
            with self.subTest(creature=prototype.name):
                self.assertEqual((prototype.protected, prototype.can_report, prototype.security),
                                 (protected, reports, security))

    def test_retaliation_against_orc_alarms_visible_witnesses_once(self) -> None:
        orc = entity_factories.orc.spawn(self.floor, 3, 3)
        witness = self.resident((4, 4))
        hidden = self.resident((10, 3))
        self.assertTrue(orc.hostile_toward(self.player))
        MeleeAction(orc, -1, 0).execute()
        self.assertIsNone(witness.alarm)
        self.assertFalse(witness.hostile_toward(orc))
        self.assertFalse(self.floor.alarm_effects)
        with patch("game_map.time.monotonic", return_value=10.) as clock:
            BumpAction(self.player, 1, 0).execute()
            self.assertTrue(witness.hostile_toward(self.player))
            self.assertIsNotNone(witness.alarm)
            self.assertIsNotNone(orc.alarm)
            self.assertIsNone(hidden.alarm)
            self.assertEqual(self.floor.alarm_effects, {(witness, AlarmEffect.REACTION): 10.})
            self.engine.time = 100
            clock.return_value = 10.2
            BumpAction(self.player, 1, 0).execute()
            self.assertEqual(witness.alarm, Alarm(self.player, (2, 3), 100, 100 + ALARM_TICKS))
            self.assertEqual(self.floor.alarm_effects[witness, AlarmEffect.REACTION], 10.)
            self.assertNotIn((orc, AlarmEffect.REACTION), self.floor.alarm_effects)

    def test_lethal_orc_attack_and_wizard_warning(self) -> None:
        victim = entity_factories.orc.spawn(self.floor, 3, 3)
        wizard = entity_factories.wizard.spawn(self.floor, 6, 3)
        witness = self.resident((4, 4))
        listener = self.resident((9, 8))
        self.player.fighter.base_power = 20
        MeleeAction(self.player, 1, 0).execute()
        self.assertFalse(victim.is_alive)
        self.assertIsNone(victim.alarm)
        self.assertIsNotNone(witness.alarm)
        self.assertIs(wizard.alarm, witness.alarm)
        self.assertIsNone(listener.alarm)
        self.assertIn((witness, AlarmEffect.REACTION), self.floor.alarm_effects)
        self.assertNotIn((victim, AlarmEffect.REACTION), self.floor.alarm_effects)
        action = warning_action(wizard)
        assert action is not None
        action.execute()
        self.assertIs(listener.alarm, wizard.alarm)
        self.assertIn((wizard, AlarmEffect.WARNING), self.floor.alarm_effects)

    def test_protected_troll_cannot_report_its_own_attack(self) -> None:
        troll = entity_factories.troll.spawn(self.floor, 3, 3)
        witness = self.resident((4, 4))
        MeleeAction(self.player, 1, 0).execute()
        self.assertIsNone(troll.alarm)
        self.assertIsNotNone(witness.alarm)
        self.assertTrue(witness.hostile_toward(self.player))
        self.assertNotIn((troll, AlarmEffect.REACTION), self.floor.alarm_effects)

    def test_lethal_attack_witnessed_without_player_visibility(self) -> None:
        victim = self.resident((3, 3))
        witness = self.resident((4, 4))
        guard = self.guard((12, 3))
        self.player.fighter.base_power = 20
        # Keep only the target visible to the player. The witness's own sight
        # still includes the incident, while intervening terrain hides it from the guard.
        self.floor.visible[:] = False
        self.floor.visible[3, 3] = True
        self.assertEqual(MeleeAction(self.player, 1, 0).execute(), 100)
        self.assertFalse(victim.is_alive)
        self.assertTrue(witness.hostile_toward(self.player))
        self.assertEqual(witness.alarm, Alarm(self.player, (2, 3), 0, ALARM_TICKS))
        self.assertIsNone(guard.alarm)
        self.assertFalse(guard.hostile_toward(self.player))
        self.assertIsNone(victim.alarm)
        self.assertFalse(self.floor.alarm_effects)
        self.floor.visible[:] = True
        self.assertFalse(self.floor.alarm_effects)

    def test_reaction_only_on_transition_to_active_alarm(self) -> None:
        actor = self.resident((3, 3))
        key = actor, AlarmEffect.REACTION
        report = Alarm(self.player, (2, 3), 0, ALARM_TICKS)
        with patch("game_map.time.monotonic", return_value=10.) as clock:
            learn(actor, report)
            self.assertEqual(self.floor.alarm_effects, {key: 10.})
            clock.return_value = 10.1
            learn(actor, report)
            self.engine.time = 100
            newer = Alarm(self.player, (2, 4), 100, ALARM_TICKS + 100)
            learn(actor, newer)
            learn(actor, report)
            self.assertEqual(actor.alarm, newer)
            self.assertEqual(self.floor.alarm_effects, {key: 10.})
            self.floor.prune_alarm_effects(10.37)
            self.assertFalse(self.floor.alarm_effects)
            self.engine.time = newer.expires_at
            clock.return_value = 20.
            victim = entity_factories.orc.spawn(self.floor, 2, 4)
            MeleeAction(self.player, 0, 1).execute()
            self.assertIsNotNone(victim.alarm)
            self.assertEqual(self.floor.alarm_effects, {key: 20.})
            self.assertTrue(self.floor.combat_effects)

    def test_warning_and_reactions_coexist_only_on_successful_delivery(self) -> None:
        speaker = self.resident((3, 3))
        listeners = [self.resident((4, 3)), self.resident((5, 3))]
        report = Alarm(self.player, (2, 3), 0, ALARM_TICKS)
        with patch("game_map.time.monotonic", return_value=5.) as clock:
            learn(speaker, report)
            action = warning_action(speaker)
            assert action is not None
            self.assertEqual(set(self.floor.alarm_effects), {(speaker, AlarmEffect.REACTION)})
            self.assertEqual(action.execute(), 100)
            expected = {(a, AlarmEffect.REACTION) for a in [speaker, *listeners]}
            expected.add((speaker, AlarmEffect.WARNING))
            self.assertEqual(set(self.floor.alarm_effects), expected)
            self.floor.prune_alarm_effects(5.4)
            self.assertEqual(set(self.floor.alarm_effects), {(speaker, AlarmEffect.WARNING)})
            clock.return_value = 5.45
            with self.assertRaises(Impossible):
                action.execute()
            self.assertEqual(self.floor.alarm_effects, {(speaker, AlarmEffect.WARNING): 5.})
            self.floor.prune_alarm_effects(5.53)
            self.assertFalse(self.floor.alarm_effects)

    def test_effects_end_on_sight_loss_death_removal_and_floor_change(self) -> None:
        actor = self.resident((3, 3))
        report = Alarm(self.player, (2, 3), 0, ALARM_TICKS)
        learn(actor, report)
        self.assertTrue(self.floor.alarm_effects)
        self.player.place(12, 3)
        self.engine.update_fov()
        self.player.place(2, 3)
        self.engine.update_fov()
        self.assertFalse(self.floor.alarm_effects)
        for cause in ("death", "removal", "transition"):
            with self.subTest(cause=cause):
                subject = self.resident((4, 3))
                learn(subject, report)
                self.assertTrue(self.floor.alarm_effects)
                if cause == "death":
                    subject.fighter.hp = 0
                elif cause == "removal":
                    self.floor.entities.remove(subject)
                else:
                    self.engine.activate_floor(GameMap(self.engine, self.floor.base_map))
                self.floor.prune_alarm_effects()
                self.assertFalse(self.floor.alarm_effects)

    def test_zero_damage_victim_alarm_and_invalid_attempt(self) -> None:
        victim = self.resident((3, 3))
        victim.fighter.base_defense = 99
        victim.next_ready = 500
        with self.assertRaises(Impossible):
            MeleeAction(self.player, 0, 1).execute()
        self.assertIsNone(victim.alarm)
        hp = victim.fighter.hp
        self.assertTrue(self.engine.perform_player_action(MeleeAction(self.player, 1, 0)))
        self.assertEqual(victim.fighter.hp, hp)
        self.assertEqual(victim.next_ready, 500)
        self.assertEqual(self.engine.time, 100)
        self.assertEqual(victim.alarm, Alarm(self.player, (2, 3), 0, ALARM_TICKS))
        self.assertTrue(victim.hostile_toward(self.player))
        self.assertTrue(self.engine.perform_player_action(MeleeAction(self.player, 1, 0)))
        self.assertEqual(victim.alarm, Alarm(self.player, (2, 3), 100, ALARM_TICKS+100))

    def test_vermin_unprotected_and_self_accusation_rejected(self) -> None:
        witness = self.resident((4, 4))
        self.player.fighter.base_power = 20
        for prototype in (entity_factories.rat, entity_factories.armored_rat):
            with self.subTest(creature=prototype.name):
                rat = prototype.spawn(self.floor, 3, 3)
                MeleeAction(self.player, 1, 0).execute()
                self.assertFalse(rat.is_alive)
                self.assertIsNone(witness.alarm)
                self.assertFalse(witness.hostile_toward(self.player))
                self.assertFalse(self.floor.alarm_effects)
        learn(witness, Alarm(witness, (4, 4), 0, ALARM_TICKS))
        self.assertIsNone(witness.alarm)

    def test_warning_around_corner_multiple_listeners_and_no_echo(self) -> None:
        speaker = self.resident((7, 7))
        left = self.resident((7, 5))
        right = self.guard((9, 7))
        distant = self.resident((12, 1))
        report = Alarm(self.player, (2, 3), 0, ALARM_TICKS)
        learn(speaker, report)
        self.assertIn((9, 7), hearing_cells(self.floor, (7, 7)))
        self.assertNotIn((9, 2), hearing_cells(self.floor, (7, 2)))
        self.engine.message_log.messages.clear()
        action = warning_action(speaker)
        assert isinstance(action, WarnAction)
        self.assertEqual(action.execute(), 100)
        self.assertIs(left.alarm, report)
        self.assertIs(right.alarm, report)
        self.assertIsNone(distant.alarm)
        self.assertFalse(self.engine.message_log.messages)
        self.assertFalse(useful(speaker, report))
        self.assertIsNone(warning_action(speaker))
        self.assertFalse(self.player.hostile_toward(self.player))
        self.assertTrue(right.hostile_toward(self.player))

    def test_audible_unseen_warning_does_not_identify_speaker(self) -> None:
        self.player.place(9, 7)
        self.engine.update_fov()
        speaker = self.resident((7, 7))
        listener = self.resident((6, 7))
        self.assertFalse(self.floor.player_sees(speaker))
        learn(speaker, Alarm(self.player, (9, 7), 0, ALARM_TICKS))
        action = warning_action(speaker)
        assert action is not None
        self.assertEqual(action.execute(), 100)
        self.assertEqual(self.engine.message_log.messages[-1].plain_text,
                         "You hear someone yelling for the guards.")
        self.assertIs(listener.alarm, speaker.alarm)
        self.assertFalse(self.floor.alarm_effects)

    def test_unseen_inaudible_warning_stays_hidden_on_later_sight(self) -> None:
        speaker = self.resident((12, 2))
        listener = self.resident((13, 2))
        learn(speaker, Alarm(self.player, (2, 3), 0, ALARM_TICKS))
        action = warning_action(speaker)
        assert action is not None
        action.execute()
        self.assertIs(listener.alarm, speaker.alarm)
        self.assertFalse(self.engine.message_log.messages)
        self.player.place(12, 3)
        self.engine.update_fov()
        self.assertTrue(self.floor.player_sees(speaker))
        self.assertFalse(self.floor.alarm_effects)

    def test_cat_protection_and_damaging_spell_incident(self) -> None:
        cat = create_resident(self.floor, (3, 3), HOUSE_CAT.roles[0], HOUSE_CAT,
                              CAT, CAT.sample(np.random.default_rng(11)), np.random.default_rng(12))
        witness = self.resident((4, 6))
        self.assertTrue(cat.protected)
        self.assertFalse(cat.can_report)
        scroll = deepcopy(entity_factories.fireball_scroll)
        self.assertTrue(self.player.inventory.add(scroll))
        ItemAction(self.player, scroll, (3, 3)).execute()
        self.assertFalse(cat.is_alive)
        self.assertIsNone(cat.alarm)
        self.assertTrue(witness.hostile_toward(self.player))
        self.assertIsNotNone(witness.alarm)

    def test_existing_hostile_guard_can_learn_report(self) -> None:
        guard = entity_factories.soldier.spawn(self.floor, 12, 3)
        self.assertTrue(guard.hostile_toward(self.player))
        self.assertFalse(can_see(guard, self.player))
        report = Alarm(self.player, (2, 3), 0, ALARM_TICKS)
        learn(guard, report)
        assert guard.combat is not None and guard.ai is not None
        self.assertIs(guard.alarm, report)
        self.assertIsNotNone(guard.combat.choose_action(guard.ai))
        self.assertIs(guard.combat.investigation, report)

    def test_report_keeps_original_times_and_newer_information(self) -> None:
        a = self.resident((3, 3))
        b = self.resident((4, 3))
        old = Alarm(self.player, (2, 3), 0, ALARM_TICKS)
        learn(a, old)
        self.engine.time = 1200
        newer = Alarm(self.player, (2, 4), 1200, ALARM_TICKS+1200)
        learn(b, newer)
        learn(b, old)
        self.assertIs(b.alarm, newer)
        learn(a, newer)
        learn(a, newer)
        self.assertIs(a.alarm, newer)
        self.engine.time = 4200
        self.assertEqual(newer.intensity(self.floor.local_time), .5)
        self.engine.time = 7200
        self.assertEqual(newer.intensity(self.floor.local_time), 0.)
        self.assertIsNone(warning_action(a))
        self.assertTrue(a.hostile_toward(self.player))

    def test_unattended_station_and_duty_compete_with_ordinary_needs(self) -> None:
        witness = self.resident((3, 3))
        ai = witness.household_controller
        assert ai is not None
        ai.levels.update({need: 0 for need in ai.levels})
        learn(witness, Alarm(self.player, (2, 3), 0, ALARM_TICKS))
        self.wait()
        self.assertEqual(ai.mode, "fleeing")
        self.assertFalse(ai.entity.security)
        for _ in range(12):
            if ai.mode == "running":
                break
            self.wait()
        self.assertEqual(ai.mode, "running")
        assert ai.goal is not None
        self.assertIs(ai.goal.activity, Activity.SEEK)
        self.wait(25)
        self.assertTrue(ai.position[0] > 8)
        guard = self.guard((13, 3))
        duty = guard.household_controller
        assert duty is not None
        duty.levels.update({need: 0 for need in duty.levels})
        duty.levels[Need.DUTY] = NEED_SCALE
        self.wait()
        self.assertEqual(duty.mode, "standing watch")
        duty.levels[Need.HUNGER] = NEED_SCALE
        self.wait(22)
        self.assertNotEqual(duty.position, (13, 3))
        self.assertIn(Need.DUTY, duty.levels)

    def test_no_station_and_unreachable_station_still_warn(self) -> None:
        a = self.resident((3, 3))
        b = self.resident((4, 3))
        self.floor.walkable[8, :] = False  # Station unreachable by ordinary routes.
        learn(a, Alarm(self.player, (2, 3), 0, ALARM_TICKS))
        self.wait()
        self.assertEqual(a.household_controller.mode if a.household_controller else None, "fleeing")
        self.assertIsNone(b.alarm)
        for _ in range(12):
            if b.alarm is not None:
                break
            self.wait()
        self.assertIsNotNone(b.alarm)
        ai = a.household_controller
        assert ai is not None
        self.assertTrue(ai.goal is None or ai.goal.activity is not Activity.SEEK)
        self.floor.household_environment = Environment((), {}, {})
        self.wait(65)
        self.assertTrue(a.hostile_toward(self.player))
        self.assertIsNone(warning_action(a))

    def test_report_investigation_uses_reported_position_and_does_not_restart(self) -> None:
        guard = self.guard((12, 3))
        assert isinstance(guard.combat, RangedCombat) and guard.ai is not None
        self.assertFalse(can_see(guard, self.player))
        report = Alarm(self.player, (3, 3), 0, ALARM_TICKS)
        learn(guard, report)
        self.player.place(2, 2)
        self.engine.update_fov()
        action = guard.combat.choose_action(guard.ai)
        self.assertIsNotNone(action)
        self.assertIs(guard.combat.investigation, report)
        self.assertIsNone(guard.combat.target)
        self.assertEqual(guard.combat.path[-1], (3, 3))
        # A completed search records the report and releases the path. The same
        # warning cannot restart it while the actual culprit remains invisible.
        guard.combat.path.clear()
        self.assertIsNone(guard.combat.choose_action(guard.ai))
        learn(guard, report)
        self.assertIsNone(guard.combat.choose_action(guard.ai))
        self.assertTrue(guard.hostile_toward(self.player))
        self.player.place(12, 2)
        self.engine.update_fov()
        self.assertIsNotNone(guard.combat.choose_action(guard.ai))
        self.assertIs(guard.combat.target, self.player)

    def test_alarm_clock_stops_during_floor_suspension_and_save(self) -> None:
        actor = self.resident((3, 3))
        actor.next_ready = 500
        learn(actor, Alarm(self.player, (2, 3), 0, ALARM_TICKS))
        other = GameMap(self.engine, BaseMap(np.full((4, 4), Tile.FLOOR, dtype=object), [], []))
        self.engine.activate_floor(other)
        self.player.place(1, 1, other)
        self.engine.update_fov()
        self.wait(20)
        self.engine.activate_floor(self.floor)
        self.player.place(2, 3, self.floor)
        self.engine.update_fov()
        self.assertEqual(self.floor.local_time, 0)
        self.assertEqual(actor.next_ready, 2500)
        assert actor.alarm is not None
        self.assertEqual(actor.alarm.intensity(self.floor.local_time), 1.)
        self.assertFalse(self.floor.alarm_effects)
        self.floor.show_alarm(actor, AlarmEffect.REACTION)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "alarm.sav"
            self.engine.save_as(path)
            loaded = load_game(path)
        restored = loaded.game_map.get_actor_at_location(3, 3)
        assert restored is not None and restored.alarm is not None
        self.assertIs(restored.alarm.culprit, loaded.player)
        self.assertEqual(loaded.game_map.local_time, 0)
        self.assertEqual(restored.next_ready, 2500)
        self.assertTrue(restored.hostile_toward(loaded.player))
        self.assertFalse(loaded.game_map.alarm_effects)


    def test_witness_carries_warning_to_guard_and_investigation_survives_save(self) -> None:
        self.player.fighter.base_power = 20
        victim = self.resident((3, 3))
        witness = self.resident((6, 7))
        guard = self.guard((10, 7))
        self.assertFalse(can_see(guard, self.player))
        self.assertTrue(self.engine.perform_player_action(MeleeAction(self.player, 1, 0)))
        self.assertFalse(victim.is_alive)
        self.assertIsNotNone(witness.alarm)
        self.assertIsNone(guard.alarm)
        self.assertNotEqual((witness.x, witness.y), (6, 7))

        for _ in range(10):
            if guard.alarm is not None:
                break
            self.wait()
        self.assertIs(guard.alarm, witness.alarm)
        self.assertIsNotNone(guard.alarm)
        self.assertTrue(guard.hostile_toward(self.player))
        assert guard.combat is not None and witness.household_controller is not None
        self.assertEqual(witness.household_controller.mode, "warning")
        self.assertIs(guard.combat.investigation, guard.alarm)
        self.assertIsNone(guard.combat.target)

        with TemporaryDirectory() as directory:
            path = Path(directory) / "investigation.sav"
            self.engine.save_as(path)
            loaded = load_game(path)
        restored = next(a for a in loaded.game_map.actors if a.security)
        assert restored.combat is not None and restored.alarm is not None
        self.assertIs(restored.alarm.culprit, loaded.player)
        self.assertIs(restored.combat.investigation, restored.alarm)
        self.assertEqual(restored.combat.path, guard.combat.path)
        for _ in range(15):
            if restored.combat.target is loaded.player:
                break
            self.assertTrue(loaded.perform_player_action(WaitAction(loaded.player)))
        self.assertIs(restored.combat.target, loaded.player)
