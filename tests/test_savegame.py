from copy import deepcopy
from hashlib import sha256
import json
import lzma
import os
from pathlib import Path
import pickle
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from tcod.console import Console
from tcod.event import KeyDown, KeySym, Modifier, Scancode
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from actions import PickupAction, WaitAction
from art_ids import Facing
from components.ai import ConfusedEnemy
from components.mechanism import Cupboard
from engine import Engine, RunOutcome
from entity import Fixture
import entity_factories
from game_map import GameMap
import graphics
from input_handlers import LevelUpEventHandler, MainGameEventHandler, PopupMessage
from maze.basemap import BaseMap, Tile
from savegame import SAVE_VERSION, SaveError, _HEADER, _MAGIC, load_game
from sdl_game import SDLGame
from sdl_support import software_video
from setup_game import MainMenu, new_game


def _floor_state(game_map: GameMap) -> dict[str, object]:
    terrain = ",".join(map(str, game_map.base_map.tiles.flat)).encode()
    return {
        "terrain": sha256(terrain).hexdigest(),
        "explored": sha256(game_map.explored.tobytes()).hexdigest(),
        "stairs": [game_map.entry_location, game_map.exit_location],
        "rooms": sorted(
            (room.id, sorted(room.connection_ids())) for room in game_map.base_map.rooms
        ),
        "plans": sorted((room, plan.role, plan.furniture) for room, plan in game_map.room_plans.items()),
        "floor_plan": repr(game_map.floor_plan),
        "furnished": sha256(repr(sorted(game_map.furnished_rooms.items())).encode()).hexdigest(),
        "walkable": sha256(game_map.walkable.tobytes()).hexdigest(),
        "styles": sorted((room, style.floor.value, style.wall.value) for room, style in game_map.room_styles.items()),
        "entities": sorted((entity.name, entity.x, entity.y, entity.appearance.sprite.value)
                           for entity in game_map.entities),
        "suspended_at": game_map.suspended_at,
        "schedule": [(actor.schedule_id, actor.next_ready) for actor in game_map.actors],
        "cupboards": sorted(
            (entity.x, entity.y, mechanism.contents is None)
            for entity in game_map.entities if isinstance(entity, Fixture)
            if isinstance(mechanism := entity.mechanism, Cupboard)
        ),
    }


def _run_state(engine: Engine) -> dict[str, object]:
    return {
        "generation": [engine.game_world.seed, engine.game_world.generator_revision, engine.game_world.decoration_variant],
        "floor": engine.game_world.current_floor,
        "time": engine.time,
        "exterior_door": engine.game_world.base_tower.exterior_door,
        "maps": [_floor_state(floor) for floor in engine.game_world.tower],
        "visible": sha256(engine.game_map.visible.tobytes()).hexdigest(),
        "player": [engine.player.x, engine.player.y, engine.player.fighter.hp, engine.player.appearance.facing.value],
        "pack": [(item.name, engine.player.equipment.item_is_equipped(item)) for item in engine.player.inventory.items],
        "rng": engine.rng.bit_generator.state,
        "outcome": engine.outcome.value,
    }


def _frame(engine: Engine) -> str:
    with software_video():
        return _draw_frame(engine)


def _draw_frame(engine: Engine) -> str:
    window = new_window(960, 512)
    renderer = new_renderer(window, driver="software", vsync=0)
    game = SDLGame(renderer, graphics.build_ui_tileset(), 60, 32)
    game.draw(MainGameEventHandler(engine), Console(60, 32, order="F"))
    return sha256(renderer.read_pixels(format="RGB").tobytes()).hexdigest()


def _revisit_first_floor(engine: Engine) -> dict[str, object]:
    assert engine.perform_player_action(WaitAction(engine.player))
    after_turn = _run_state(engine)
    engine.game_world.go_to_prev_level()
    engine.update_fov()
    return {"after_turn": after_turn, "revisited": _run_state(engine)}


