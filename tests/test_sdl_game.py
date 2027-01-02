from copy import deepcopy
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import tcod
from tcod.event import KeyDown, KeySym, Modifier, MouseButton, MouseButtonDown, MouseMotion, Point, Scancode
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

import color
import entity_factories
import graphics
from art_ids import Facing, FloorMaterial, SpriteId, WallMaterial
from art_pack import BUNDLED, Frame, Sheet, load_atlas
from carpets import Rect, Rug
from input_handlers import (
    AreaRangedAttackHandler, AttackTargetingHandler, CharacterScreenEventHandler, EventHandler, GameOverEventHandler, HistoryViewer,
    InventoryHandler, LevelUpEventHandler, LookHandler, MainGameEventHandler, SingleRangedAttackHandler,
)
from doors import install_doors
from engine import Engine
from furnishing import FurnishedRoom, Kind, Placement, Pose, RectSite, Site, SizedOffering
from game_map import GameMap, MapViewport
from game_world import GameWorld
from map_painter import RoomStyle, paint_terrain
from maze.basemap import BaseMap, Builder, Tile
from sdl_game import MapPresentation, SDLGame
from sdl_support import software_video


def key_press(sym: KeySym) -> KeyDown:
    return KeyDown(sym=sym, scancode=Scancode.UNKNOWN, mod=Modifier.NONE)


