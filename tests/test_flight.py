"""Flight uses ordinary resident decisions, physical movement and the production clock."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
from numpy.typing import NDArray

from actions import MeleeAction, WaitAction
from doors import install_doors
from engine import Engine
import entity_factories
from furnishing import FurnishedRoom, Kind, Placement, Site, SizedOffering
from game_map import GameMap
from household.ai import HouseholdAI
from household.alarm import ALARM_TICKS, Alarm, learn
from household.casting import CAST, HOUSE_CAT
from household.environment import Environment, Opportunity
from household.motivation import Activity, Capability, CAT, GUARD, HUMANOID, NEED_SCALE, Need
from household.population import create_resident
from maze.basemap import BaseMap, Position, Tile
from perception import can_see
from savegame import load_game


class FlightTests(TestCase):
    def setUp(self) -> None:
        self.player = deepcopy(entity_factories.player)
        self.engine = Engine(self.player, np.random.default_rng(42))

    def scene(self, tiles: NDArray[np.object_], player: Position, chair: Position | None = None) -> GameMap:
        floor = GameMap(self.engine, BaseMap(tiles, [], []))
        if chair is not None:
            seat = Placement(SizedOffering(1, Kind.CHAIR), Site(1, chair, chair))
            floor.furnished_rooms = {1: FurnishedRoom(1, (0.,)*8, .5, 42, (seat,), (), None)}
            floor._derive_terrain_masks()
            floor.household_environment = Environment(
                (Opportunity(Activity.EAT, Capability.DINE, chair, seat=seat),), {}, {})
        install_doors(floor)
        self.engine.activate_floor(floor)
        self.player.place(*player, floor)
        self.engine.update_fov()
        return floor

    def resident(self, point: Position, *, cat: bool = False) -> HouseholdAI:
        kind = CAT if cat else HUMANOID
        appearance = HOUSE_CAT if cat else CAST[0]
        personality = replace(kind.sample(np.random.default_rng(42)), closes_doors=not cat)
        actor = create_resident(self.engine.game_map, point, appearance.roles[0], appearance,
                                kind, personality, np.random.default_rng(78))
        assert isinstance(actor.ai, HouseholdAI)
        actor.ai.levels.update({n: 0 for n in actor.ai.levels})
        return actor.ai

    def wait(self, turns: int = 1) -> None:
        for _ in range(turns):
            self.assertTrue(self.engine.perform_player_action(WaitAction(self.player)))

    def test_dinner_interrupted_at_readiness_without_a_station(self) -> None:
        floor = self.scene(np.full((15, 7), Tile.FLOOR, dtype=object), (2, 3), (4, 3))
        ai = self.resident((4, 3))
        ai.levels[Need.HUNGER] = NEED_SCALE
        victim = entity_factories.orc.spawn(floor, 3, 3)
        victim.next_ready = 500
        self.wait()
        self.assertEqual(ai.mode, "eating")
        self.assertEqual(ai.entity.next_ready, 300)
        rate = ai.pending_rates[Need.HUNGER]
        self.player.fighter.base_power = 100
        self.assertTrue(self.engine.perform_player_action(MeleeAction(self.player, 1, 0)))
        self.assertFalse(victim.is_alive)
        self.assertEqual(ai.position, (4, 3))
        self.wait()
        self.assertEqual(ai.entity.next_ready, 300)
        self.wait()
        self.assertEqual(ai.mode, "fleeing")
        self.assertEqual(ai.entity.next_ready, 450)
        self.assertEqual(ai.levels[Need.HUNGER], NEED_SCALE + rate * 300)
        self.assertEqual(ai.position, (5, 3))
        self.assertIn("fleeing", floor.get_names_at_location(*ai.position))
        self.assertIsNone(floor.get_blocking_entity_at_location(4, 3))
        self.assertEqual(ai.entity.alarm, Alarm(self.player, (2, 3), 100, 100 + ALARM_TICKS))
        self.assertGreater(ai.decisions[0].score, next(d.score for d in ai.decisions if d.opportunity.activity is Activity.EAT))

    def test_danger_and_escape_through_door(self) -> None:
        tiles = np.full((15, 1), Tile.FLOOR, dtype=object)
        tiles[4, 0] = Tile.DOOR
        floor = self.scene(tiles, (1, 0))
        ai = self.resident((3, 0))
        ai.entity.become_hostile_toward(self.player)
        self.wait()
        self.assertTrue(floor.door_at[4, 0].is_open)
        self.assertEqual(ai.position, (3, 0))
        self.assertEqual(ai.path[0], (4, 0))
        self.assertEqual(ai.pending_rates[Need.EXERCISE], ai.personality.appetites[Need.EXERCISE].growth)
        self.wait(2)
        self.assertEqual(ai.position, (5, 0))
        self.assertTrue(floor.door_at[4, 0].is_open)
        self.assertIsNotNone(ai.threat())
        floor.door_at[4, 0].set_open(False)
        self.assertIsNone(ai.threat())
        self.player.place(2, 0)
        self.engine.update_fov()
        self.wait()
        self.assertIsNone(ai.threat())
        self.assertEqual(ai.last_sighting, ((1, 0), 200))
        floor.door_at[4, 0].set_open(True)
        self.assertIsNotNone(ai.threat())

    def test_station_beyond_aggressor_and_changed_threat_on_route(self) -> None:
        floor = self.scene(np.full((16, 5), Tile.FLOOR, dtype=object), (4, 2))
        floor.household_environment = Environment((Opportunity(Activity.SEEK, Capability.SEEK, (1, 2)),), {}, {})
        ai = self.resident((6, 2))
        learn(ai.entity, Alarm(self.player, (4, 2), 0, ALARM_TICKS))
        self.wait()
        self.assertEqual(ai.mode, "fleeing")
        self.assertGreater(ai.position[0], 6)
        self.assertTrue(all(p[0] > 6 for p in ai.path))
        self.player.place(*ai.path[0])
        self.engine.update_fov()
        self.wait()
        self.assertIn(ai.mode, ("fleeing", "running"))
        self.assertLess(ai.position[0], self.player.x)
        self.assertNotIn((self.player.x, self.player.y), ai.path)
        self.assertEqual(ai.entity.alarm, Alarm(self.player, (4, 2), 0, ALARM_TICKS))

    def test_opening_a_door_renews_danger_without_a_new_report(self) -> None:
        tiles = np.full((15, 1), Tile.FLOOR, dtype=object)
        tiles[3, 0] = Tile.DOOR
        floor = self.scene(tiles, (2, 0), (4, 0))
        ai = self.resident((4, 0))
        ai.levels[Need.HUNGER] = NEED_SCALE
        report = Alarm(self.player, (2, 0), 0, ALARM_TICKS)
        learn(ai.entity, report)
        self.wait()
        self.assertEqual(ai.mode, "eating")
        self.assertIsNone(ai.threat())
        self.assertIs(ai.considered_alarm, report)
        floor.door_at[3, 0].set_open(True)
        self.wait(2)
        self.assertEqual(ai.mode, "eating")
        self.wait()
        self.assertEqual(ai.mode, "fleeing")
        self.assertEqual(ai.position, (5, 0))
        self.assertIs(ai.entity.alarm, report)
        self.assertEqual(ai.entity.next_ready, 450)

    def test_station_can_be_the_refuge_and_journey_can_be_interrupted(self) -> None:
        floor = self.scene(np.full((16, 3), Tile.FLOOR, dtype=object), (4, 1))
        floor.household_environment = Environment((Opportunity(Activity.SEEK, Capability.SEEK, (12, 1)),), {}, {})
        ai = self.resident((5, 1))
        learn(ai.entity, Alarm(self.player, (4, 1), 0, ALARM_TICKS))
        self.wait()
        self.assertEqual(ai.mode, "running")
        self.assertGreater(ai.decisions[0].safety, 0.)
        self.player.place(*ai.path[0])
        self.engine.update_fov()
        self.wait()
        self.assertEqual(ai.mode, "fleeing")
        self.assertNotIn((self.player.x, self.player.y), ai.path)

    def test_blockage_releases_route_and_replans(self) -> None:
        floor = self.scene(np.full((15, 5), Tile.FLOOR, dtype=object), (2, 2))
        ai = self.resident((3, 2))
        ai.entity.become_hostile_toward(self.player)
        self.wait()
        blocker = entity_factories.rat.spawn(floor, *ai.path[0])
        blocker.next_ready = 1000
        self.wait()
        self.assertIsNone(ai.goal)
        self.assertFalse(ai.path)
        self.assertEqual(ai.entity.next_ready, 400)
        self.wait(3)
        self.assertEqual(ai.mode, "fleeing")
        self.assertNotIn((blocker.x, blocker.y), ai.path)

    def test_known_aggressor_after_expiry_and_save_during_escape(self) -> None:
        self.scene(np.full((20, 1), Tile.FLOOR, dtype=object), (1, 0))
        ai = self.resident((2, 0))
        report = Alarm(self.player, (1, 0), 0, ALARM_TICKS)
        learn(ai.entity, report)
        self.wait(ALARM_TICKS // 100)
        self.assertEqual(ai.position, (9, 0))
        self.player.place(8, 0)
        self.engine.update_fov()
        self.wait(2)
        self.assertEqual(ai.mode, "fleeing")
        self.assertIs(ai.entity.alarm, report)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "flight.sav"
            self.engine.save_as(path)
            loaded = load_game(path)
        restored = loaded.game_map.get_actor_at_location(*ai.position)
        assert restored is not None and isinstance(restored.ai, HouseholdAI) and restored.alarm is not None
        self.assertIs(restored.alarm.culprit, loaded.player)
        self.assertEqual(restored.ai.path, ai.path)
        for _ in range(9):
            self.wait()
            self.assertTrue(loaded.perform_player_action(WaitAction(loaded.player)))
            self.assertEqual((restored.ai.position, restored.ai.mode, restored.ai.levels, restored.ai.path),
                             (ai.position, ai.mode, ai.levels, ai.path))
        self.assertIs(ai.entity.alarm, report)

    def test_trapped_resident_can_warn_and_wait(self) -> None:
        floor = self.scene(np.full((3, 1), Tile.FLOOR, dtype=object), (1, 0))
        ai = self.resident((2, 0))
        listener = self.resident((0, 0))
        learn(ai.entity, Alarm(self.player, (1, 0), 0, ALARM_TICKS))
        self.wait()
        self.assertIs(listener.entity.alarm, ai.entity.alarm)
        self.wait(10)
        self.assertEqual(ai.position, (2, 0))
        self.assertEqual(ai.mode, "idle")
        self.assertGreaterEqual(ai.entity.next_ready, self.engine.time)
        self.assertIsNone(ai.goal)
        self.assertEqual(floor.local_time, 1100)

    def test_cat_escapes_through_an_open_door_without_reporting(self) -> None:
        self.assertNotIn(Capability.FLEE, GUARD.capabilities)
        self.assertNotIn(Capability.SEEK, CAT.capabilities)
        tiles = np.full((14, 1), Tile.FLOOR, dtype=object)
        tiles[3, 0] = Tile.DOOR
        floor = self.scene(tiles, (1, 0))
        ai = self.resident((2, 0), cat=True)
        self.assertTrue(self.engine.perform_player_action(MeleeAction(self.player, 1, 0)))
        self.assertTrue(ai.entity.is_alive)
        self.assertTrue(ai.entity.hostile_toward(self.player))
        self.assertIsNone(ai.entity.alarm)
        self.assertEqual(ai.position, (2, 0))
        self.assertFalse(floor.door_at[3, 0].is_open)
        floor.door_at[3, 0].set_open(True)
        self.wait(4)
        self.assertEqual(ai.mode, "fleeing")
        self.assertGreater(ai.position[0], 3)
        self.assertFalse(ai.entity.can_report)
        self.assertFalse(ai.entity.can_operate_doors)
        self.assertFalse(floor.alarm_effects)

    def test_nonplayer_threat_uses_residents_own_sight(self) -> None:
        tiles = np.full((14, 3), Tile.FLOOR, dtype=object)
        tiles[4, :] = Tile.WALL
        floor = self.scene(tiles, (1, 1))
        ai = self.resident((7, 1))
        enemy = entity_factories.orc.spawn(floor, 6, 1)
        enemy.next_ready = 1000
        ai.entity.become_hostile_toward(enemy)
        self.assertFalse(floor.player_sees(ai.entity))
        self.assertTrue(can_see(ai.entity, enemy))
        self.wait()
        self.assertEqual(ai.mode, "fleeing")
        self.assertGreater(ai.position[0], 7)
        self.assertIsNone(ai.entity.alarm)