class SaveGameTests(TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "savegame.sav"

    def _small_run(self) -> Engine:
        engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        tiles = np.full((5, 5), Tile.FLOOR, dtype=object)
        engine.game_map = GameMap(engine, BaseMap(tiles, [], []))
        engine.player.place(2, 2, engine.game_map)
        engine.update_fov()
        return engine

    def test_continue_in_a_fresh_process_after_saving_on_a_landing(self) -> None:
        engine = new_game(seed=78, decoration_variant=3)
        first_floor = engine.game_map
        item = min(first_floor.items, key=lambda item:(item.x,item.y))
        engine.player.place(item.x,item.y)
        PickupAction(engine.player).perform()
        engine.update_fov()
        engine.player.fighter.hp -= 3
        engine.player.appearance.facing = Facing.RIGHT
        engine.game_world.go_to_next_level()
        engine.update_fov()
        assert engine.game_map.entry_location is not None
        self.assertEqual((engine.player.x, engine.player.y), engine.game_map.entry_location)
        confused = next(actor for actor in engine.game_map.actors if actor is not engine.player)
        confused.ai = ConfusedEnemy(confused, confused.ai, turns_remaining=3)

        expected_frame = _frame(engine)
        engine.game_map.show_attack(confused, engine.player, hit=True)
        engine.mouse_location = (11, 12)
        engine.player.appearance.frame = 1
        engine.player.appearance.frame_elapsed_ms = 123.0
        engine.save_as(self.path)
        expected = {"initial": _run_state(engine), "frame": expected_frame, **_revisit_first_floor(engine)}

        root = Path(__file__).resolve().parents[1]
        child = subprocess.run(
            [sys.executable, "-c", """
import json
import sys
from unittest.mock import patch
from tcod.event import KeyDown, KeySym, Modifier, Scancode
from input_handlers import MainGameEventHandler
from setup_game import MainMenu
from test_savegame import _frame, _revisit_first_floor, _run_state

with patch("setup_game.SAVE_FILENAME", sys.argv[1]):
    handler = MainMenu().handle_events(KeyDown(sym=KeySym.C, scancode=Scancode.UNKNOWN, mod=Modifier.NONE))
assert isinstance(handler, MainGameEventHandler)
engine = handler.engine
assert not engine.game_map.combat_effects
assert engine.game_map.last_animate_time is None
assert not engine.game_world.tower[0].visible.any()
assert engine.mouse_location == (0, 0)
assert engine.player.appearance.frame == 0
assert engine.player.appearance.frame_elapsed_ms == 0.0
assert engine.player.equipment.weapon in engine.player.inventory.items
assert all(item.parent is engine.player.inventory for item in engine.player.inventory.items)
report = {"initial": _run_state(engine), "frame": _frame(engine), **_revisit_first_floor(engine)}
print(json.dumps(report))
""", str(self.path)],
            cwd=root, env={**os.environ, "PYTHONPATH": os.pathsep.join((str(root / "src"), str(root / "tests")))},
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertEqual(json.loads(child.stdout), json.loads(json.dumps(expected)))

    def test_legacy_snapshot_loads_and_the_next_save_has_a_version(self) -> None:
        original = self._small_run()
        del original.game_map.floor_plan
        del original.game_map.furnished_rooms
        fixture = entity_factories.pantry_cupboard.spawn(original.game_map, 1, 1)
        legacy = lzma.compress(pickle.dumps(original))
        self.path.write_bytes(legacy)
        loaded = load_game(self.path)
        self.assertIsNone(loaded.game_map.floor_plan)
        self.assertFalse(loaded.game_map.furnished_rooms)
        self.assertFalse(loaded.game_map.furniture_at)
        self.assertEqual(sum(e.name == fixture.name for e in loaded.game_map.entities), 1)
        self.path.write_bytes(_HEADER.pack(_MAGIC, 1) + legacy)
        loaded_v1 = load_game(self.path)
        self.assertFalse(loaded_v1.game_map.furniture_at)
        self.path.write_bytes(legacy)
        self.assertEqual((loaded.player.x, loaded.player.y), (2, 2))
        self.assertEqual(self.path.read_bytes(), legacy)
        loaded.save_as(self.path)
        self.assertTrue(self.path.read_bytes().startswith(_HEADER.pack(_MAGIC, SAVE_VERSION)))

    def test_finished_outcomes_survive_reload(self) -> None:
        for outcome in (RunOutcome.VICTORY, RunOutcome.DEFEAT):
            with self.subTest(outcome=outcome):
                engine = self._small_run()
                if outcome is RunOutcome.VICTORY:
                    engine.win_game()
                else:
                    engine.player.fighter.hp = 0
                engine.save_as(self.path)
                self.assertIs(load_game(self.path).outcome, outcome)

    def test_continue_restores_a_pending_level_up(self) -> None:
        engine = new_game(seed=78)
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
            self.assertIn(f"Save version {future_version} is unsupported", handler.text)
            decode.assert_not_called()
        self.assertEqual(self.path.read_bytes(), data)

    def test_rejects_truncated_saves(self) -> None:
        self._small_run().save_as(self.path)
        data = self.path.read_bytes()
        for partial in (data[:3], data[:_HEADER.size], data[:-1]):
            with self.subTest(length=len(partial)):
                self.path.write_bytes(partial)
                with self.assertRaises(SaveError):
                    load_game(self.path)
                self.assertEqual(self.path.read_bytes(), partial)

    def test_failed_validation_or_interrupted_replacement_preserves_the_last_save(self) -> None:
        engine = self._small_run()
        engine.save_as(self.path)
        previous = self.path.read_bytes()
        engine.player.place(3, 3)

        with patch("savegame.pickle.dumps", return_value=pickle.dumps("not a game")):
            with self.assertRaises(SaveError):
                engine.save_as(self.path)
        self.assertEqual(self.path.read_bytes(), previous)

        with patch("savegame.os.replace", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                engine.save_as(self.path)
        self.assertEqual(self.path.read_bytes(), previous)
        last_player = load_game(self.path).player
        self.assertEqual((last_player.x, last_player.y), (2, 2))
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
