from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import call, patch

import numpy as np
import tcod
from tcod.console import Console
from tcod.event import Event, KeyDown, KeySym, Modifier, Quit, Scancode

from engine import Engine, RunOutcome
from display_preferences import DisplayPreferences
import entity_factories
from game_map import GameMap
from game_world import GameWorld
from graphics import AlarmEffect
from input_handlers import EventHandler, GameOverEventHandler, PopupMessage
import main
from maze.basemap import BaseMap, Tile
from maze.towermap import TowerMap
from savegame import SAVE_VERSION, _HEADER, _MAGIC, load_game
from sdl_game import SDLGame
from sdl_support import software_video
from setup_game import ControlsScreen, MainMenu


def key(sym: KeySym, *, repeat: bool = False) -> KeyDown:
    return KeyDown(sym=sym, scancode=Scancode.UNKNOWN, mod=Modifier.NONE, repeat=repeat)


def small_run() -> Engine:
    """A small saveable castle for exercising the real launcher and actions."""
    engine = Engine(deepcopy(entity_factories.player), rng=np.random.default_rng(42))
    tiles = np.full((7, 7), Tile.WALL, dtype=object)
    tiles[1:-1, 1:-1] = Tile.FLOOR
    base = BaseMap(tiles, [], [])
    base.entry = (3, 5)
    door = (3, 6)
    game_map = GameMap(engine, base)
    entity_factories.door_outside.spawn(game_map, *door)
    world = GameWorld.__new__(GameWorld)
    world.engine = engine
    world.seed = 42
    world.decoration_variant = 3
    world.current_floor = 1
    world.tower = [game_map]
    world.base_tower = TowerMap([base], door)
    engine.game_world = world
    world.go_to_starting_level()
    engine.update_fov()
    return engine


