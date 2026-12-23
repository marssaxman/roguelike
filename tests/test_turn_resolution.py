from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import warnings

import numpy as np
from tcod.event import (
    KeyDown, KeySym, Modifier, MouseButton, MouseButtonDown, MouseMotion,
    Point, Scancode, WindowEvent,
)

import entity_factories
from components.ai import ConfusedEnemy
from components.combat import ArcheryCombat
from engine import Engine, RunOutcome
from game_map import GameMap
from game_world import GameWorld
from input_handlers import (
    BaseEventHandler, GameOverEventHandler, InventoryHandler, LookHandler, MainGameEventHandler,
)
from maze.basemap import BaseMap, Tile
from setup_game import load_game


class TurnResolutionTests(TestCase):
    def setUp(self) -> None:
        self.player = deepcopy(entity_factories.player)
        self.engine = Engine(self.player, rng=np.random.default_rng(0))

    def make_map(self, *, wall: bool = False) -> GameMap:
        tiles = np.full((9, 7), Tile.FLOOR, dtype=object)
        if wall:
            tiles[4, :4] = Tile.WALL
        return GameMap(self.engine, BaseMap(tiles, [], []))

    def start_on(self, game_map: GameMap, x: int, y: int) -> MainGameEventHandler:
        self.player.place(x, y, game_map)
        self.engine.game_map = game_map
        self.engine.update_fov()
        return MainGameEventHandler(self.engine)

    def press(self, handler: BaseEventHandler, key: KeySym) -> BaseEventHandler:
        event = KeyDown(scancode=Scancode.UNKNOWN, sym=key, mod=Modifier.NONE)
        return handler.handle_events(event)

    def test_empty_pack_stays_open_and_reports_failed_actions(self) -> None:
        game_map = self.make_map()
        gameplay = self.start_on(game_map, 5, 4)
        dagger = deepcopy(entity_factories.dagger)
        self.assertTrue(self.player.inventory.add(dagger))

        with patch.object(self.engine, "handle_enemy_turns") as enemy_turns:
            pack = self.press(gameplay, KeySym.E)
            after_drop = self.press(pack, KeySym.D)
            assert isinstance(after_drop, MainGameEventHandler)
            self.assertIn(dagger, game_map.entities)
            self.assertFalse(self.player.inventory.items)
            enemy_turns.assert_called_once()
            enemy_turns.reset_mock()

            pack = self.press(after_drop, KeySym.E)
            assert isinstance(pack, InventoryHandler)
            for key in (KeySym.UP, KeySym.DOWN, KeySym.A, KeySym.D):
                self.assertIs(self.press(pack, key), pack)
                self.assertEqual(pack.selection, 0)
            feedback = self.engine.message_log.messages[-1]
            self.assertEqual(feedback.plain_text, "Your pack is empty.")
            self.assertEqual(feedback.count, 2)
            self.assertIsInstance(self.press(pack, KeySym.ESCAPE), MainGameEventHandler)
            enemy_turns.assert_not_called()

    def test_failed_pickup_gives_feedback_without_spending_a_turn(self) -> None:
        game_map = self.make_map()
        gameplay = self.start_on(game_map, 5, 4)
        self.player.inventory.capacity = 1
        dagger = deepcopy(entity_factories.dagger)
        self.assertTrue(self.player.inventory.add(dagger))

        with patch.object(self.engine, "handle_enemy_turns") as enemy_turns:
            self.assertIs(self.press(gameplay, KeySym.Z), gameplay)
            self.assertEqual(
                self.engine.message_log.messages[-1].plain_text, "There's nothing here to pick up."
            )

            potion = entity_factories.health_potion.spawn(game_map, 5, 4)
            self.assertIs(self.press(gameplay, KeySym.Z), gameplay)
            self.assertEqual(
                self.engine.message_log.messages[-1].plain_text, "You can't carry all this stuff, Drop something"
            )
            self.assertEqual(self.player.inventory.items, [dagger])
            self.assertIn(potion, game_map.entities)
            self.assertIs(potion.parent, game_map)
            enemy_turns.assert_not_called()

            self.player.inventory.capacity = 2
            self.assertIsInstance(self.press(gameplay, KeySym.Z), MainGameEventHandler)
            self.assertEqual(self.player.inventory.items, [dagger, potion])
            self.assertNotIn(potion, game_map.entities)
            enemy_turns.assert_called_once()

    def test_window_events_and_pointer_navigation_cost_no_turns(self) -> None:
        handler = self.start_on(self.make_map(), 5, 4)
        resize = WindowEvent(type="PixelSizeChanged", window_id=1, data=(960, 512))
        move = MouseMotion(position=Point(3.0, 2.0))
        click = MouseButtonDown(position=move.position, button=MouseButton.LEFT)
        with patch.object(self.engine, "perform_player_action") as action, warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            self.assertIs(handler.handle_events(resize), handler)
            look = self.press(handler, KeySym.SLASH)
            assert isinstance(look, LookHandler)
            self.assertIs(look.handle_map_pointer(move, (3, 2)), look)
            self.assertEqual(self.engine.mouse_location, (3, 2))
            self.assertIsInstance(look.handle_map_pointer(click, (3, 2)), MainGameEventHandler)
            action.assert_not_called()

    def test_archer_loses_sight_before_it_can_shoot(self) -> None:
        game_map = self.make_map(wall=True)
        archer = entity_factories.archer.spawn(game_map, 1, 2)
        handler = self.start_on(game_map, 5, 4)
        self.assertTrue(game_map.visible[archer.x, archer.y])

        next_handler = self.press(handler, KeySym.PERIOD)
        self.press(next_handler, KeySym.UP)

        self.assertEqual((self.player.x, self.player.y), (5, 3))
        self.assertFalse(game_map.visible[archer.x, archer.y])
        self.assertEqual(self.player.fighter.hp, self.player.fighter.max_hp)

    def test_death_scroll_and_archer_have_distinct_feedback_on_the_same_turn(self) -> None:
        game_map = self.make_map()
        rat = entity_factories.rat.spawn(game_map, 3, 3)
        archer = entity_factories.archer.spawn(game_map, 6, 3)
        assert isinstance(archer.combat, ArcheryCombat)
        archer.combat.readybow = 0
        handler = self.start_on(game_map, 2, 3)
        self.player.fighter.hp = 4
        scroll = deepcopy(entity_factories.Death_Scroll)
        self.assertTrue(self.player.inventory.add(scroll))

        inventory = self.press(handler, KeySym.E)
        result = self.press(inventory, KeySym.A)

        self.assertFalse(rat.is_alive)
        self.assertNotIn(scroll, self.player.inventory.items)
        self.assertIsInstance(result, GameOverEventHandler)
        self.assertEqual({position[:2] for position in game_map.combat_effects}, {(3, 3), (2, 3)})
        messages = [message.plain_text for message in self.engine.message_log.messages]
        self.assertIn("Death Scroll hits Rat for 20 damage!", messages)
        self.assertIn("Archer shoots Player for 4 damage!", messages)

    def test_confused_enemy_repeats_its_next_turn_after_loading(self) -> None:
        game_map = self.make_map()
        orc = entity_factories.orc.spawn(game_map, 3, 3)
        orc.ai = ConfusedEnemy(orc, orc.ai, turns_remaining=2)
        handler = self.start_on(game_map, 7, 4)

        expected_rng = deepcopy(self.engine.rng)
        expected_rng.integers(8)
        with TemporaryDirectory() as directory:
            save = str(Path(directory) / "confused.sav")
            self.engine.save_as(save)
            resumed = load_game(save)
        resumed_orc = resumed.game_map.get_actor_at_location(3, 3)
        assert resumed_orc is not None

        self.press(handler, KeySym.PERIOD)
        self.press(MainGameEventHandler(resumed), KeySym.PERIOD)

        self.assertNotEqual((orc.x, orc.y), (3, 3))
        self.assertEqual((resumed_orc.x, resumed_orc.y), (orc.x, orc.y))
        for engine in (self.engine, resumed):
            self.assertEqual(engine.rng.bit_generator.state, expected_rng.bit_generator.state)

    def test_stairs_refresh_the_destination_before_enemies_act(self) -> None:
        origin = self.make_map()
        destination = self.make_map()
        origin.base_map.exit = (5, 4)
        destination.base_map.entry = (2, 2)
        entity_factories.upward_stairs.spawn(origin, 5, 4)
        entity_factories.orc.spawn(destination, 3, 2)
        world = GameWorld.__new__(GameWorld)
        world.engine = self.engine
        world.tower = [origin, destination]
        world.current_floor = 1
        self.engine.game_world = world
        handler = self.start_on(origin, 4, 4)

        self.press(handler, KeySym.RIGHT)

        self.assertIs(self.engine.game_map, destination)
        self.assertNotIn(self.player, origin.entities)
        self.assertTrue(destination.visible[3, 2])
        self.assertLess(self.player.fighter.hp, self.player.fighter.max_hp)

    def test_blocked_movement_does_not_advance_the_enemy_turn(self) -> None:
        game_map = self.make_map(wall=True)
        entity_factories.orc.spawn(game_map, 6, 3)
        handler = self.start_on(game_map, 5, 3)

        next_handler = self.press(handler, KeySym.LEFT)

        self.assertIs(next_handler, handler)
        self.assertEqual((self.player.x, self.player.y), (5, 3))
        self.assertEqual(self.player.fighter.hp, self.player.fighter.max_hp)

    def test_enemy_round_uses_a_snapshot_of_spatial_order(self) -> None:
        game_map = self.make_map()
        right = entity_factories.orc.spawn(game_map, 5, 2)
        middle = entity_factories.orc.spawn(game_map, 4, 2)
        left = entity_factories.orc.spawn(game_map, 2, 2)
        for actor in (right, middle, left):
            actor.combat = None
        handler = self.start_on(game_map, 7, 4)
        trace: list[str] = []

        def move_middle() -> None:
            trace.append("middle")
            middle.place(1, 2)

        assert left.ai and middle.ai and right.ai
        with (
            patch.object(left.ai, "perform", side_effect=lambda: trace.append("left")),
            patch.object(middle.ai, "perform", side_effect=move_middle),
            patch.object(right.ai, "perform", side_effect=lambda: trace.append("right")),
        ):
            self.press(handler, KeySym.PERIOD)
            self.press(handler, KeySym.PERIOD)
        self.assertEqual(trace, ["left", "middle", "right", "middle", "left", "right"])

    def test_locked_outside_door_spends_a_turn(self) -> None:
        game_map = self.make_map()
        entity_factories.door_outside.spawn(game_map, 5, 4)
        orc = entity_factories.orc.spawn(game_map, 3, 4)
        handler = self.start_on(game_map, 4, 4)

        self.press(handler, KeySym.RIGHT)

        self.assertEqual((self.player.x, self.player.y), (4, 4))
        self.assertLess(self.player.fighter.hp, self.player.fighter.max_hp)
        self.assertEqual((orc.x, orc.y), (3, 4))

    def test_defeat_stops_the_rest_of_the_enemy_turn(self) -> None:
        game_map = self.make_map()
        entity_factories.orc.spawn(game_map, 4, 4)
        other_orc = entity_factories.orc.spawn(game_map, 7, 4)
        handler = self.start_on(game_map, 5, 4)
        self.player.fighter.hp = 1

        next_handler = self.press(handler, KeySym.PERIOD)

        self.assertIsInstance(next_handler, GameOverEventHandler)
        self.assertIs(self.engine.outcome, RunOutcome.DEFEAT)
        self.assertEqual((other_orc.x, other_orc.y), (7, 4))

    def test_escape_ends_the_run_before_an_enemy_can_act(self) -> None:
        game_map = self.make_map()
        entity_factories.door_outside.spawn(game_map, 5, 4)
        entity_factories.orc.spawn(game_map, 3, 4)
        handler = self.start_on(game_map, 4, 4)
        self.player.inventory.add(deepcopy(entity_factories.amulet_of_yendor))

        next_handler = self.press(handler, KeySym.RIGHT)

        self.assertIsInstance(next_handler, GameOverEventHandler)
        self.assertIs(self.engine.outcome, RunOutcome.VICTORY)
        self.assertTrue(self.player.is_alive)
        self.assertEqual(self.player.fighter.hp, self.player.fighter.max_hp)