def scene(*items: Placement) -> Engine:
    """A scrollable floor with both door orientations and a two-material wall."""
    builder = Builder((52, 50))
    for x in range(1, 51):
        for y in range(1, 49):
            if x == 24:
                builder.place_vert_wall(x, y, 1, 2 if y < 16 else 3)
            elif x > 24 and y == 16:
                builder.place_horz_wall(x, y, 2, 3)
            else:
                builder.place_floor(x, y, 1 if x < 24 else 2 if y < 16 else 3)
    builder.open_door(24, 25, 1, 3)
    builder.open_door(36, 16, 2, 3)
    base = builder.build()
    base.entry, base.exit = (26, 9), (30, 22)
    engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
    rooms = {3: FurnishedRoom(3, (0.,) * 8, .5, 1, items, (), None)} if items else {}
    floor = GameMap(engine, base, furnished_rooms=rooms)
    floor.room_styles = {
        1: RoomStyle(FloorMaterial.WOOD_1, WallMaterial.BRICK_4),
        2: RoomStyle(FloorMaterial.WOOD_1, WallMaterial.BRICK_4),
        3: RoomStyle(FloorMaterial.WARM_STONE_1, WallMaterial.WARM_BRICK_1),
    }
    install_doors(floor)
    entity_factories.upward_stairs.spawn(floor, *base.exit)
    engine.game_world = GameWorld.__new__(GameWorld)
    engine.game_world.current_floor = 1
    engine.game_map = floor
    engine.player.place(26, 25, floor)
    engine.update_fov()
    return engine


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

    def test_modal_panels_composite_over_the_map(self) -> None:
        engine = scene()
        engine.message_log.add_message("A message")
        with patch("game_map.time.monotonic", return_value=100.0):
            self.game.draw(MainGameEventHandler(engine), self.console)
            background = self.renderer.read_pixels(format="RGB")
            for handler_type in (CharacterScreenEventHandler, LevelUpEventHandler, HistoryViewer, GameOverEventHandler):
                with self.subTest(handler=handler_type.__name__):
                    self.game.draw(handler_type(engine), self.console)
                    frame = self.renderer.read_pixels(format="RGB")
                    self.assertTrue(np.any(frame != background))

    def test_items_under_player_and_remembered_fixture(self) -> None:
        engine = scene()
        game_map = engine.game_map
        player_cell = engine.player.x, engine.player.y
        handler = MainGameEventHandler(engine)
        with patch("game_map.time.monotonic", return_value=100.0):
            self.game.draw(handler, self.console)
            layout = self.layout(self.game)
            rect = layout.cell_rect(*player_cell)
            without_items = self.renderer.read_pixels(rect=rect, format="RGB")
        with patch("game_map.time.monotonic", return_value=100.0):
            entity_factories.health_potion.spawn(game_map, *player_cell)
            self.game.draw(handler, self.console)
            with_items = self.renderer.read_pixels(rect=rect, format="RGB")
            self.assertTrue(np.any(without_items != with_items))

            remembered = (22, 23)
            game_map.visible[remembered] = False
            game_map.explored[remembered] = True
            self.game.draw(handler, self.console)
            rect = layout.cell_rect(*remembered)
            background = self.renderer.read_pixels(rect=rect, format="RGB")
            entity_factories.rat.spawn(game_map, *remembered)
            self.game.draw(handler, self.console)
            np.testing.assert_array_equal(self.renderer.read_pixels(rect=rect, format="RGB"), background)
            entity_factories.downward_stairs.spawn(game_map, *remembered)
            self.game.draw(handler, self.console)
            self.assertTrue(np.any(self.renderer.read_pixels(rect=rect, format="RGB") != background))

    def test_open_closed_door_art_and_unseen_memory(self) -> None:
        engine = scene()
        floor = engine.game_map
        handler = MainGameEventHandler(engine)
        threshold = paint_terrain(floor.base_map, floor.room_styles)[24, 25]
        assert threshold.right is not None
        self.assertNotEqual(threshold.base.material, threshold.right.material)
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

    def test_rug_alpha_and_terrain_memory(self) -> None:
        engine = scene()
        floor = engine.game_map
        floor.rugs = (Rug(Rect(28, 24, 30, 26), 0),)
        handler = MainGameEventHandler(engine)
        floor.visible[:] = True
        self.game.draw(handler, self.console)
        layout = self.layout(self.game)
        corner = layout.cell_rect(28, 24)
        lit = self.renderer.read_pixels(rect=corner, format="RGB")
        bare = self.renderer.read_pixels(rect=layout.cell_rect(31, 24), format="RGB")
        source = load_atlas(Sheet("bob-carpets.png", 12, 6))[:16, :16]
        opaque = source[:, :, 3] == 255
        self.assertTrue(opaque.any() and not opaque.all())
        np.testing.assert_array_equal(lit[opaque], source[:, :, :3][opaque])
        np.testing.assert_array_equal(lit[~opaque], bare[~opaque])

        floor.visible[28, 24] = False
        floor.explored[28, 24] = True
        self.game.draw(handler, self.console)
        remembered = self.renderer.read_pixels(rect=corner, format="RGB")
        np.testing.assert_allclose(remembered, lit.astype(int) * (95, 95, 127) // 255, atol=1)
        floor.explored[28, 24] = False
        self.game.draw(handler, self.console)
        self.assertFalse(self.renderer.read_pixels(rect=corner, format="RGB").any())

    def test_furniture_cells_render_independently_at_viewport_edge(self) -> None:
        from furniture_art import furniture_frames

        engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(2))
        tiles = np.full((5,4),Tile.FLOOR,dtype=object)
        table = Placement(SizedOffering(1,Kind.WORKTABLE,(1,3)),RectSite(1,(1,1),(1,2),Pose(3,1)))
        room = FurnishedRoom(1,(0.,)*8,.5,1,(table,),(),None)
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

        chair = Placement(SizedOffering(1, Kind.CHAIR), Site(3, (27, 25), (27, 25)))
        table = Placement(SizedOffering(2, Kind.WORKTABLE, (1, 3)),
                          RectSite(3, (27, 25), (27, 24), Pose(3, 1)))
        for item in (chair, table):
            engine = scene(item)
            game_map = engine.game_map
            kind = item.offering.kind
            target = item.site.position
            MovementAction(engine.player, 1, 0, careful=True).execute()
            engine.update_fov()
            handler = MainGameEventHandler(engine)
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

    def test_changing_floors_reuses_atlases_without_map_glyphs(self) -> None:
        glyphs = set(self.ui_tileset)
        engine = scene()
        self.game.draw(MainGameEventHandler(engine), self.console)
        atlases = dict(self.game._atlases)
        self.game.draw(MainGameEventHandler(scene()), self.console)
        self.assertEqual(self.game._atlases, atlases)
        self.assertEqual(set(self.ui_tileset), glyphs)

    def test_combat_markers_use_reusable_textures_and_expire(self) -> None:
        engine = scene()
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
        engine = scene()
        floor = engine.game_map
        handler = MainGameEventHandler(engine)
        actor = entity_factories.soldier.spawn(floor, 27, 25)
        with patch("game_map.time.monotonic", return_value=100.) as clock:
            for size in (16, 32):
                with self.subTest(size=size):
                    game = SDLGame(self.renderer, self.ui_tileset, 60, 32, cell_px=size)
                    game.draw(handler, self.console)
                    layout = MapPresentation(MapViewport(27, 25, 31, 29), 40, 40, size)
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
                    moved = replace(layout, view=MapViewport(26, 24, 30, 28))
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
        engine = scene()
        floor = engine.game_map
        handler = MainGameEventHandler(engine)
        with patch("game_map.time.monotonic", return_value=100.) as clock:
            victim = entity_factories.orc.spawn(floor, 27, 25)
            witness = entity_factories.soldier.spawn(floor, 28, 26)
            handler.handle_events(key_press(KeySym.RIGHT))
            self.assertIsNotNone(witness.alarm)
            state = engine.time, engine.player.fighter.hp, victim.fighter.hp, witness.next_ready, witness.alarm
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
            self.assertEqual((engine.time, engine.player.fighter.hp, victim.fighter.hp,
                              witness.next_ready, witness.alarm), state)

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
        engine = scene()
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
        engine = scene()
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
        engine = scene()
        archer = entity_factories.archer.spawn(engine.game_map, 27, 25)
        archer.hostile_to_player = False
        archer.next_ready = 300
        handler = MainGameEventHandler(engine)
        targeter = self.game.handle_event(handler, key_press(KeySym.A))
        assert isinstance(targeter, AttackTargetingHandler)
        self.game.draw(targeter, self.console)
        x, y, size, _ = self.layout(self.game).cell_rect(engine.player.x, engine.player.y)
        point = Point(*self.renderer.coordinates_to_window((x + size / 2, y + size / 2)))
        self.assertIs(self.game.handle_event(targeter, MouseButtonDown(
            position=point, button=MouseButton.LEFT)), targeter)
        self.assertEqual(targeter.cursor_color, color.error)
        self.assertEqual(engine.time, 0)
        for zoomed in (True, False):
            hp = archer.fighter.hp
            self.game.toggle_zoom()
            self.game.draw(targeter, self.console)
            x, y, size, _ = self.layout(self.game).cell_rect(archer.x, archer.y)
            point = Point(*self.renderer.coordinates_to_window((x + size / 2, y + size / 2)))
            self.game.handle_event(targeter, MouseMotion(position=point))
            self.assertEqual(engine.mouse_location, (archer.x, archer.y))
            self.assertEqual(targeter.cursor_color, color.status_effect_applied)
            self.game.draw(targeter, self.console)
            result = self.game.handle_event(targeter, MouseButtonDown(
                position=point, button=MouseButton.LEFT))
            self.assertIsInstance(result, MainGameEventHandler)
            self.assertTrue(archer.hostile_toward(engine.player))
            self.assertLess(archer.fighter.hp, hp)
            self.assertEqual(engine.time, 100 if zoomed else 200)
            if zoomed:
                assert isinstance(result, MainGameEventHandler)
                targeter = self.game.handle_event(result, key_press(KeySym.A))
                assert isinstance(targeter, AttackTargetingHandler)
                self.assertEqual(engine.mouse_location, (archer.x, archer.y))

    def test_requested_zoom_survives_small_window_fallback(self) -> None:
        engine = scene()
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
        engine = scene()
        game_map = engine.game_map
        engine.player.place(25, 25)
        engine.update_fov()
        main = MainGameEventHandler(engine)
        inventory = InventoryHandler(engine)
        for width, height, font_px, size in ((1280, 720, 16, 48), (1920, 1080, 32, 32)):
            self.window.size = width, height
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
                # The opaque inventory panel intercepts clicks.
                cols, rows = np.nonzero(self.console.rgba["bg"][:, :25, 3])
                ui_left = (width - 60 * font_px) // 2
                panel_left = ui_left + int(cols.min()) * font_px
                panel_top = height - 32 * font_px + int(rows.min()) * font_px
                self.assertIsNone(game.pick((panel_left + 1, panel_top + 1), game_map))

    def test_picking_round_trips_after_resize_and_fullscreen(self) -> None:
        engine = scene()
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
        self.assertIsNone(game.pick(point, scene().game_map))

    def test_camera_clamps_to_each_corner_and_follows_keyboard_targeting(self) -> None:
        engine = scene()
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
        engine = scene()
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
        engine = scene()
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
        for source, display in ((16, 48), (32, 16), (48, 32)):
            sheet = Sheet("asymmetric", 2, 2, source)
            atlas = np.full((2 * source, 2 * source, 4), 255, dtype=np.uint8)
            y, x = np.indices((source, source))
            cell = atlas[source:, source:, :3]
            cell[:, :, 0] = (x * 5 + y) % 256
            cell[:, :, 1] = (y * 5 + x) % 256
            cell[:, :, 2] = (x * 13 + y * 7) % 256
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

    def test_split_wall_replication_survives_scrolling(self) -> None:
        engine = scene()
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
            for factor in (1, 3):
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
