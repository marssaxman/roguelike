from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np
from tcod.event import KeyDown, KeySym, Modifier, Scancode
from tcod.sdl.render import Renderer
from tcod.tileset import Tileset

import maze.create
import opening_screen
import setup_game
from input_handlers import MainGameEventHandler
from maze.basemap import BaseMap, Tile
from maze.towermap import TowerMap
from tower_lab_scenarios import scenario
from tower_view import render_tower


def key(sym: KeySym) -> KeyDown:
    return KeyDown(scancode=Scancode.UNKNOWN, sym=sym, mod=Modifier.NONE)


class OpeningScreenTests(TestCase):
    def test_main_menu_fits_the_entire_background(self) -> None:
        backdrop = np.zeros((100, 160, 3), dtype=np.uint8)
        backdrop[:, :16] = (255, 0, 0)
        backdrop[:, -16:] = (0, 0, 255)
        setup_game._fit_menu_background.cache_clear()
        self.addCleanup(setup_game._fit_menu_background.cache_clear)
        with patch("setup_game.background_image", backdrop):
            pixels = setup_game._fit_menu_background(60, 32)

        self.assertEqual(pixels.shape, (64, 120, 3))
        # Fitting 160:100 into 120:64 leaves a nine-pixel margin on either side.
        np.testing.assert_array_equal(pixels[32, :9], 0)
        np.testing.assert_array_equal(pixels[32, -9:], 0)
        np.testing.assert_array_equal(pixels[32, 12], (255, 0, 0))
        np.testing.assert_array_equal(pixels[32, -13], (0, 0, 255))

    def test_new_game_draws_the_same_tower_once_and_enters_without_a_turn(self) -> None:
        menu = setup_game.MainMenu(decoration_variant=3)
        with (
            patch("generation_seeds.randbits", return_value=42) as choose,
            patch("maze.create.tower", wraps=maze.create.tower) as generate,
            patch("opening_screen.render_tower", return_value=np.zeros((2, 3, 4), dtype=np.uint8)) as render,
            patch("setup_game.print", create=True) as terminal,
        ):
            opening = menu.handle_events(key(KeySym.N))
            assert isinstance(opening, opening_screen.OpeningScreen)
            engine = opening._engine
            choose.assert_called_once_with(32)
            terminal.assert_called_once_with("Tower seed 42")
            self.assertEqual(engine.message_log.messages[0].plain_text, terminal.call_args.args[0])
            rng_state = deepcopy(engine.rng.bit_generator.state)
            renderer = Mock(spec=Renderer, output_size=(960, 512))
            renderer.upload_texture.side_effect = lambda pixels: Mock(width=pixels.shape[1], height=pixels.shape[0])
            tileset = Tileset(16, 16)

            opening.draw(renderer, tileset)
            generate.assert_not_called()
            renderer.copy.assert_called_once()
            self.assertIs(opening.advance(), opening)
            self.assertTrue(opening.loading)
            self.assertEqual(engine.game_world.seed, 42)
            self.assertEqual(engine.game_world.decoration_variant, 3)
            tower = engine.game_world.tower
            self.assertFalse(tower)
            opening.draw(renderer, tileset)
            self.assertIs(opening.advance(), opening)
            self.assertEqual(len(tower), 1)
            opening.draw(renderer, tileset)
            self.assertEqual(renderer.upload_texture.call_count, 2)
            while opening.loading:
                self.assertIs(opening.advance(), opening)
            self.assertEqual(len(tower), maze.create.TOWER_STORIES)
            opening.draw(renderer, tileset)
            renderer.output_size = (600, 800)
            opening.draw(renderer, tileset)
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(render.call_count, 1)
            self.assertIs(render.call_args.args[0], engine.game_world.base_tower)
            self.assertIsNone(render.call_args.kwargs["background"])
            self.assertEqual(renderer.upload_texture.call_count, 4)

            with patch.object(engine, "perform_player_action") as action:
                self.assertIs(opening.handle_events(key(KeySym.PERIOD)), opening)
                gameplay = opening.handle_events(key(KeySym.RETURN))
            action.assert_not_called()
            assert isinstance(gameplay, MainGameEventHandler)
            self.assertIs(gameplay.engine, engine)
            self.assertIs(engine.game_map, tower[0])
            self.assertEqual(engine.game_world.current_floor, 1)
            self.assertEqual((engine.player.x, engine.player.y), tower[0].base_map.entry)
            self.assertEqual(engine.rng.bit_generator.state, rng_state)

    def test_early_enter_waits_for_completion_and_escape_can_still_cancel(self) -> None:
        menu = setup_game.MainMenu()
        levels = [scenario("table-large") for _ in range(maze.create.TOWER_STORIES)]
        levels[-1].exit = None
        for cancel in (False, True):
            engine, steps = setup_game.start_game(seed=42, decoration_variant=0, print_seed=False, household_floor=None)
            opening = opening_screen.OpeningScreen(engine, steps, "Hey!", menu, setup_game.background_image)
            self.assertIs(opening.handle_events(key(KeySym.RETURN)), opening)
            with (
                patch("maze.create.tower", return_value=TowerMap(levels, (1, 0))),
                patch("opening_screen.render_tower", return_value=np.zeros((2, 3, 4), dtype=np.uint8)),
            ):
                for number in range(len(levels) + 1):
                    self.assertIs(opening.advance(), opening)
                    self.assertEqual(opening._completed, number)

            # The full bar must leave one input pass after all setup has finished.
            self.assertTrue(opening.loading)
            self.assertEqual(engine.game_world.current_floor, 1)
            self.assertTrue(engine.game_map.visible[engine.player.x, engine.player.y])
            self.assertIsNotNone(engine.player.equipment.armor)
            self.assertIsNotNone(engine.player.equipment.weapon)
            self.assertIs(opening.handle_events(key(KeySym.PERIOD)), opening)
            self.assertEqual(engine.time, 0)
            if cancel:
                self.assertIs(opening.handle_events(key(KeySym.ESCAPE)), menu)
            else:
                gameplay = opening.advance()
                assert isinstance(gameplay, MainGameEventHandler)
                self.assertIs(gameplay.engine, engine)

    def test_entrance_wall_sets_the_rotation_even_off_center(self) -> None:
        tiles = np.full((8, 12), Tile.VOID, dtype=object)
        tiles[1:7, 1:5] = Tile.WALL
        tiles[2:6, 2:4] = Tile.FLOOR
        ground = BaseMap(tiles, [], [])

        for entry_y, rotation in ((1, 2), (4, 0)):
            with self.subTest(entry_y=entry_y):
                ground.entry = (3, 2 if entry_y == 1 else 3)
                tower = TowerMap([ground], (3, entry_y))
                portrait = render_tower(tower, (192, 144))
                expected = render_tower(tower, (192, 144), rotation=rotation)
                np.testing.assert_array_equal(portrait, expected)
                self.assertTrue(np.all(portrait == (22, 27, 35), axis=-1).any())

        overlay = render_tower(TowerMap([ground], (3, 4)), (192, 144), background=None)
        self.assertEqual(overlay.shape, (144, 192, 4))
        self.assertEqual(overlay[0, 0, 3], 0)
        self.assertTrue((overlay[..., 3] == 255).any())

    def test_recessed_entrance_keeps_fixed_projection(self) -> None:
        # Both wings extend past the entrance, with the west wing reaching farther.
        tiles = np.full((9, 9), Tile.VOID, dtype=object)
        tiles[1:8, 3:8] = Tile.WALL
        tiles[1:3, :3] = Tile.WALL
        tiles[6:8, 1:3] = Tile.WALL
        tiles[2:7, 4:7] = Tile.FLOOR
        ground = BaseMap(tiles, [], [])
        ground.entry = (4, 4)
        tower = TowerMap([ground], (4, 3))

        for size, cut in (((240, 144), None), ((144, 240), 1)):
            with self.subTest(size=size, cut=cut):
                portrait = render_tower(tower, size, cut=cut)
                expected = render_tower(tower, size, cut=cut, rotation=2)
                np.testing.assert_array_equal(portrait, expected)
