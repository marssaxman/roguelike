from collections.abc import Iterator
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import tcod
from tcod.event import MouseButton, MouseButtonDown, MouseMotion, Point
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

import entity_factories
import graphics
from input_handlers import (
    CharacterScreenEventHandler, EventHandler, GameOverEventHandler, HistoryViewer,
    InventoryHandler, LevelUpEventHandler, LookHandler, MainGameEventHandler,
)
from map_painter import paint_terrain
from maze.basemap import Tile
from sdl_game import SDLGame
from setup_game import new_game


def reference_views() -> Iterator[tuple[str, EventHandler]]:
    engine = new_game(seed=42)
    for floor in (1, 8, 9, 10):
        while engine.game_world.current_floor < floor:
            engine.game_world.go_to_next_level()
            engine.update_fov()
        if floor != 1:
            engine.game_map.explored[:] = True
        yield f"42 floor {floor}", MainGameEventHandler(engine)
        if floor in (1, 8):
            yield f"42 inventory {floor}", InventoryHandler(engine)

    engine = new_game(seed=78)
    yield "78 entrance", MainGameEventHandler(engine)
    game_map = engine.game_map
    kitchen_id = next(room_id for room_id, plan in game_map.room_plans.items() if plan.role == "kitchen")
    kitchen = next(room for room in game_map.base_map.rooms if room.id == kitchen_id)
    target = next(position for position in sorted(kitchen.tiles())
                  if game_map.get_blocking_entity_at_location(*position) is None)
    engine.player.place(*target)
    engine.update_fov()
    game_map.explored[:] = True
    yield "78 kitchen", MainGameEventHandler(engine)