class GameSessionTests(TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "savegame.sav"
        self.config_path = Path(directory.name) / "config/bobs-insanity/display.json"
        config = patch("main.preferences_path", return_value=self.config_path)
        config.start()
        self.addCleanup(config.stop)

    def launch(self, events: list[Event]) -> None:
        batches = [iter((event,)) for event in events]
        with (
            software_video(),
            patch("main.SAVE_FILENAME", str(self.path)),
            patch("setup_game.SAVE_FILENAME", self.path),
            patch("tcod.event.wait", side_effect=[*batches, KeyboardInterrupt("Unexpected extra frame")]),
        ):
            main.main(seed=42, decoration_variant=3)

    def prepare_ending(self, outcome: RunOutcome) -> tuple[Engine, KeyDown]:
        engine = small_run()
        if outcome is RunOutcome.DEFEAT:
            entity_factories.orc.spawn(engine.game_map, 2, 5)
            engine.player.fighter.hp = 1
            finish = key(KeySym.PERIOD)
        else:
            self.assertTrue(engine.player.inventory.add(deepcopy(entity_factories.amulet_of_yendor)))
            finish = key(KeySym.DOWN)
        engine.save_as(self.path)
        return engine, finish

    def test_warning_alone_keeps_redrawing_without_advancing_time(self) -> None:
        engine = small_run()
        actor = entity_factories.soldier.spawn(engine.game_map, 3, 4)
        timeouts: list[float] = []
        with patch("game_map.time.monotonic", return_value=100.) as clock:
            engine.game_map.show_alarm(actor, AlarmEffect.WARNING)

            def wait(*, timeout: float) -> list[Event]:
                timeouts.append(timeout)
                if len(timeouts) == 1:
                    return [key(KeySym.N)]
                if len(timeouts) == 2:
                    return [key(KeySym.RETURN)]
                if len(timeouts) == 3:
                    clock.return_value = 100.6
                    return []
                return [key(KeySym.Q)]

            with (software_video(), patch("main.SAVE_FILENAME", str(self.path)),
                  patch("setup_game.start_game", return_value=(engine, iter(()))),
                  patch("tcod.event.wait", side_effect=wait), self.assertRaises(SystemExit)):
                main.main(seed=42)
        self.assertEqual(timeouts, [0.3, 0, 0.04, 0.3])
        self.assertEqual(engine.time, 0)
        self.assertFalse(engine.game_map.alarm_effects)

    def test_completed_game_returns_to_menu_and_starts_another_run(self) -> None:
        draw = SDLGame.draw
        for outcome, dismiss in ((RunOutcome.VICTORY, KeySym.Q), (RunOutcome.DEFEAT, KeySym.ESCAPE)):
            with self.subTest(outcome=outcome, dismiss=dismiss):
                engine, finish = self.prepare_ending(outcome)
                next_engine = small_run()
                terminal_frames = []

                def record_frame(game: SDLGame, handler: EventHandler, console: Console) -> None:
                    draw(game, handler, console)
                    if isinstance(handler, GameOverEventHandler):
                        self.assertIs(handler.engine, engine)
                        self.assertIs(engine.outcome, outcome)
                        self.assertFalse(self.path.exists())
                        title = "".join(chr(ch) for ch in console.ch[:, 0])
                        controls = "".join(chr(ch) for ch in console.ch[:20, -1])
                        self.assertIn(outcome.name.title(), title)
                        self.assertIn("[Q/Esc] Main menu", controls)
                        terminal_frames.append((engine.player.x, engine.player.y, engine.player.fighter.hp))

                with (
                    patch("setup_game.start_game", side_effect=[(engine, iter(())), (next_engine, iter(()))]) as create,
                    patch.object(SDLGame, "draw", autospec=True, side_effect=record_frame),
                    self.assertRaises(SystemExit) as exit_game,
                ):
                    self.launch([
                        key(KeySym.N), key(KeySym.RETURN), finish, key(KeySym.UP),
                        key(dismiss), key(dismiss, repeat=True), key(KeySym.C), key(KeySym.SPACE), key(KeySym.N),
                        key(KeySym.RETURN), key(KeySym.Q),
                    ])
                self.assertIsNone(exit_game.exception.code)
                self.assertGreaterEqual(len(terminal_frames), 2)
                self.assertEqual(len(set(terminal_frames)), 1)
                expected = call(seed=42, decoration_variant=3, print_seed=True, household_floor=None)
                self.assertEqual(create.call_args_list, [expected, expected])
                self.assertIs(load_game(self.path).outcome, RunOutcome.IN_PROGRESS)

    def test_window_close_exits_a_completed_game_without_a_save(self) -> None:
        for outcome in (RunOutcome.VICTORY, RunOutcome.DEFEAT):
            with self.subTest(outcome=outcome):
                engine, finish = self.prepare_ending(outcome)
                with patch("setup_game.start_game", return_value=(engine, iter(()))), self.assertRaises(SystemExit):
                    self.launch([key(KeySym.N), key(KeySym.RETURN), finish, Quit()])
                self.assertIs(engine.outcome, outcome)
                self.assertFalse(self.path.exists())

    def test_active_continue_saves_on_all_exit_controls(self) -> None:
        for exit_event in (key(KeySym.Q), key(KeySym.ESCAPE), Quit()):
            with self.subTest(exit_event=exit_event):
                small_run().save_as(self.path)
                with self.assertRaises(SystemExit):
                    self.launch([key(KeySym.C), key(KeySym.UP), exit_event])
                restored = load_game(self.path)
                self.assertIs(restored.outcome, RunOutcome.IN_PROGRESS)
                self.assertEqual((restored.player.x, restored.player.y), (3, 4))

    def test_display_preferences_follow_new_games_continue_and_restart(self) -> None:
        frames = []
        games: list[SDLGame] = []
        draw = SDLGame.draw

        def record_frame(game: SDLGame, handler: EventHandler, console: Console) -> None:
            draw(game, handler, console)
            if not games or games[-1] is not game:
                games.append(game)
            window = tcod.lib.SDL_GetRenderWindow(game.renderer.p)
            fullscreen = bool(tcod.lib.SDL_GetWindowFlags(window) & tcod.lib.SDL_WINDOW_FULLSCREEN)
            frames.append((game._zoomed, fullscreen, handler.engine.time))
            assert game._map is not None
            width, height = game.renderer.output_size
            base_size = 16 * max(1, min(width // 960, height // 512))
            self.assertEqual(game._map.cell_px, base_size * (2 if game._zoomed else 1))

        with (
            patch("setup_game.start_game", return_value=(small_run(), iter(()))),
            patch.object(SDLGame, "draw", autospec=True, side_effect=record_frame),
        ):
            with self.assertRaises(SystemExit):
                self.launch([
                    key(KeySym.N), key(KeySym.RETURN), key(KeySym.F10),
                    key(KeySym.F10, repeat=True), key(KeySym.F11),
                    key(KeySym.F11, repeat=True), key(KeySym.Q),
                ])
            self.assertEqual(frames, [(True, True, 0), (False, True, 0), (False, True, 0),
                                      (False, False, 0), (False, False, 0)])
            self.assertEqual(DisplayPreferences.load(self.config_path), DisplayPreferences(1, False))
            frames.clear()

            with self.assertRaises(SystemExit):
                self.launch([key(KeySym.C), key(KeySym.F10), key(KeySym.Q)])
            self.assertEqual(frames, [(False, False, 0), (True, False, 0)])
            self.assertEqual(DisplayPreferences.load(self.config_path), DisplayPreferences(2, False))
            frames.clear()

            previous = self.path.read_bytes()
            with self.assertRaises(SystemExit):
                self.launch([key(KeySym.F11), key(KeySym.F11, repeat=True), key(KeySym.Q)])
            self.assertEqual(self.path.read_bytes(), previous)
            self.assertEqual(DisplayPreferences.load(self.config_path), DisplayPreferences(2, True))

            with self.assertRaises(SystemExit):
                self.launch([key(KeySym.C), key(KeySym.Q)])
            self.assertEqual(frames, [(True, True, 0)])
            self.assertEqual(load_game(self.path).time, 0)
            for game in games:
                self.assertIsNone(game.ui)
                self.assertFalse(game._atlases)
                self.assertFalse(game._markers)

    def test_cancel_new_game_preview_preserves_a_previous_save(self) -> None:
        small_run().save_as(self.path)
        previous = self.path.read_bytes()
        with patch("maze.create.tower") as generate, self.assertRaises(SystemExit):
            self.launch([key(KeySym.N), key(KeySym.ESCAPE), Quit()])
        generate.assert_not_called()
        self.assertEqual(self.path.read_bytes(), previous)

    def test_new_run_replaces_an_incompatible_save_on_quit(self) -> None:
        self.path.write_bytes(_HEADER.pack(_MAGIC, SAVE_VERSION + 1))
        with patch("setup_game.start_game", return_value=(small_run(), iter(()))), self.assertRaises(SystemExit):
            self.launch([key(KeySym.N), key(KeySym.RETURN), key(KeySym.PERIOD), key(KeySym.Q)])
        self.assertEqual(load_game(self.path).time, 100)

    def test_selected_floor_uses_a_separate_developer_save(self) -> None:
        small_run().save_as(self.path)
        previous = self.path.read_bytes()
        developer = self.path.with_name("developer.sav")
        with (software_video(), patch("main.DEVELOPER_SAVE_FILENAME", str(developer)),
              patch("main.SAVE_FILENAME", str(self.path)),
              patch("setup_game.start_game", return_value=(small_run(), iter(()))) as create,
              patch("tcod.event.wait", side_effect=[[key(KeySym.N)], [key(KeySym.RETURN)], [key(KeySym.Q)]]),
              self.assertRaises(SystemExit)):
            main.main(seed=42, household_floor=8)
        create.assert_called_once_with(seed=42, decoration_variant=0, print_seed=True, household_floor=8)
        self.assertEqual(load_game(developer).game_world.seed, 42)
        self.assertEqual(self.path.read_bytes(), previous)

    def test_controls_reference_can_be_viewed_without_starting_a_run(self) -> None:
        small_run().save_as(self.path)
        previous = self.path.read_bytes()
        frames = []
        render = ControlsScreen.on_render

        def record_frame(handler: ControlsScreen, console: Console) -> None:
            render(handler, console)
            rows = ["".join(chr(ch) for ch in console.ch[:, y]) for y in range(console.height)]
            self.assertIn("[Q/Esc] Main menu", rows[-3])
            self.assertIn("Controls", rows[1])
            self.assertIn("Movement", rows[3])
            content = "\n".join(rows[3:-3])
            for label in (
                "PageDown", "pass residents", "Ctrl + direction", "A: target an attack", "Shift + wait key", "Z: pick up", "E: open inventory",
                "/: look around", "C: character information", "V: message history",
                "F10: toggle map zoom", "F11: toggle fullscreen", "Q/Esc: save and quit",
                "Enter/click", "A: use", "D: drop",
            ):
                self.assertIn(label, content)
            for _, lines in handler.SECTIONS:
                for line in lines:
                    self.assertLessEqual(len(line), console.width - 4)
            frames.append(rows)

        with (
            patch("setup_game.start_game") as create,
            patch("setup_game.load_game") as load,
            patch.object(ControlsScreen, "on_render", autospec=True, side_effect=record_frame),
            self.assertRaises(SystemExit),
        ):
            self.launch([
                key(KeySym.H), key(KeySym.F11), key(KeySym.Q), key(KeySym.Q, repeat=True),
                key(KeySym.H), key(KeySym.ESCAPE), key(KeySym.ESCAPE, repeat=True), key(KeySym.Q),
            ])
        self.assertEqual(len(frames), 3)
        self.assertTrue(all(frame == frames[0] for frame in frames))
        create.assert_not_called()
        load.assert_not_called()
        self.assertEqual(self.path.read_bytes(), previous)

    def test_continue_rejects_and_cleans_up_terminal_snapshots(self) -> None:
        for outcome in (RunOutcome.VICTORY, RunOutcome.DEFEAT):
            with self.subTest(outcome=outcome):
                engine = small_run()
                if outcome is RunOutcome.VICTORY:
                    engine.win_game()
                else:
                    engine.player.fighter.hp = 0
                engine.save_as(self.path)
                menu = MainMenu()
                with patch("setup_game.SAVE_FILENAME", self.path):
                    for _ in range(2):
                        result = menu.handle_events(key(KeySym.C))
                        assert isinstance(result, PopupMessage)
                        self.assertEqual(result.text, "No saved game to load.")
                        self.assertIs(result.parent, menu)
                self.assertFalse(self.path.exists())

    def test_rest_cancellation_discards_buffered_commands_and_held_repeats(self) -> None:
        engine = small_run()
        engine.player.fighter.hp -= 2
        engine.save_as(self.path)
        rest = KeyDown(sym=KeySym.PERIOD, scancode=Scancode.PERIOD, mod=Modifier.SHIFT)
        batches = (
            (key(KeySym.C),), (rest,), (), (key(KeySym.UP), key(KeySym.LEFT)),
            (key(KeySym.UP, repeat=True),), (key(KeySym.Q),),
        )
        with (
            software_video(),
            patch("main.SAVE_FILENAME", str(self.path)),
            patch("setup_game.SAVE_FILENAME", self.path),
            patch("tcod.event.wait", side_effect=[*(iter(batch) for batch in batches), KeyboardInterrupt()]),
            self.assertRaises(SystemExit),
        ):
            main.main()
        restored = load_game(self.path)
        self.assertEqual(restored.time, 200)
        self.assertEqual(restored.player.rest_ticks, 200)
        self.assertEqual((restored.player.x, restored.player.y), (3, 5))

    def test_window_close_while_resting_saves_partial_progress(self) -> None:
        engine = small_run()
        engine.player.fighter.hp -= 2
        engine.save_as(self.path)
        rest = KeyDown(sym=KeySym.PERIOD, scancode=Scancode.PERIOD, mod=Modifier.SHIFT)
        with self.assertRaises(SystemExit):
            self.launch([key(KeySym.C), rest, Quit()])
        restored = load_game(self.path)
        self.assertEqual(restored.time, 100)
        self.assertEqual(restored.player.rest_ticks, 100)

    def test_exception_after_defeat_clears_resume_slot(self) -> None:
        engine, finish = self.prepare_ending(RunOutcome.DEFEAT)

        def interrupt_after_defeat() -> None:
            engine.player.fighter.hp = 0
            raise KeyboardInterrupt("Interrupted during terminal turn")

        with (
            patch("setup_game.start_game", return_value=(engine, iter(()))),
            patch.object(engine, "handle_enemy_turns", side_effect=interrupt_after_defeat),
            self.assertRaisesRegex(KeyboardInterrupt, "Interrupted during terminal turn"),
        ):
            self.launch([key(KeySym.N), key(KeySym.RETURN), finish])
        self.assertFalse(self.path.exists())
