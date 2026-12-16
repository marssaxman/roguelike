"""Draw the map with SDL textures and tcod's UI over the same viewport."""
from __future__ import annotations

from copy import copy
import time

import numpy as np
import tcod.event
from tcod import lib
from tcod.console import Console
from tcod.render import SDLConsoleRender, SDLTilesetAtlas
from tcod.sdl.render import BlendMode, Renderer, RendererFlip, ScaleMode, Texture, TextureAccess
from tcod.tileset import Tileset

from art_ids import FloorMaterial
from art_pack import BUNDLED, COOZ, Frame, Sheet, load_atlas
from game_map import GameMap, MapViewport
import graphics
from input_handlers import EventHandler, SelectIndexHandler
from map_painter import MaterialTile, Terrain, paint_terrain
from render_functions import HUD_HEIGHT
import tile_types

_LIT = (255, 255, 255)
_REMEMBERED = (95, 95, 127)


class SDLGame:
    """Own the reusable textures for a single window's gameplay presentation."""

    def __init__(self, renderer: Renderer, ui_tileset: Tileset, columns: int, rows: int) -> None:
        self.renderer = renderer
        self.cell_px = BUNDLED.cell_px
        self.columns = columns
        self.map_rows = rows - HUD_HEIGHT
        self.frame = renderer.new_texture(
            columns * self.cell_px, rows * self.cell_px,
            format=lib.SDL_PIXELFORMAT_RGBA32, access=TextureAccess.TARGET,
        )
        self.frame.scale_mode = ScaleMode.NEAREST
        self.ui = SDLConsoleRender(SDLTilesetAtlas(renderer, ui_tileset))
        self._atlases: dict[tuple[Sheet, bool], Texture] = {}
        self._markers: dict[graphics.CombatMarker, Texture] = {}
        self._floor: GameMap | None = None
        self._terrain: Terrain = {}
        self._viewport: MapViewport | None = None

    def _atlas(self, sheet: Sheet, warm: bool) -> Texture:
        key = sheet, warm
        texture = self._atlases.get(key)
        if texture is None:
            pixels = load_atlas(sheet)
            if warm:
                pixels = pixels[:, :, [2, 1, 0, 3]]
            texture = self.renderer.upload_texture(pixels)
            texture.blend_mode = BlendMode.BLEND
            texture.scale_mode = ScaleMode.NEAREST
            self._atlases[key] = texture
        return texture

    def _draw_source(
        self, frame: Frame, x: int, y: int, tint: tuple[int, int, int],
        *, warm: bool = False, half: int | None = None,
    ) -> None:
        sheet = frame.sheet
        if not 0 <= frame.cell < sheet.columns * sheet.rows:
            raise ValueError(f"{sheet.filename}: missing tile {frame.cell}.")
        row, col = divmod(frame.cell, sheet.columns)
        size = sheet.cell_px
        source_x = col * size
        width = size
        if half is not None:
            width = size // 2
            offset = half * width
            source_x += offset
            x += offset
        texture = self._atlas(sheet, warm)
        texture.color_mod = tint
        self.renderer.copy(
            texture, (source_x, row * size, width, size), (x, y, width, size),
            flip=RendererFlip.HORIZONTAL if frame.flip_x else RendererFlip.NONE,
        )

    def _draw_material(
        self, tile: MaterialTile, x: int, y: int, tint: tuple[int, int, int], half: int | None = None,
    ) -> None:
        if isinstance(tile.material, FloorMaterial):
            material = BUNDLED.floor(tile.material)
        else:
            material = BUNDLED.wall(tile.material)
        self._draw_source(
            material.frame(tile.neighbors), x, y, tint,
            warm=material.swap_red_blue, half=half,
        )

    def _draw_terrain(self, game_map: GameMap, view: MapViewport) -> None:
        size = self.cell_px
        for y in range(view.top, view.bottom):
            pixel_y = (y - view.top + view.screen_y) * size
            for x in range(view.left, view.right):
                visible = game_map.visible[x, y]
                if not visible and not game_map.explored[x, y]:
                    continue
                pixel_x = (x - view.left + view.screen_x) * size
                tint = _LIT if visible else _REMEMBERED
                cell = self._terrain.get((x, y))
                if cell is None:
                    # Keep the console renderer's marker for unpainted cells.
                    default = tile_types.DEFAULT["light" if visible else "dark"]
                    red, green, blue = default["bg"]
                    self.renderer.draw_color = (int(red), int(green), int(blue), 255)
                    self.renderer.fill_rect((pixel_x, pixel_y, size, size))
                    red, green, blue = default["fg"]
                    self._draw_source(Frame(COOZ, ord("#")), pixel_x, pixel_y, (int(red), int(green), int(blue)))
                    continue
                self._draw_material(cell.base, pixel_x, pixel_y, tint, 0 if cell.right is not None else None)
                if cell.right is not None:
                    self._draw_material(cell.right, pixel_x, pixel_y, tint, 1)
                if cell.door is not None:
                    source = BUNDLED.sprite(cell.door).frames[0]
                    self._draw_source(source, pixel_x, pixel_y, tint)

    def _draw_entities(self, game_map: GameMap, view: MapViewport, now: float) -> None:
        size = self.cell_px
        for entity in game_map.render_entities(view, now):
            sprite = BUNDLED.sprite(entity.appearance.sprite)
            source = sprite.frame(entity.appearance.frame, entity.appearance.facing)
            anch_x, anch_y = sprite.anchor_px
            col, row = game_map.translate_to_window((entity.x, entity.y))
            tint = _LIT if game_map.visible[entity.x, entity.y] else _REMEMBERED
            self._draw_source(source, col * size + size // 2 - anch_x, (row + 1) * size - anch_y, tint)

    def _draw_effects(self, game_map: GameMap, view: MapViewport, now: float) -> None:
        size = self.cell_px
        for (x, y), markers in game_map.combat_markers(view, now).items():
            rect = (x * size, y * size, size, size)
            tint, strength = graphics.combat_tint(markers)
            self.renderer.draw_color = (*tint, round(strength * 255))
            self.renderer.fill_rect(rect)
            for marker in markers:
                texture = self._markers.get(marker)
                if texture is None:
                    pixels = np.zeros((size, size, 4), dtype=np.uint8)
                    graphics.paint_combat_marker(pixels, marker)
                    texture = self.renderer.upload_texture(pixels)
                    texture.blend_mode = BlendMode.BLEND
                    self._markers[marker] = texture
                self.renderer.copy(texture, dest=rect)

    def _draw_cursor(self, handler: SelectIndexHandler, view: MapViewport) -> None:
        x, y = handler.engine.mouse_location
        if not view.contains(x, y):
            return
        x, y = handler.engine.game_map.translate_to_window((x, y))
        size = self.cell_px
        left, top = x * size, y * size
        self.renderer.draw_color = (255, 255, 255, 48)
        self.renderer.fill_rect((left, top, size, size))
        self.renderer.draw_color = (255, 255, 255, 220)
        self.renderer.fill_rects((
            (left, top, size, 1), (left, top + size - 1, size, 1),
            (left, top + 1, 1, size - 2), (left + size - 1, top + 1, 1, size - 2),
        ))

    def _presentation_rect(self) -> tuple[int, int, int, int]:
        width, height = self.renderer.output_size
        scale = min(width / self.frame.width, height / self.frame.height)
        if scale >= 1:
            scale = int(scale)
        frame_width, frame_height = round(self.frame.width * scale), round(self.frame.height * scale)
        return (width - frame_width) // 2, (height - frame_height) // 2, frame_width, frame_height

    def draw(self, handler: EventHandler, console: Console) -> None:
        game_map = handler.engine.game_map
        if game_map is not self._floor:
            self._terrain = paint_terrain(game_map.base_map, game_map.room_styles)
            self._floor = game_map
        view = game_map.prepare_viewport(self.columns, self.map_rows)
        self._viewport = view
        size = self.cell_px
        renderer = self.renderer
        now = time.monotonic()
        with renderer.set_render_target(self.frame):
            renderer.draw_color = (0, 0, 0, 255)
            renderer.clear()
            renderer.clip_rect = (view.screen_x * size, view.screen_y * size, view.width * size, view.height * size)
            try:
                self._draw_terrain(game_map, view)
                self._draw_entities(game_map, view, now)
                renderer.draw_blend_mode = BlendMode.BLEND
                self._draw_effects(game_map, view, now)
                if isinstance(handler, SelectIndexHandler):
                    self._draw_cursor(handler, view)
            finally:
                renderer.clip_rect = None
                renderer.draw_blend_mode = BlendMode.NONE

            console.clear()
            console.rgba["bg"][:, :self.map_rows, 3] = 0
            handler.on_render(console, draw_map=False)
            overlay = self.ui.render(console)
            overlay.blend_mode = BlendMode.BLEND
            renderer.copy(overlay)

        renderer.draw_color = (0, 0, 0, 255)
        renderer.clear()
        dest = self._presentation_rect()
        if dest[2] and dest[3]:
            renderer.copy(self.frame, dest=dest)

    def convert_event(self, event: tcod.event.Event, game_map: GameMap) -> tcod.event.Event | None:
        if not isinstance(event, (tcod.event.MouseMotion, tcod.event.MouseButtonDown)):
            return event
        if self._viewport is None or game_map is not self._floor:
            return None
        left, top, width, height = self._presentation_rect()
        if not width or not height:
            return None
        x, y = self.renderer.coordinates_from_window(event.position)
        col = (x - left) * self.columns / width
        row = (y - top) * (self.map_rows + HUD_HEIGHT) / height
        if not self._viewport.contains_screen(col, row):
            return None
        converted = copy(event)
        converted.position = tcod.event.Point(col, row)
        return converted
