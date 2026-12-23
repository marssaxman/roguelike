from copy import deepcopy
import lzma
from pathlib import Path
import pickle
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from actions import (
    BumpAction, DropItem, EquipAction, InvalidAction, ItemAction, MovementAction,
    ORDINARY_ACTION_TICKS, PickupAction, WaitAction,
)
from components.ai import BaseAI, ConfusedEnemy
from engine import Engine, RunOutcome
from entity import Actor
import entity_factories
from exceptions import Impossible
from game_map import GameMap
from game_world import GameWorld
from maze.basemap import BaseMap, Tile
from maze.towermap import TowerMap
from savegame import _HEADER, _MAGIC, load_game
from setup_game import new_game


class TimedWait(WaitAction):
    """Test action with a configurable recovery and observable action time."""

    def __init__(self, entity: Actor, ticks: int = ORDINARY_ACTION_TICKS):
        super().__init__(entity)
        self.base_duration = ticks

    def perform(self) -> None:
        self.engine.message_log.add_message(f"@{self.engine.time}:{self.entity.name}")


class RecordingAI(BaseAI):
    def __init__(self, entity: Actor, ticks: int = ORDINARY_ACTION_TICKS):
        super().__init__(entity)
        self.ticks = ticks

    def perform(self) -> int:
        return TimedWait(self.entity, self.ticks).execute()


class FailedAI(BaseAI):
    def perform(self) -> None:
        TimedWait(self.entity).perform()
        raise Impossible("Blocked!")


class IdleAI(BaseAI):
    def perform(self) -> None:
        TimedWait(self.entity).perform()


def trace(engine: Engine) -> list[str]:
    return [message.plain_text for message in engine.message_log.messages if message.plain_text.startswith("@")]


def schedule(engine: Engine) -> list[tuple[str, int, int]]:
    return [(actor.name, actor.schedule_id, actor.next_ready) for actor in engine.game_map.actors]


