import lzma
from pathlib import Path
import pickle
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from tcod.event import KeyDown, KeySym, Modifier, Scancode

from actions import PickupAction, WaitAction
from art_ids import Facing
from carpets import Rect, Rug
from engine import RunOutcome
import entity_factories
from input_handlers import LevelUpEventHandler, PopupMessage
from savegame import SAVE_VERSION, SaveError, _HEADER, _MAGIC, load_game
from setup_game import MainMenu
from test_game_session import small_run


class SaveGameTests(TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "savegame.sav"

    def test_current_snapshot_round_trip(self) -> None:
        engine = small_run()
        engine.game_map.rugs = (Rug(Rect(2, 2, 4, 4), 3),)
        player = engine.player
        entity_factories.dagger.spawn(engine.game_map, player.x, player.y)
        self.assertTrue(engine.perform_player_action(PickupAction(player)))
        player.equipment.toggle_equip(player.inventory.items[0])
        player.appearance.facing = Facing.RIGHT
        player.appearance.frame = 1
        player.appearance.frame_elapsed_ms = 123.
        engine.mouse_location = (2, 3)
        engine.game_map.show_attack(player, player, hit=True)
        engine.game_map.explored[1, 1] = False
        with patch("savegame.pickle.loads") as decode:
            engine.save_as(self.path)
            decode.assert_not_called()

        loaded = load_game(self.path)
        self.assertEqual(loaded.game_map.rugs, engine.game_map.rugs)
        self.assertEqual(loaded.time, engine.time)
        self.assertEqual(loaded.rng.random(), engine.rng.random())
        self.assertIs(loaded.player.gamemap, loaded.game_map)
        self.assertIs(loaded.game_map.engine, loaded)
        self.assertIs(loaded.player.fighter.parent, loaded.player)
        self.assertIs(loaded.player.equipment.weapon, loaded.player.inventory.items[0])
        self.assertIs(loaded.player.inventory.items[0].parent, loaded.player.inventory)
        np.testing.assert_array_equal(loaded.game_map.visible, engine.game_map.visible)
        np.testing.assert_array_equal(loaded.game_map.explored, engine.game_map.explored)
        self.assertFalse(loaded.game_map.combat_effects)
        self.assertEqual(loaded.mouse_location, (0, 0))
        self.assertEqual(loaded.player.appearance.facing, Facing.RIGHT)
        self.assertEqual(loaded.player.appearance.frame, 0)
        self.assertEqual(loaded.player.appearance.frame_elapsed_ms, 0.)

    def test_finished_outcomes_survive_reload(self) -> None:
        for outcome in (RunOutcome.VICTORY, RunOutcome.DEFEAT):
            with self.subTest(outcome=outcome):
                engine = small_run()
                if outcome is RunOutcome.VICTORY:
                    engine.win_game()
                else:
                    engine.player.fighter.hp = 0
                engine.save_as(self.path)
                self.assertIs(load_game(self.path).outcome, outcome)

    def test_continue_restores_a_pending_level_up(self) -> None:
        engine = small_run()
        engine.player.level.current_xp = engine.player.level.experience_to_next_level + 1
        engine.save_as(self.path)
        with patch("setup_game.SAVE_FILENAME", self.path):
            handler = MainMenu().handle_events(KeyDown(sym=KeySym.C, scancode=Scancode.UNKNOWN, mod=Modifier.NONE))
        self.assertIsInstance(handler, LevelUpEventHandler)

    def test_unsupported_version_is_reported_before_loading_the_payload(self) -> None:
        future_version = SAVE_VERSION + 1
        data = _HEADER.pack(_MAGIC, future_version) + b"future save data"
        self.path.write_bytes(data)
        menu = MainMenu()
        with patch("savegame.pickle.loads") as decode, patch("setup_game.SAVE_FILENAME", self.path):
            handler = menu.handle_events(KeyDown(sym=KeySym.C, scancode=Scancode.UNKNOWN, mod=Modifier.NONE))
            assert isinstance(handler, PopupMessage)
            self.assertIn("Incompatible save version. Start a new game.", handler.text)
            decode.assert_not_called()
        self.assertEqual(self.path.read_bytes(), data)

    def test_rejects_corrupt_saves(self) -> None:
        small_run().save_as(self.path)
        data = self.path.read_bytes()
        for corrupt in (data[:3], data[:_HEADER.size], data[:-1], data + b"extra",
                        data[:_HEADER.size] + b"invalid payload",
                        data[:_HEADER.size] + lzma.compress(pickle.dumps("not a game"))):
            with self.subTest(length=len(corrupt)):
                self.path.write_bytes(corrupt)
                with self.assertRaises(SaveError):
                    load_game(self.path)
                self.assertEqual(self.path.read_bytes(), corrupt)

    def test_interrupted_replacement_preserves_the_last_save(self) -> None:
        engine = small_run()
        engine.save_as(self.path)
        previous = self.path.read_bytes()
        engine.perform_player_action(WaitAction(engine.player))
        with patch("savegame.os.replace", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                engine.save_as(self.path)
        self.assertEqual(self.path.read_bytes(), previous)
        self.assertEqual(load_game(self.path).time, 0)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