class SDLGameTests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        lib = tcod.lib
        if not lib.SDL_WasInit(lib.SDL_INIT_VIDEO):
            hint = b"SDL_VIDEO_DRIVER"
            previous = lib.SDL_GetHint(hint)
            if previous == tcod.ffi.NULL:
                cls.addClassCleanup(lib.SDL_ResetHint, hint)
            else:
                cls.addClassCleanup(lib.SDL_SetHint, hint, tcod.ffi.string(previous))
            lib.SDL_SetHint(hint, b"dummy")
            if not lib.SDL_InitSubSystem(lib.SDL_INIT_VIDEO):
                raise RuntimeError(tcod.ffi.string(lib.SDL_GetError()).decode())
            cls.addClassCleanup(lib.SDL_QuitSubSystem, lib.SDL_INIT_VIDEO)

    def setUp(self) -> None:
        self.window = new_window(960, 512, flags=tcod.lib.SDL_WINDOW_HIDDEN)
        self.renderer = new_renderer(self.window, driver="software", vsync=0)
        self.ui_tileset = graphics.build_ui_tileset()
        self.game = SDLGame(self.renderer, self.ui_tileset, 60, 32)
        self.console = tcod.console.Console(60, 32, order="F")

    def tearDown(self) -> None:
        del self.game, self.renderer, self.window

    def reference_tileset(self) -> tcod.tileset.Tileset:
        tileset = graphics.build_console_tileset()
        graphics.set_render_tileset(tileset)
        return tileset

    def assert_frame_matches(self, handler: EventHandler, reference: tcod.tileset.Tileset) -> None:
        with patch("game_map.time.monotonic", return_value=100.0):
            self.console.clear()
            handler.on_render(self.console)
            expected = reference.render(self.console)[:, :, :3]
            self.game.draw(handler, self.console)
        actual = self.renderer.read_pixels(format="RGB")
        np.testing.assert_array_equal(actual, expected)

    def test_reference_views_match_the_console_renderer(self) -> None:
        reference = self.reference_tileset()
        for label, handler in reference_views():
            with self.subTest(scene=label):
                self.assert_frame_matches(handler, reference)

    def test_modal_panels_composite_over_the_map(self) -> None:
        reference = self.reference_tileset()
        engine = new_game(seed=42)
        for handler_type in (CharacterScreenEventHandler, LevelUpEventHandler, HistoryViewer, GameOverEventHandler):
            with self.subTest(handler=handler_type.__name__):
                self.assert_frame_matches(handler_type(engine), reference)

    def test_split_closed_door_items_under_player_and_remembered_fixture(self) -> None:
        engine = new_game(seed=78)
        game_map = engine.game_map
        view = game_map.prepare_viewport(60, 25)
        player_cell = engine.player.x, engine.player.y
        terrain = paint_terrain(game_map.base_map, game_map.room_styles)
        self.assertTrue(any(
            cell.door is not None and cell.right is not None
            and cell.base.material != cell.right.material and game_map.visible[position]
            for position, cell in terrain.items()
        ))
        handler = MainGameEventHandler(engine)
        reference = self.reference_tileset()
        self.assert_frame_matches(handler, reference)
        without_items = self.renderer.read_pixels(format="RGB")

        entity_factories.ration.spawn(game_map, *player_cell)
        entity_factories.health_potion.spawn(game_map, *player_cell)
        self.assert_frame_matches(handler, reference)
        with_items = self.renderer.read_pixels(format="RGB")
        col, row = game_map.translate_to_window(player_cell)
        cell_pixels = np.s_[row * 16:(row + 1) * 16, col * 16:(col + 1) * 16]
        self.assertTrue(np.any(without_items[cell_pixels] != with_items[cell_pixels]))

        remembered = next(
            (x, y) for x, y in terrain
            if view.contains(x, y) and not game_map.visible[x, y] and game_map.base_map.tiles[x, y] == Tile.FLOOR
        )
        game_map.explored[remembered] = True
        self.assert_frame_matches(handler, reference)
        background = self.renderer.read_pixels(format="RGB")
        entity_factories.rat.spawn(game_map, *remembered)
        self.assert_frame_matches(handler, reference)
        np.testing.assert_array_equal(self.renderer.read_pixels(format="RGB"), background)
        entity_factories.pantry_cupboard.spawn(game_map, *remembered)
        self.assert_frame_matches(handler, reference)
        self.assertTrue(np.any(self.renderer.read_pixels(format="RGB") != background))

    def test_multiple_castles_reuse_atlases_without_map_glyphs(self) -> None:
        self.assertTrue(all(key < graphics.PUA_BEGIN or key > graphics.PUA_END for key in self.ui_tileset))
        with (
            patch.object(graphics, "_console_glyphs", side_effect=AssertionError("SDL requested map glyphs")),
            patch.object(graphics, "_alloc", side_effect=AssertionError("SDL allocated a map glyph")),
        ):
            for seed in (0, 4, 22):
                engine = new_game(seed=seed)
                rng_state = deepcopy(engine.rng.bit_generator.state)
                for floor in engine.game_world.tower:
                    engine.game_map = floor
                    floor.explored[:] = True
                    handler = MainGameEventHandler(engine)
                    self.game.draw(handler, self.console)
                    atlases = dict(self.game._atlases)
                    self.game.draw(handler, self.console)
                    self.assertEqual(self.game._atlases, atlases)
                self.assertEqual(engine.rng.bit_generator.state, rng_state)

    def test_combat_markers_use_reusable_textures_and_expire(self) -> None:
        engine = new_game(seed=78)
        game_map = engine.game_map
        handler = MainGameEventHandler(engine)
        x, y = engine.player.x, engine.player.y
        key = (x, y, 1, 0)
        game_map.combat_effects[key] = (100.0, True)
        self.assertTrue(game_map.visible[x, y])
        with patch("game_map.time.monotonic", return_value=100.01):
            self.game.draw(handler, self.console)
            col, row = game_map.translate_to_window((x, y))
            pixel = self.renderer.read_pixels(format="RGB")[row * 16 + 8, col * 16 + 12]
            np.testing.assert_array_equal(pixel, (255, 245, 184))
            textures = dict(self.game._markers)
            self.game.draw(handler, self.console)
            self.assertEqual(self.game._markers, textures)
        with patch("game_map.time.monotonic", return_value=100.25):
            self.game.draw(handler, self.console)
        self.assertNotIn(key, game_map.combat_effects)

    def test_picking_matches_scrolled_map_and_ignores_padding_and_hud(self) -> None:
        self.window.size = (1200, 720)
        engine = new_game(seed=78)
        look = LookHandler(engine)
        self.game.draw(look, self.console)
        # At native scale the 960 by 512 presentation starts at (120, 104).
        col, row = engine.game_map.translate_to_window((engine.player.x, engine.player.y))
        point = Point(120.0 + col * 16 + 8, 104.0 + row * 16 + 8)
        move = MouseMotion(position=point)
        converted = self.game.convert_event(move, engine.game_map)
        self.assertIsInstance(converted, MouseMotion)
        assert isinstance(converted, MouseMotion)
        self.assertEqual(converted.integer_position, (col, row))
        self.assertEqual(move.position, point)

        click = MouseButtonDown(position=point, button=MouseButton.LEFT)
        converted_click = self.game.convert_event(click, engine.game_map)
        assert converted_click is not None
        self.assertIsInstance(look.handle_events(converted_click), MainGameEventHandler)
        for invalid in (Point(119.0, point.y), Point(125.0, point.y), Point(point.x, 104.0 + 25 * 16)):
            self.assertIsNone(self.game.convert_event(MouseMotion(position=invalid), engine.game_map))
        engine.game_world.go_to_next_level()
        self.assertIsNone(self.game.convert_event(click, engine.game_map))
