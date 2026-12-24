from collections.abc import Iterator
from copy import deepcopy
from dataclasses import replace
from functools import cache
from hashlib import sha256
import pickle
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from numpy.typing import NDArray
import tcod
from tcod.event import KeyDown, KeySym, Modifier, MouseButton, MouseButtonDown, MouseMotion, Point, Scancode
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

import color
import entity_factories
import graphics
from art_ids import Facing, SpriteId
from art_pack import BUNDLED, Frame, Sheet, load_atlas
from input_handlers import (
    AreaRangedAttackHandler, AttackTargetingHandler, BaseEventHandler, CharacterScreenEventHandler, EventHandler, GameOverEventHandler, HistoryViewer,
    InventoryHandler, LevelUpEventHandler, LookHandler, MainGameEventHandler, SingleRangedAttackHandler,
)
from map_painter import paint_terrain
from maze.basemap import Tile
from sdl_game import MapPresentation, SDLGame
from sdl_support import software_video
from setup_game import new_game


def key_press(sym: KeySym) -> KeyDown:
    return KeyDown(sym=sym, scancode=Scancode.UNKNOWN, mod=Modifier.NONE)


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
    furnished = max(game_map.furnished_rooms.values(), key=lambda room:len(room.placements))
    room = next(room for room in game_map.base_map.rooms if room.id == furnished.room_id)
    target = next(position for position in sorted(room.tiles())
                  if game_map.walkable[position] and game_map.get_blocking_entity_at_location(*position) is None)
    engine.player.place(*target)
    engine.update_fov()
    game_map.explored[:] = True
    yield "78 furnished room", MainGameEventHandler(engine)