class GameClockTests(TestCase):
    def setUp(self) -> None:
        self.engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        self.player = self.engine.player
        self.player.name = "player"
        self.engine.game_map = self.make_map()
        self.player.place(1, 1, self.engine.game_map)
        self.engine.update_fov()

    def make_map(self) -> GameMap:
        tiles = np.full((15, 15), Tile.FLOOR, dtype=object)
        return GameMap(self.engine, BaseMap(tiles, [], []))

    def add_actor(self, name: str, x: int, ticks: int = 100, *, floor: GameMap | None = None) -> Actor:
        actor = entity_factories.orc.spawn(floor if floor is not None else self.engine.game_map, x, 8)
        actor.name = name
        actor.ai = RecordingAI(actor, ticks)
        return actor

    def wait(self, ticks: int = ORDINARY_ACTION_TICKS) -> None:
        self.assertTrue(self.engine.perform_player_action(TimedWait(self.player, ticks)))

    def restore(self, engine: Engine) -> Engine:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "clock.sav"
            engine.save_as(path)
            return load_game(path)

    def test_new_game_starts_with_hostile_actors_ready_and_player_first(self) -> None:
        from household.ai import HouseholdAI
        from household.population import WARMUP_TICKS
        engine = new_game(seed=42)
        self.assertEqual(engine.time, 0)
        actors = [actor for floor in engine.game_world.tower for actor in floor.actors]
        self.assertGreater(len(actors), 1)
        self.assertEqual({a.next_ready for a in actors if not a.peaceful}, {0})
        for floor in engine.game_world.tower:
            self.assertEqual(floor.household_warmed, floor is engine.game_map)
            for actor in floor.actors:
                if isinstance(actor.ai, HouseholdAI):
                    self.assertEqual(actor.ai.age, WARMUP_TICKS if floor is engine.game_map else 0)
                    self.assertGreaterEqual(actor.next_ready, 0)
                    if floor is not engine.game_map:
                        self.assertEqual(actor.next_ready, 0)
        self.assertEqual(len({a.schedule_id for a in actors}), len(actors))

    def test_uniform_rounds_and_impossible_actions(self) -> None:
        right = self.add_actor("right", 5)
        left = self.add_actor("left", 3)
        self.assertEqual(trace(self.engine), [])
        for _ in range(4):
            self.assertFalse(self.engine.perform_player_action(InvalidAction(self.player, "No.")))
            self.assertFalse(self.engine.perform_player_action(BumpAction(self.player, -2, 0)))
        self.assertEqual(self.engine.time, 0)
        self.assertEqual([a.next_ready for a in (self.player, left, right)], [0, 0, 0])
        self.assertEqual(trace(self.engine), [])
        for _ in range(2):
            self.wait()
        self.assertEqual(trace(self.engine), [
            "@0:player", "@0:left", "@0:right",
            "@100:player", "@100:left", "@100:right",
        ])
        self.assertEqual(self.engine.time, 200)
        self.assertEqual([a.next_ready for a in (self.player, left, right)], [200, 200, 200])

    def test_inventory_and_consumable_actions_preserve_turn_costs(self) -> None:
        self.add_actor("observer", 3)
        dagger = entity_factories.dagger.spawn(self.engine.game_map, self.player.x, self.player.y)
        potion = deepcopy(entity_factories.health_potion)
        self.assertTrue(self.player.inventory.add(potion))
        for action in (PickupAction(self.player), EquipAction(self.player, dagger)):
            self.assertTrue(self.engine.perform_player_action(action))
        self.assertEqual(self.engine.time, 200)
        self.assertFalse(self.engine.perform_player_action(ItemAction(self.player, potion)))
        self.assertIn(potion, self.player.inventory.items)
        self.player.fighter.hp -= 4
        self.assertTrue(self.engine.perform_player_action(ItemAction(self.player, potion)))
        self.assertNotIn(potion, self.player.inventory.items)
        self.assertTrue(self.engine.perform_player_action(DropItem(self.player, dagger)))
        self.assertIsNone(self.player.equipment.weapon)
        self.assertEqual(self.engine.time, 400)
        self.assertEqual(trace(self.engine), [
            "@0:observer", "@100:observer", "@200:observer", "@300:observer",
        ])

    def test_equidistant_spell_targets_resolve_spatially_after_reload(self) -> None:
        right = self.add_actor("right", 4)
        right.place(4, 1)
        below = self.add_actor("below", 1)
        below.place(1, 4)
        self.assertTrue(self.player.inventory.add(deepcopy(entity_factories.Death_Scroll)))
        self.engine.update_fov()
        resumed = self.restore(self.engine)
        for engine in (self.engine, resumed):
            scroll = engine.player.inventory.items[0]
            self.assertTrue(engine.perform_player_action(ItemAction(engine.player, scroll)))
            self.assertIsNone(engine.game_map.get_actor_at_location(1, 4))
            self.assertIsNotNone(engine.game_map.get_actor_at_location(4, 1))
            self.assertEqual(trace(engine), ["@0:right"])
        self.assertEqual(schedule(self.engine), schedule(resumed))

    def test_equal_time_batch_is_fixed_before_any_enemy_moves(self) -> None:
        first = self.add_actor("first", 2)
        third = self.add_actor("third", 7)
        self.add_actor("second", 4)
        assert first.ai is not None

        def displace_third() -> int:
            third.place(3, 8)
            return TimedWait(first).execute()

        with patch.object(first.ai, "perform", side_effect=displace_third):
            self.wait()
            self.wait()
        self.assertEqual(trace(self.engine), [
            "@0:player", "@0:first", "@0:second", "@0:third",
            "@100:player", "@100:first", "@100:third", "@100:second",
        ])

    def test_failed_and_idle_ai_turns_make_progress(self) -> None:
        failed = self.add_actor("failed", 3)
        failed.ai = FailedAI(failed)
        idle = self.add_actor("idle", 4)
        idle.ai = IdleAI(idle)
        self.wait(300)
        self.assertEqual(trace(self.engine), [
            "@0:player", "@0:failed", "@0:idle",
            "@100:failed", "@100:idle", "@200:failed", "@200:idle",
        ])
        self.assertEqual(self.engine.time, 300)
        self.assertEqual(failed.next_ready, 300)
        self.assertEqual(idle.next_ready, 300)

    def test_long_and_short_player_actions(self) -> None:
        ordinary = self.add_actor("ordinary", 3)
        fast = self.add_actor("fast", 4, 50)
        slow = self.add_actor("slow", 5, 200)
        self.wait(250)
        self.assertEqual(trace(self.engine), [
            "@0:player", "@0:ordinary", "@0:fast", "@0:slow",
            "@50:fast", "@100:ordinary", "@100:fast", "@150:fast",
            "@200:ordinary", "@200:fast", "@200:slow",
        ])
        self.assertEqual(self.engine.time, 250)
        self.wait(20)
        self.wait(20)
        self.assertEqual(trace(self.engine)[-3:], ["@250:player", "@250:fast", "@270:player"])
        self.assertEqual(self.engine.time, 290)
        self.assertEqual([ordinary.next_ready, fast.next_ready, slow.next_ready], [300, 300, 400])

    def test_long_run_exact_event_order_without_drift(self) -> None:
        periods = [("player", 100), ("fast", 50), ("ordinary", 100),
                   ("slow", 200), ("seventy", 70), ("one-thirty", 130)]
        for x, (name, period) in enumerate(periods[1:], 3):
            self.add_actor(name, x, period)
        horizon = 182_000
        for _ in range(horizon // 100):
            self.wait()
        expected = sorted(
            (tick, index, name)
            for index, (name, period) in enumerate(periods)
            for tick in range(0, horizon, period)
        )
        self.assertEqual(trace(self.engine), [f"@{tick}:{name}" for tick, _, name in expected])
        self.assertEqual(self.engine.time, horizon)
        self.assertTrue(all(actor.next_ready == horizon for actor in self.engine.game_map.actors))

    def test_bump_delegates_duration_and_actor_adjusts_it_once(self) -> None:
        with (
            patch.object(MovementAction, "base_duration", 70),
            patch.object(Actor, "action_duration", autospec=True, side_effect=lambda actor, cost: cost * 2),
        ):
            self.assertTrue(self.engine.perform_player_action(BumpAction(self.player, 1, 0)))
        self.assertEqual((self.player.x, self.player.y), (2, 1))
        self.assertEqual(self.engine.time, 140)

    def test_nonpositive_and_noninteger_durations_are_rejected_before_effects(self) -> None:
        for invalid in (0, -1):
            with self.assertRaises(ValueError):
                self.wait(invalid)
        invalid_action = TimedWait(self.player)
        with patch.object(invalid_action, "duration", return_value=1.5), self.assertRaises(ValueError):
            self.engine.perform_player_action(invalid_action)
        self.assertEqual(self.engine.time, 0)
        self.assertEqual(self.player.next_ready, 0)
        self.assertEqual(trace(self.engine), [])

    def test_killed_and_removed_actors_skip_their_turn_and_new_actor_waits(self) -> None:
        first = self.add_actor("first", 2)
        killed = self.add_actor("killed", 3)
        removed = self.add_actor("removed", 4)
        assert first.ai is not None

        def change_population() -> int:
            killed.fighter.hp = 0
            self.engine.game_map.entities.remove(removed)
            self.add_actor("new", 5)
            return TimedWait(first).execute()

        with patch.object(first.ai, "perform", side_effect=change_population):
            self.wait()
        self.assertEqual(trace(self.engine), ["@0:player", "@0:first"])
        self.wait()
        self.assertEqual(trace(self.engine)[-3:], ["@100:player", "@100:first", "@100:new"])

    def test_confusion_preserves_actor_identity_and_pending_delay(self) -> None:
        actor = self.add_actor("confused", 7, 50)
        original = actor.ai
        identity = actor.schedule_id
        actor.next_ready = 50
        confusion = ConfusedEnemy(actor, original, turns_remaining=2)
        actor.ai = confusion

        self.wait(50)
        self.assertEqual(confusion.turns_remaining, 2)
        self.assertEqual(actor.next_ready, 50)
        self.wait(200)
        self.assertEqual(confusion.turns_remaining, 0)
        self.assertIs(actor.ai, confusion)
        self.assertEqual(actor.next_ready, 250)
        self.wait(100)
        self.assertIs(actor.ai, original)
        self.assertEqual(actor.schedule_id, identity)
        self.assertEqual(actor.next_ready, 350)
        self.wait(50)
        self.assertEqual(trace(self.engine)[-1], "@350:confused")
        self.assertEqual(actor.next_ready, 400)

    def test_death_immediately_stops_advancement_at_the_lethal_tick(self) -> None:
        self.add_actor("fast", 2, 50)
        killer = self.add_actor("killer", 3)
        killer.next_ready = 70
        later = self.add_actor("later", 4)
        later.next_ready = 70
        assert killer.ai is not None

        def kill_player() -> int:
            self.player.fighter.hp = 0
            return TimedWait(killer).execute()

        with patch.object(killer.ai, "perform", side_effect=kill_player):
            self.wait(500)
        self.assertEqual(trace(self.engine), ["@0:player", "@0:fast", "@50:fast", "@70:killer"])
        self.assertIs(self.engine.outcome, RunOutcome.DEFEAT)
        self.assertEqual(self.engine.time, 70)
        self.assertFalse(self.engine.perform_player_action(WaitAction(self.player)))

    def test_save_resume_at_equal_and_unequal_readiness(self) -> None:
        self.add_actor("first", 3, 70)
        self.add_actor("second", 3, 130)  # Exact spatial tie, resolved by persistent identity.
        self.add_actor("third", 5, 50)
        for durations in ((100,), (22, 301, 77)):
            with self.subTest(time=self.engine.time):
                resumed = self.restore(self.engine)
                self.assertEqual(resumed.time, self.engine.time)
                self.assertEqual(schedule(resumed), schedule(self.engine))
                for ticks in durations:
                    self.wait(ticks)
                    self.assertTrue(resumed.perform_player_action(TimedWait(resumed.player, ticks)))
                    self.assertEqual(resumed.time, self.engine.time)
                    self.assertEqual(trace(resumed), trace(self.engine))
                    self.assertEqual(schedule(resumed), schedule(self.engine))

    def test_floor_suspension_preserves_remaining_delays_across_save(self) -> None:
        origin = self.engine.game_map
        destination = self.make_map()
        origin.base_map.entry = (1, 1)
        origin.base_map.exit = (2, 1)
        destination.base_map.entry = (1, 1)
        entity_factories.upward_stairs.spawn(origin, 2, 1)
        entity_factories.downward_stairs.spawn(destination, 1, 1)
        origin_actor = self.add_actor("origin", 3, 200)
        self.add_actor("destination", 3, 50, floor=destination)

        world = GameWorld.__new__(GameWorld)
        world.engine = self.engine
        world.tower = [origin, destination]
        world.base_tower = TowerMap([origin.base_map, destination.base_map], (0, 1))
        world.current_floor = 1
        self.engine.game_world = world

        self.wait()
        self.assertEqual(origin_actor.next_ready, 200)
        self.assertTrue(self.engine.perform_player_action(BumpAction(self.player, 1, 0)))
        self.assertEqual(origin.suspended_at, 100)
        self.assertEqual(trace(self.engine), ["@0:player", "@0:origin", "@100:destination", "@150:destination"])
        self.assertEqual(self.engine.time, 200)

        resumed = self.restore(self.engine)
        for engine in (self.engine, resumed):
            self.assertTrue(engine.perform_player_action(TimedWait(engine.player, 5000)))
            self.assertTrue(engine.perform_player_action(BumpAction(engine.player, 1, 0)))
            self.assertTrue(engine.perform_player_action(BumpAction(engine.player, -1, 0)))
            self.assertEqual(engine.game_world.current_floor, 1)
            self.assertEqual(engine.time, 5400)
            self.assertEqual(trace(engine).count("@0:origin"), 1)
            self.assertEqual([event for event in trace(engine) if event.endswith(":origin")], ["@0:origin"])
            actor = next(a for a in engine.game_map.actors if a is not engine.player)
            self.assertEqual(actor.next_ready, 5400)
            self.assertTrue(engine.perform_player_action(WaitAction(engine.player)))
            self.assertEqual(trace(engine)[-1], "@5400:origin")
        self.assertEqual(trace(resumed), trace(self.engine))
        self.assertEqual(schedule(resumed), schedule(self.engine))

    def test_placing_an_existing_actor_on_another_floor_rebases_its_delay(self) -> None:
        inactive = self.make_map()
        actor = self.add_actor("visitor", 3, 200)
        self.wait()
        actor.place(3, 8, inactive)
        self.assertEqual(actor.next_ready, 100)
        self.wait(1000)
        actor.place(3, 8, self.engine.game_map)
        self.assertEqual(actor.next_ready, 1200)
        self.wait(200)
        self.assertEqual(trace(self.engine)[-1], "@1200:visitor")
        self.assertEqual(self.engine.time, 1300)

    def test_version_two_save_without_clock_state_migrates(self) -> None:
        self.add_actor("second", 5)
        self.add_actor("first", 3)
        for actor in self.engine.game_map.actors:
            del actor.next_ready, actor.schedule_id
        del self.engine.time, self.engine._next_actor_id, self.engine.game_map.suspended_at
        with TemporaryDirectory() as directory:
            path = Path(directory) / "old.sav"
            path.write_bytes(_HEADER.pack(_MAGIC, 2) + lzma.compress(pickle.dumps(self.engine)))
            restored = load_game(path)
            self.assertEqual(restored.time, 0)
            self.assertTrue(restored.perform_player_action(TimedWait(restored.player)))
            self.assertEqual(trace(restored), ["@0:player", "@0:first", "@0:second"])
            restored.save_as(path)
            self.assertEqual(load_game(path).time, 100)