class SDLGameTests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        video = software_video()
        video.__enter__()
        cls.addClassCleanup(video.__exit__, None, None, None)

    def setUp(self) -> None:
        self.window = new_window(960, 512, flags=tcod.lib.SDL_WINDOW_HIDDEN)
        self.renderer = new_renderer(self.window, driver="software", vsync=0)
        self.ui_tileset = graphics.build_ui_tileset()
        self.game = SDLGame(self.renderer, self.ui_tileset, 60, 32)
        self.console = tcod.console.Console(60, 32, order="F")

    def tearDown(self) -> None:
        del self.game, self.renderer, self.window

    def layout(self, game: SDLGame) -> MapPresentation:
        assert game._map is not None
        return game._map

    def assert_reference_frame(self, handler: EventHandler, digest: str) -> None:
        with patch("game_map.time.monotonic", return_value=100.0):
            self.game.draw(handler, self.console)
        pixels = self.renderer.read_pixels(format="RGB")
        self.assertEqual(sha256(pixels.tobytes()).hexdigest(), digest)

    def test_reference_views(self) -> None:
        # Generator revision 6 adds guard stations and changes a floor-8 resident position.
        digests = {
            "42 floor 1": "c9b2ddb83c7a49c229ddaafd7f190b0799d711d8a61efe5848f63d7aa72276c8",
            "42 inventory 1": "dc7562d189c33498adf9eb1059f1aa8daa78bcc3fc63f78e84731b6c3cc4dea7",
            "42 floor 8": "f84131be261867fb2e03f74be22aa34289361c86d6c146331377b37050e85650",
            "42 inventory 8": "b9c5248e48da00fec72f39c7ab7a436fb2c9fa3a52d755aa167bdd7ff0095762",
            "42 floor 9": "b6fe3c518865266cc26a71af59c077dd07a765c3758217a8a6a49f5693cb7629",
            "42 floor 10": "9b877bdc5524d02783af91c256afd1333678eecf1d5240d4b5169435196c599a",
            "78 entrance": "beaaa16333ab2cf3c1714e761f400ac36add88f80a9757de991437903eb92850",
            "78 furnished room": "36a6545198d71ab8dea4db55e6e555d1d9d904b71079d97d5ea2c2cb32dde45f",
        }
        for label, handler in reference_views():
            with self.subTest(scene=label):
                self.assert_reference_frame(handler, digests[label])

    def test_modal_panels_composite_over_the_map(self) -> None:
        engine = new_game(seed=42)
        for handler_type, digest in (
            (CharacterScreenEventHandler, "e05d3bfdad9babf418cded0bbacaa7f836564182fba56ce0f1e560e439971f79"),
            (LevelUpEventHandler, "bb9eb38deb4ee9ba7ffca7c5ad05a26e7d35241195cb59e861d635cb1e509e90"),
            (HistoryViewer, "d35d778d48844fd267fe5ff9eff04e2773c582a096fb4c479332dff4a0687c6d"),
            (GameOverEventHandler, "3c99ef33b99a7d1f28498ef795dbeb734c5588d4ac5816cd7eababceb7b51b22"),
        ):
            with self.subTest(handler=handler_type.__name__):
                self.assert_reference_frame(handler_type(engine), digest)

    def test_split_closed_door_items_under_player_and_remembered_fixture(self) -> None:
        engine = new_game(seed=0)
        game_map = engine.game_map
        player_cell = engine.player.x, engine.player.y
        terrain = paint_terrain(game_map.base_map, game_map.room_styles)
        self.assertTrue(any(
            cell.door is not None and cell.right is not None
            and cell.base.material != cell.right.material and game_map.visible[position]
            for position, cell in terrain.items()
        ))
        handler = MainGameEventHandler(engine)
        self.assert_reference_frame(handler, "e344a5e103de93b779cc3f0a63748294fb53ad91121d4c9696efd35bc0b69a64")
        layout = self.layout(self.game)
        rect = layout.cell_rect(*player_cell)
        without_items = self.renderer.read_pixels(rect=rect, format="RGB")

        with patch("game_map.time.monotonic", return_value=100.0):
            entity_factories.ration.spawn(game_map, *player_cell)
            entity_factories.health_potion.spawn(game_map, *player_cell)
            self.game.draw(handler, self.console)
            with_items = self.renderer.read_pixels(rect=rect, format="RGB")
            self.assertTrue(np.any(without_items != with_items))

            remembered = next(
                (x, y) for x, y in terrain
                if layout.view.contains(x, y) and not game_map.visible[x, y]
                and game_map.walkable[x, y]
                and not any((e.x,e.y)==(x,y) for e in game_map.entities)
            )
            game_map.explored[remembered] = True
            self.game.draw(handler, self.console)
            rect = layout.cell_rect(*remembered)
            background = self.renderer.read_pixels(rect=rect, format="RGB")
            entity_factories.rat.spawn(game_map, *remembered)
            self.game.draw(handler, self.console)
            np.testing.assert_array_equal(self.renderer.read_pixels(rect=rect, format="RGB"), background)
            entity_factories.pantry_cupboard.spawn(game_map, *remembered)
            self.game.draw(handler, self.console)
            self.assertTrue(np.any(self.renderer.read_pixels(rect=rect, format="RGB") != background))

    def test_open_closed_door_art_and_unseen_memory(self) -> None:
        engine = new_game(seed=42)
        floor = engine.game_map
        handler = MainGameEventHandler(engine)
        for sprite in (SpriteId.DOOR_HORIZONTAL, SpriteId.DOOR_VERTICAL):
            door = next(d for d in floor.door_at.values() if d.parent.appearance.sprite is sprite)
            x, y = door.position
            # Keep the camera on the threshold and expose a stable view for the
            # artwork comparison. Ordinary FOV and memory are tested separately.
            position = next(p for p in ((x-1,y), (x+1,y), (x,y-1), (x,y+1))
                            if floor.in_bounds(*p) and floor.walkable[p] and p not in floor.door_at)
            engine.player.place(*position)
            floor.visible[:] = True
            floor.explored[:] = True
            self.game.draw(handler, self.console)
            rect = self.layout(self.game).cell_rect(x, y)
            closed = self.renderer.read_pixels(rect=rect, format="RGB")
            door.set_open(True, refresh=False)
            self.game.draw(handler, self.console)
            opened = self.renderer.read_pixels(rect=rect, format="RGB")
            self.assertFalse(np.array_equal(closed, opened))
            self.assertIn("open door", floor.get_names_at_location(x, y).lower())
            # An occupied open doorway draws the actor above the threshold.
            engine.player.place(x, y)
            self.assertIn(engine.player, list(floor.render_entities(self.layout(self.game).view, 0., BUNDLED)))
            floor.remember_doors()
            # Move the player to a neighboring clear tile before closing.
            engine.player.place(*position)
            floor.visible[x, y] = False
            self.game.draw(handler, self.console)
            rect = self.layout(self.game).cell_rect(x, y)
            remembered = self.renderer.read_pixels(rect=rect, format="RGB")
            door.set_open(False, refresh=False)
            self.game.draw(handler, self.console)
            np.testing.assert_array_equal(remembered, self.renderer.read_pixels(rect=rect, format="RGB"))
            floor.visible[x, y] = True
            self.game.draw(handler, self.console)
            self.assertFalse(np.array_equal(remembered, self.renderer.read_pixels(rect=rect, format="RGB")))

    def test_furniture_cells_render_independently_at_viewport_edge(self) -> None:
        from engine import Engine
        from furnishing import FurnishedRoom, Kind, Placement, Pose, RectSite, SizedOffering
        from furniture_art import furniture_frames
        from game_map import GameMap, MapViewport
        from maze.basemap import BaseMap

        engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(2))
        tiles = np.full((5,4),Tile.FLOOR,dtype=object)
        table = Placement(SizedOffering(1,Kind.WORKTABLE,(1,3)),RectSite(1,(1,1),(1,2),Pose(3,1)))
        room = FurnishedRoom(1,(0.,)*8,1,(table,),(),None)
        game_map = GameMap(engine,BaseMap(tiles,[],[]),furnished_rooms={1:room})
        self.game._furniture = furniture_frames(BUNDLED,{1:room},{1:frozenset((x,y) for x in range(5) for y in range(4))})
        layout = MapPresentation(MapViewport(2,1,4,2),10,20,16)
        game_map.visible[2,1] = True
        game_map.explored[3,1] = True
        background = (9,11,13)
        self.renderer.draw_color = (*background,255)
        self.renderer.clear()
        self.game._draw_furniture(game_map,layout)
        for cell,tint in (((2,1),(255,255,255)),((3,1),(95,95,127))):
            frame = self.game._furniture[cell]
            row,col = divmod(frame.cell,frame.sheet.columns)
            atlas = load_atlas(frame.sheet)[row*16:(row+1)*16,col*16:(col+1)*16]
            pixels = self.renderer.read_pixels(rect=layout.cell_rect(*cell),format="RGB")
            opaque = atlas[:,:,3] == 255
            transparent = atlas[:,:,3] == 0
            self.assertTrue(opaque.any())
            np.testing.assert_allclose(pixels[opaque],atlas[:,:,:3][opaque].astype(int)*np.array(tint)//255,atol=1)
            np.testing.assert_array_equal(pixels[transparent],np.broadcast_to(background,pixels[transparent].shape))
        # The anchor is outside the viewport; the two in-bounds tiles still draw.
        np.testing.assert_array_equal(self.renderer.read_pixels(rect=(0,20,10,16),format="RGB"),
                                      np.broadcast_to(background,(16,10,3)))
        game_map.explored[3,1] = False
        self.renderer.clear()
        self.game._draw_furniture(game_map,layout)
        np.testing.assert_array_equal(self.renderer.read_pixels(rect=layout.cell_rect(3,1),format="RGB"),
                                      np.broadcast_to(background,(16,16,3)))

    def test_occupied_furniture_draws_actor_and_furnishing_at_world_cell(self) -> None:
        from actions import MovementAction
        from furniture_movement import accessible_edge
        from furnishing import Kind
        from input_handlers import RestingEventHandler

        engine = new_game(seed=42)
        game_map = engine.game_map
        for kind in (Kind.CHAIR, Kind.SETTEE, Kind.BED, Kind.WORKTABLE):
            target, approach = next(
                (point, outside) for point, item in sorted(game_map.furniture_at.items())
                if item.offering.kind is kind
                for outside in sorted(item.site.perimeter)
                if abs(point[0] - outside[0]) + abs(point[1] - outside[1]) == 1
                and game_map.in_bounds(*outside) and game_map.walkable[outside]
                and accessible_edge(item, outside)
                and game_map.get_blocking_entity_at_location(*outside) is None
            )
            engine.player.place(*approach)
            MovementAction(engine.player, target[0] - approach[0], target[1] - approach[1], careful=True).execute()
            engine.update_fov()
            handler = RestingEventHandler(engine) if kind is Kind.BED else MainGameEventHandler(engine)
            for zoom in (False, True):
                with self.subTest(kind=kind, zoom=zoom):
                    if zoom:
                        self.game.toggle_zoom()
                    self.game.draw(handler, self.console)
                    layout = self.layout(self.game)
                    rect = layout.cell_rect(*target)
                    occupied = self.renderer.read_pixels(rect=rect, format="RGB")
                    self.assertEqual(layout.pick(rect[0] + rect[2] // 2, rect[1] + rect[3] // 2), target)
                    self.assertIn(kind.value, game_map.get_names_at_location(*target))
                    game_map.entities.remove(engine.player)
                    try:
                        self.game.draw(handler, self.console)
                        empty = self.renderer.read_pixels(rect=rect, format="RGB")
                    finally:
                        game_map.entities.add(engine.player)
                    self.assertTrue(np.any(occupied != empty))
                    self.assertTrue(np.any(np.all(occupied == empty, axis=2)))
                    if zoom:
                        self.game.toggle_zoom()

    def test_multiple_castles_reuse_atlases_without_map_glyphs(self) -> None:
        ui_glyphs = set(self.ui_tileset)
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
        self.assertEqual(set(self.ui_tileset), ui_glyphs)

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
            left, top, _, _ = self.layout(self.game).cell_rect(x, y)
            pixel = self.renderer.read_pixels(format="RGB")[top + 8, left + 12]
            np.testing.assert_array_equal(pixel, (255, 245, 184))
            textures = dict(self.game._markers)
            self.game.draw(handler, self.console)
            self.assertEqual(self.game._markers, textures)
        with patch("game_map.time.monotonic", return_value=100.25):
            self.game.draw(handler, self.console)
        self.assertNotIn(key, game_map.combat_effects)

    def test_alarm_effects_follow_sprite_and_clip_at_viewport(self) -> None:
        from game_map import MapViewport
        engine = new_game(seed=42, witness_demo=8)
        floor = engine.game_map
        handler = MainGameEventHandler(engine)
        actor = floor.get_actor_at_location(26, 8)
        assert actor is not None
        with patch("game_map.time.monotonic", return_value=100.) as clock:
            for size in (16, 32, 48):
                with self.subTest(size=size):
                    game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=size)
                    game.draw(handler, self.console)
                    layout = MapPresentation(MapViewport(26, 8, 30, 12), 40, 40, size)
                    self.renderer.draw_color = (0, 0, 0, 255)
                    self.renderer.clear()
                    game._draw_map(handler, layout)
                    before = self.renderer.read_pixels(format="RGB")
                    floor.show_alarm(actor, graphics.AlarmEffect.REACTION)
                    clock.return_value = 100.04
                    game._draw_map(handler, layout)
                    reaction = self.renderer.read_pixels(format="RGB")
                    x, y, width, height = layout.rect
                    changed = np.any(reaction != before, axis=2)
                    self.assertTrue(changed[y:y+size, x+size//2:x+size].any())
                    changed[y:y+size, x+size//2:x+size] = False
                    self.assertFalse(changed.any())
                    floor.show_alarm(actor, graphics.AlarmEffect.WARNING)
                    game._draw_map(handler, layout)
                    pixels = self.renderer.read_pixels(format="RGB")
                    self.assertTrue(np.any(pixels[y:y+size, x:x+size] != reaction[y:y+size, x:x+size]))
                    self.assertFalse(pixels[:y].any())
                    self.assertFalse(pixels[:, :x].any())
                    self.assertFalse(pixels[y+height:].any())
                    self.assertFalse(pixels[:, x+width:].any())
                    cached = dict(game._outlines), game._reaction_marker
                    game._draw_map(handler, layout)
                    self.assertEqual((game._outlines, game._reaction_marker), cached)
                    # A camera shift moves the effects with the actor.
                    moved = replace(layout, view=MapViewport(25, 7, 29, 11))
                    game._draw_map(handler, moved)
                    left, top, _, _ = moved.cell_rect(actor.x, actor.y)
                    np.testing.assert_array_equal(
                        self.renderer.read_pixels(rect=(left, top, size, size), format="RGB"),
                        pixels[y:y+size, x:x+size],
                    )
                    clock.return_value = 100.6
                    game._draw_map(handler, moved)
                    self.assertFalse(floor.alarm_effects)
                    clock.return_value = 100.
                    floor.last_animate_time = None

    def test_alarm_rendering_preserves_simulation_and_combat(self) -> None:
        engine = new_game(seed=42, witness_demo=8)
        floor = engine.game_map
        handler = MainGameEventHandler(engine)
        with patch("game_map.time.monotonic", return_value=100.) as clock:
            for _ in range(2):
                handler.handle_events(key_press(KeySym.PERIOD))
            handler.handle_events(KeyDown(sym=KeySym.UP, scancode=Scancode.UP, mod=Modifier.CTRL))
            state = pickle.dumps(engine)
            self.game.draw(handler, self.console)
            self.assertTrue(self.game._markers)
            self.assertIsNotNone(self.game._reaction_marker)
            self.assertFalse(self.game._outlines)
            clock.return_value = 100.28
            self.game.draw(handler, self.console)
            self.assertFalse(floor.combat_effects)
            self.assertTrue(floor.alarm_effects)
            clock.return_value = 100.37
            self.game.draw(handler, self.console)
            self.assertFalse(floor.alarm_effects)
            self.assertEqual(pickle.dumps(engine), state)

    def test_alarm_outline_matches_both_frames_and_facings(self) -> None:
        sprite = BUNDLED.sprite(SpriteId.PLAYER)
        self.renderer.draw_color = (0, 0, 0, 255)
        for frame in range(2):
            views = []
            for facing in (Facing.LEFT, Facing.RIGHT):
                self.renderer.clear()
                source = sprite.frame(frame, facing)
                self.game._draw_warning_outline(source, (20, 20, 16, 16), 0, 0.)
                pixels = self.renderer.read_pixels(rect=(19, 19, 18, 18), format="RGB")
                self.assertTrue(np.any(np.all(pixels == graphics.ALARM_GOLD, axis=2)))
                views.append(pixels)
            np.testing.assert_array_equal(views[0][:, ::-1], views[1])
        self.assertEqual(len(self.game._outlines), 2)

    def test_default_map_and_hud_enlarge_with_the_window(self) -> None:
        engine = new_game(seed=78)
        handler = MainGameEventHandler(engine)
        player = (engine.player.x, engine.player.y)
        reference = None
        with patch("game_map.time.monotonic", return_value=100.0):
            for width, height, scale in ((1280, 720, 1), (1920, 1080, 2), (1280, 720, 1)):
                self.window.size = width, height
                self.game.draw(handler, self.console)
                layout = self.layout(self.game)
                self.assertEqual(layout.cell_px, 16 * scale)
                x, y, size, _ = layout.cell_rect(*player)
                point = self.renderer.coordinates_to_window((x + size / 2, y + size / 2))
                self.assertEqual(self.game.pick(point, engine.game_map), player)
                ui_width, hud_height = 960 * scale, 112 * scale
                hud_left, hud_top = (width - ui_width) // 2, height - hud_height
                cell = self.renderer.read_pixels(rect=(x, y, size, size), format="RGB")
                hud = self.renderer.read_pixels(rect=(hud_left, hud_top, ui_width, hud_height), format="RGB")
                if reference is None:
                    reference = cell, hud
                else:
                    for pixels, native in zip((cell, hud), reference):
                        np.testing.assert_array_equal(pixels, native.repeat(scale, axis=0).repeat(scale, axis=1))

    def test_map_zoom_doubles_tiles_and_keeps_hud_and_targeting(self) -> None:
        self.window.size = (1920, 1080)
        engine = new_game(seed=42)
        player = (engine.player.x, engine.player.y)
        main = MainGameEventHandler(engine)
        hud_rect = (0, 856, 1920, 224)
        with patch("game_map.time.monotonic", return_value=100.0):
            self.game.draw(main, self.console)
            normal = self.layout(self.game)
            self.assertEqual(normal.cell_px, 32)
            cell = self.renderer.read_pixels(rect=normal.cell_rect(*player), format="RGB")
            hud = self.renderer.read_pixels(rect=hud_rect, format="RGB")

            self.game.toggle_zoom()
            self.game.draw(main, self.console)
            zoomed = self.layout(self.game)
            self.assertEqual(zoomed.cell_px, 64)
            pixels = self.renderer.read_pixels(rect=zoomed.cell_rect(*player), format="RGB")
            np.testing.assert_array_equal(pixels, cell.repeat(2, axis=0).repeat(2, axis=1))
            np.testing.assert_array_equal(self.renderer.read_pixels(rect=hud_rect, format="RGB"), hud)

            look = LookHandler(engine)
            self.game.draw(look, self.console)
            target = (zoomed.view.left, zoomed.view.bottom - 1)
            x, y, size, _ = zoomed.cell_rect(*target)
            point = Point(*self.renderer.coordinates_to_window((x + size / 2, y + size / 2)))
            self.game.handle_event(look, MouseMotion(position=point))
            self.assertEqual(engine.mouse_location, target)

            self.game.toggle_zoom()
            self.game.draw(look, self.console)
            restored = self.layout(self.game)
            self.assertEqual(restored, normal)
            self.assertEqual(engine.mouse_location, target)
            x, y, size, _ = restored.cell_rect(*target)
            point = Point(*self.renderer.coordinates_to_window((x + size / 2, y + size / 2)))
            self.assertIsInstance(self.game.handle_event(look, MouseButtonDown(
                position=point, button=MouseButton.LEFT,
            )), MainGameEventHandler)

    def test_attack_targeting_mouse_confirmation_at_both_zooms(self) -> None:
        self.window.size = (1920, 1080)
        engine = new_game(seed=42, hostility_demo=8)
        archer = engine.hostility_demo_archer
        assert archer is not None
        handler: BaseEventHandler = MainGameEventHandler(engine)
        for key in (KeySym.PERIOD, KeySym.PERIOD, *([KeySym.LEFT]*5),
                    KeySym.END, KeySym.DOWN, KeySym.DOWN):
            assert isinstance(handler, EventHandler)
            handler = self.game.handle_event(handler, key_press(key))
        assert isinstance(handler, EventHandler)
        targeter = self.game.handle_event(handler, key_press(KeySym.A))
        assert isinstance(targeter, AttackTargetingHandler)
        self.game.draw(targeter, self.console)
        x, y, size, _ = self.layout(self.game).cell_rect(engine.player.x, engine.player.y)
        point = Point(*self.renderer.coordinates_to_window((x + size / 2, y + size / 2)))
        self.assertIs(self.game.handle_event(targeter, MouseButtonDown(
            position=point, button=MouseButton.LEFT)), targeter)
        self.assertEqual(targeter.cursor_color, color.error)
        self.assertEqual(engine.time, 1000)
        for zoomed in (True, False):
            self.game.toggle_zoom()
            self.game.draw(targeter, self.console)
            x, y, size, _ = self.layout(self.game).cell_rect(archer.x, archer.y)
            point = Point(*self.renderer.coordinates_to_window((x + size / 2, y + size / 2)))
            self.game.handle_event(targeter, MouseMotion(position=point))
            self.assertEqual(engine.mouse_location, (archer.x, archer.y))
            self.assertEqual(targeter.cursor_color, color.status_effect_applied)
            self.game.draw(targeter, self.console)
            handler = self.game.handle_event(targeter, MouseButtonDown(
                position=point, button=MouseButton.LEFT))
            self.assertIsInstance(handler, MainGameEventHandler)
            self.assertTrue(archer.hostile_toward(engine.player))
            self.assertEqual(archer.fighter.hp, 6 if zoomed else 2)
            self.assertEqual(engine.time, 1100 if zoomed else 1200)
            if zoomed:
                assert isinstance(handler, MainGameEventHandler)
                targeter = self.game.handle_event(handler, key_press(KeySym.A))
                assert isinstance(targeter, AttackTargetingHandler)
                self.assertEqual(engine.mouse_location, (archer.x, archer.y))

    def test_requested_zoom_survives_small_window_fallback(self) -> None:
        engine = new_game(seed=42)
        look = LookHandler(engine)
        game = SDLGame(self.renderer, self.ui_tileset, 60, 32, zoomed=True)
        for width, height, cell_size in ((1920, 1080, 64), (640, 360, 16), (960, 512, 32)):
            with self.subTest(size=(width, height)):
                self.window.size = width, height
                game.draw(look, self.console)
                layout = self.layout(game)
                self.assertEqual(layout.cell_px, cell_size)
                self.assertTrue(game._zoomed)
                player = (engine.player.x, engine.player.y)
                x, y, _, _ = layout.cell_rect(*player)
                point = self.renderer.coordinates_to_window((x + cell_size / 2, y + cell_size / 2))
                self.assertEqual(game.pick(point, engine.game_map), player)
                self.assertEqual(engine.time, 0)

    def test_layout_and_picking_at_each_display_size(self) -> None:
        engine = new_game(seed=78)
        game_map = engine.game_map
        engine.player.place(25, 25)
        engine.update_fov()
        main = MainGameEventHandler(engine)
        inventory = InventoryHandler(engine)
        for width, height, font_px in ((1280, 720, 16), (1920, 1080, 32)):
            self.window.size = width, height
            reference = None
            for size in (16, 32, 48):
                with self.subTest(window=self.window.size, cell_px=size):
                    game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=size)
                    game.draw(main, self.console)
                    layout = self.layout(game)
                    left, top, map_width, map_height = layout.rect
                    hud_top = height - 7 * font_px
                    self.assertEqual(map_width, min(width // size, game_map.width) * size)
                    self.assertEqual(map_height, min(hud_top // size, game_map.height) * size)
                    self.assertEqual((left, top), ((width - map_width) // 2, (hud_top - map_height) // 2))
                    view = layout.view
                    corners = [(x, y) for x in (view.left, view.right - 1) for y in (view.top, view.bottom - 1)]
                    for cell in [*corners, (25, 25)]:
                        x, y, _, _ = layout.cell_rect(*cell)
                        point = self.renderer.coordinates_to_window((x + size / 2, y + size / 2))
                        self.assertEqual(game.pick(point, game_map), cell)
                    for invalid in ((left - 0.25, top), (left, top - 0.25), (left + map_width, top),
                                    (left, top + map_height), (width / 2, hud_top)):
                        self.assertIsNone(game.pick(self.renderer.coordinates_to_window(invalid), game_map))
                    for point, cell in (((left, top), corners[0]),
                                        ((left + map_width - 0.25, top + map_height - 0.25), corners[-1])):
                        self.assertEqual(game.pick(self.renderer.coordinates_to_window(point), game_map), cell)

                    game.draw(inventory, self.console)
                    frame = self.renderer.read_pixels(format="RGB")
                    hud = frame[hud_top:, :, :]
                    # Locate the opaque inventory panel and compare its pixels even if it moved sides.
                    cols, rows = np.nonzero(self.console.rgba["bg"][:, :25, 3])
                    ui_left = (width - 60 * font_px) // 2
                    panel_left = ui_left + int(cols.min()) * font_px
                    panel_top = height - 32 * font_px + int(rows.min()) * font_px
                    panel = frame[panel_top:hud_top, panel_left:panel_left + 23 * font_px]
                    self.assertIsNone(game.pick((panel_left + 1, panel_top + 1), game_map))
                    if reference is None:
                        reference = hud, panel
                    else:
                        np.testing.assert_array_equal(hud, reference[0])
                        np.testing.assert_array_equal(panel, reference[1])

    def test_picking_round_trips_after_resize_and_fullscreen(self) -> None:
        engine = new_game(seed=78)
        game_map = engine.game_map
        stair = game_map.exit_location
        assert stair is not None
        engine.player.place(*stair)
        engine.update_fov()
        look = LookHandler(engine)
        game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=48)
        game.draw(look, self.console)
        self.window.size = (1280, 720)
        self.assertIsNone(game.pick((0, 0), game_map))
        for fullscreen in (False, True, False):
            self.window.fullscreen = fullscreen
            game.draw(look, self.console)
            left, top, size, _ = self.layout(game).cell_rect(*stair)
            # A half-sized SDL coordinate scale simulates two drawable pixels per window point.
            for ratio in (1, 2):
                with self.subTest(fullscreen=fullscreen, pixel_ratio=ratio):
                    self.renderer.scale = (1 / ratio, 1 / ratio)
                    try:
                        center = left + size / 2, top + size / 2
                        point = Point(*self.renderer.coordinates_to_window(center))
                        self.assertEqual(point, Point(center[0] / ratio, center[1] / ratio))
                        self.assertEqual(game.pick(point, game_map), stair)
                        engine.mouse_location = (0, 0)
                        move = MouseMotion(position=point)
                        self.assertIs(game.handle_event(look, move), look)
                        self.assertEqual(engine.mouse_location, stair)
                        self.assertEqual(move.position, point)
                        click = MouseButtonDown(position=point, button=MouseButton.LEFT)
                        self.assertIsInstance(game.handle_event(look, click), MainGameEventHandler)
                        map_left, map_top, map_width, map_height = self.layout(game).rect
                        for x, y in ((map_left - 0.25, top), (map_left + map_width, top),
                                     (left, map_top - 0.25), (left, map_top + map_height)):
                            self.assertIsNone(game.pick(self.renderer.coordinates_to_window((x, y)), game_map))
                    finally:
                        self.renderer.scale = (1, 1)
        engine.game_world.go_to_next_level()
        self.assertIsNone(game.pick(point, engine.game_map))

    def test_camera_clamps_to_each_corner_and_follows_keyboard_targeting(self) -> None:
        engine = new_game(seed=42)
        game_map = engine.game_map
        game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=48)
        main = MainGameEventHandler(engine)
        for x in (0, game_map.width - 1):
            for y in (0, game_map.height - 1):
                engine.player.place(x, y)
                game.draw(main, self.console)
                view = self.layout(game).view
                self.assertEqual(view.left if x == 0 else view.right - 1, x)
                self.assertEqual(view.top if y == 0 else view.bottom - 1, y)

        player = 25, 25
        engine.player.place(*player)
        engine.update_fov()
        visible, explored = game_map.visible.copy(), game_map.explored.copy()
        rng = deepcopy(engine.rng.bit_generator.state)
        game.draw(main, self.console)
        normal_view = self.layout(game).view
        for key, target in (
            (KeySym.LEFT, (normal_view.left - 1, player[1])),
            (KeySym.RIGHT, (normal_view.right, player[1])),
            (KeySym.UP, (player[0], normal_view.top - 1)),
            (KeySym.DOWN, (player[0], normal_view.bottom)),
        ):
            with self.subTest(key=key), patch.object(engine, "perform_player_action") as action:
                selected: list[tuple[int, int]] = []
                look = SingleRangedAttackHandler(engine, selected.append)
                steps = abs(target[0] - player[0]) + abs(target[1] - player[1])
                for _ in range(steps):
                    self.assertIs(game.handle_event(look, key_press(key)), look)
                self.assertEqual(engine.mouse_location, target)
                self.assertFalse(normal_view.contains(*target))
                game.draw(look, self.console)
                layout = self.layout(game)
                self.assertTrue(layout.view.contains(*target))
                self.assertTrue(layout.view.contains(*player))
                left, top, size, _ = layout.cell_rect(*target)
                frame = self.renderer.read_pixels(format="RGB")
                self.assertTrue(np.all(frame[top, left] > frame[top + 2, left + 2]))
                point = Point(*self.renderer.coordinates_to_window((left + size / 2, top + size / 2)))
                game.handle_event(look, MouseButtonDown(position=point, button=MouseButton.LEFT))
                game.handle_event(look, key_press(KeySym.RETURN))
                self.assertEqual(selected, [target, target])
                resumed = game.handle_event(look, key_press(KeySym.ESCAPE))
                assert isinstance(resumed, MainGameEventHandler)
                game.draw(resumed, self.console)
                self.assertEqual(self.layout(game).view, normal_view)
                action.assert_not_called()
        self.assertEqual((engine.player.x, engine.player.y), player)
        self.assertEqual(engine.rng.bit_generator.state, rng)
        np.testing.assert_array_equal(game_map.visible, visible)
        np.testing.assert_array_equal(game_map.explored, explored)

    def test_rendering_and_modal_input_leave_the_game_clock_untouched(self) -> None:
        engine = new_game(seed=42)
        main = self.game.handle_event(MainGameEventHandler(engine), key_press(KeySym.PERIOD))
        assert isinstance(main, MainGameEventHandler)
        self.assertEqual(engine.time, 100)
        ready = [(actor.schedule_id, actor.next_ready) for actor in engine.game_map.actors]

        for menu_key, navigation in (
            (KeySym.E, KeySym.DOWN),
            (KeySym.SLASH, KeySym.LEFT),
            (KeySym.V, KeySym.UP),
            (KeySym.C, KeySym.LSHIFT),
        ):
            handler = self.game.handle_event(main, key_press(menu_key))
            assert isinstance(handler, EventHandler)
            with patch("game_map.time.monotonic", side_effect=[100.0, 200.0]):
                self.game.draw(handler, self.console)
                self.game.toggle_zoom()
                self.game.draw(handler, self.console)
            handler = self.game.handle_event(handler, key_press(navigation))
            assert isinstance(handler, EventHandler)
            main = self.game.handle_event(handler, key_press(KeySym.ESCAPE))
            assert isinstance(main, MainGameEventHandler)

        self.assertEqual(engine.time, 100)
        self.assertEqual([(actor.schedule_id, actor.next_ready) for actor in engine.game_map.actors], ready)

    def test_area_outline_tracks_the_map_and_clips_at_the_viewport(self) -> None:
        engine = new_game(seed=78)
        engine.player.place(25, 25)
        target = AreaRangedAttackHandler(engine, radius=3, callback=lambda location: None)
        engine.mouse_location = (25, 32)
        game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=48)
        game.draw(target, self.console)
        layout = self.layout(game)
        x, y, _ = target.preview_bounds()
        left, top, _, _ = layout.cell_rect(x, y)
        _, map_top, _, map_height = layout.rect
        self.assertEqual(layout.view.bottom - 1, 32)
        pixels = self.renderer.read_pixels(format="RGB")
        np.testing.assert_array_equal(pixels[top:map_top + map_height, left], np.tile(
            (255, 0, 0), (map_top + map_height - top, 1),
        ))
        np.testing.assert_array_equal(pixels[map_top + map_height, left], (0, 0, 0))

    def test_asymmetric_atlas_cell_replicates_every_pixel(self) -> None:
        for source in (16, 32, 48):
            sheet = Sheet("asymmetric", 2, 2, source)
            atlas = np.full((2 * source, 2 * source, 4), 255, dtype=np.uint8)
            y, x = np.indices((source, source))
            cell = atlas[source:, source:, :3]
            cell[:, :, 0] = (x * 5 + y) % 256
            cell[:, :, 1] = (y * 5 + x) % 256
            cell[:, :, 2] = (x * 13 + y * 7) % 256
            for display in (16, 32, 48):
                with self.subTest(source=source, display=display), patch("sdl_game.load_atlas", return_value=atlas):
                    game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=display)
                    game._draw_source(Frame(sheet, 3, flip_x=True), 7, 9, (255, 255, 255))
                    pixels = self.renderer.read_pixels(rect=(7, 9, display, display), format="RGB")
                    if display % source == 0:
                        factor = display // source
                        expected = cell.repeat(factor, axis=0).repeat(factor, axis=1)
                    else:
                        samples = [int((index + 0.5) * source / display) for index in range(display)]
                        expected = cell[np.ix_(samples, samples)]
                    np.testing.assert_array_equal(pixels, expected[:, ::-1])

    def test_split_atlas_cell_at_an_odd_display_size(self) -> None:
        sheet = Sheet("asymmetric", 2, 1)
        atlas = np.full((16, 32, 4), 255, dtype=np.uint8)
        y, x = np.indices((16, 16))
        atlas[:, 16:, 0] = x * 16 + y
        atlas[:, 16:, 1] = y * 16 + x
        atlas[:, 16:, 2] = (x * 13 + y * 7) % 256
        with patch("sdl_game.load_atlas", return_value=atlas):
            game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=25)
            game._draw_source(Frame(sheet, 1), 0, 0, (255, 255, 255))
            game._draw_source(Frame(sheet, 0), 25, 0, (255, 255, 255))
            full_cells = self.renderer.read_pixels(rect=(0, 0, 50, 25), format="RGB")
            game._draw_source(Frame(sheet, 1), 0, 25, (255, 255, 255), half=0)
            game._draw_source(Frame(sheet, 0), 0, 25, (255, 255, 255), half=1)
            split = self.renderer.read_pixels(rect=(0, 25, 25, 25), format="RGB")
            np.testing.assert_array_equal(split[:, :12], full_cells[:, :12])
            np.testing.assert_array_equal(split[:, 12:], full_cells[:, 37:])

    def test_seed_42_with_all_source_and_display_sizes(self) -> None:
        engine = new_game(seed=42)
        game_map = engine.game_map
        # Expose the corner at (0, 0), the split threshold at (4, 5), and the
        # first-floor stair. The second position scrolls both axes at 48 px.
        game_map.visible[:] = True
        terrain = paint_terrain(game_map.base_map, game_map.room_styles)
        self.assertEqual(game_map.base_map.tiles[0, 0], Tile.WALL)
        threshold = terrain[4, 5]
        self.assertIsNotNone(threshold.door)
        assert threshold.right is not None
        self.assertNotEqual(threshold.base.material, threshold.right.material)
        handler = MainGameEventHandler(engine)
        appearance = engine.player.appearance
        player = BUNDLED.sprite(SpriteId.PLAYER)
        player_colors = ((251, 17, 231, 255), (19, 253, 227, 255))
        expected_pixels: dict[tuple[int, int, int], NDArray[np.uint8]] = {}

        @cache
        def proxy_atlas(sheet: Sheet) -> NDArray[np.uint8]:
            original = replace(sheet, cell_px=16)
            pixels = load_atlas(original)
            for frame, marker in zip(player.frames, player_colors):
                if original == frame.sheet:
                    # Mark the source's top-left pixel to verify the anchor,
                    # mirroring and visible frame order independently.
                    row, column = divmod(frame.cell, original.columns)
                    pixels[row * 16, column * 16] = marker
            factor = sheet.cell_px // 16
            return pixels.repeat(factor, axis=0).repeat(factor, axis=1)

        for source in (16, 32, 48):
            factor = source // 16
            sprites = {
                key: replace(sprite, frames=tuple(
                    replace(frame, sheet=replace(frame.sheet, cell_px=source)) for frame in sprite.frames
                ), anchor_px=(sprite.anchor_px[0] * factor, sprite.anchor_px[1] * factor))
                for key, sprite in BUNDLED.sprites.items()
            }
            sprites[SpriteId.PLAYER] = replace(sprites[SpriteId.PLAYER], anchor_px=(6 * factor, 14 * factor))
            pack = replace(BUNDLED, name=f"{source} px proxy", cell_px=source, sprites=sprites, floors={
                key: replace(material, sheet=replace(material.sheet, cell_px=source))
                for key, material in BUNDLED.floors.items()
            }, walls={
                key: replace(material, sheet=replace(material.sheet, cell_px=source))
                for key, material in BUNDLED.walls.items()
            })
            with patch("sdl_game.load_atlas", side_effect=proxy_atlas):
                for display in (16, 32, 48):
                    with self.subTest(source=source, display=display):
                        game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=display, pack=pack)
                        for scene, position in enumerate(((2, 2), (27, 19))):
                            engine.player.place(*position)
                            appearance.facing = Facing.RIGHT
                            appearance.frame = 0
                            appearance.frame_elapsed_ms = 0
                            game_map.last_animate_time = None
                            for step, (now, frame) in enumerate(((0, 0), (0.125, 0), (0.25, 1), (0.5, 0))):
                                with patch("game_map.time.monotonic", return_value=now):
                                    game.draw(handler, self.console)
                                layout = self.layout(game)
                                self.assertEqual(layout.cell_px, display)
                                pixels = self.renderer.read_pixels(rect=layout.rect, format="RGB")
                                key = display, scene, step
                                if source == 16:
                                    expected_pixels[key] = pixels
                                else:
                                    np.testing.assert_array_equal(pixels, expected_pixels[key])
                                x, y, _, _ = layout.cell_rect(*position)
                                # The mirrored source marker ends at the right edge of the sprite.
                                x += display // 8 + display - 1 - layout.left
                                y += display // 8 - layout.top
                                np.testing.assert_array_equal(pixels[y, x], player_colors[frame][:3])

                            view = layout.view
                            self.assertEqual(view.left > 0, bool(scene) and display >= 32)
                            self.assertEqual(view.top > 0, bool(scene))
                            cells = [position, (view.left, view.top), (view.right - 1, view.bottom - 1)]
                            if not scene:
                                assert game_map.exit_location is not None
                                cells += [(0, 0), (4, 5), game_map.exit_location]
                            for cell in cells:
                                self.assertTrue(view.contains(*cell))
                                x, y, _, _ = layout.cell_rect(*cell)
                                point = self.renderer.coordinates_to_window((x + display / 2, y + display / 2))
                                self.assertEqual(game.pick(point, game_map), cell)

            proxy_atlas.cache_clear()

    def test_split_wall_replication_survives_scrolling(self) -> None:
        engine = new_game(seed=78)
        game_map = engine.game_map
        game_map.visible[:] = True
        handler = MainGameEventHandler(engine)
        terrain = paint_terrain(game_map.base_map, game_map.room_styles)
        x, y = next(
            (x, y) for (x, y), cell in terrain.items()
            if 5 < x < 45 and 14 < y < 36 and cell.door is None
            and cell.right is not None and cell.base.material != cell.right.material
            and not any((entity.x, entity.y) == (x, y) for entity in game_map.entities)
        )
        reference = None
        with patch("game_map.time.monotonic", return_value=100.0):
            for factor in (1, 2, 3):
                game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=16 * factor)
                origins = set()
                for player_x, player_y in ((x - 1, y - 2), (x + 1, y + 2)):
                    engine.player.place(player_x, player_y)
                    game.draw(handler, self.console)
                    layout = self.layout(game)
                    self.assertTrue(layout.view.contains(x, y))
                    origins.add((layout.view.left, layout.view.top))
                    pixels = self.renderer.read_pixels(rect=layout.cell_rect(x, y), format="RGB")
                    if reference is None:
                        reference = pixels
                    np.testing.assert_array_equal(pixels, reference.repeat(factor, axis=0).repeat(factor, axis=1))
                self.assertEqual(len(origins), 2)
