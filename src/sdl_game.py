"""Draw the SDL map and the tcod interface in renderer coordinates."""
from __future__ import annotations

from dataclasses import dataclass
import time

import numpy as np
from numpy.typing import NDArray
import tcod.event
from tcod import lib
from tcod.console import Console
from tcod.render import SDLConsoleRender, SDLTilesetAtlas
from tcod.sdl.render import BlendMode, LogicalPresentation, Renderer, RendererFlip, ScaleMode, Texture
from tcod.tileset import Tileset

from art_ids import FloorMaterial, SpriteId
from art_pack import ArtPack, BUNDLED, COOZ, Frame, Sheet, load_atlas
import color
from game_map import GameMap, MapViewport
from entity import Actor
from furnishing import Kind, RectSite
from furniture_movement import profile
import graphics
from furniture_art import furniture_frames
from input_handlers import (
    AreaRangedAttackHandler, BaseEventHandler, EventHandler, InventoryHandler, RestingEventHandler, SelectIndexHandler,
)
from map_painter import MaterialTile, Terrain, paint_terrain
from render_functions import HUD_HEIGHT

_LIT = (255, 255, 255)
_REMEMBERED = (95, 95, 127)
# The original 60×32 presentation at 16 pixels defines the default map magnification.
_MAP_REFERENCE_SIZE = (960, 512)
_DEFAULT_MAP_CELL_PX = 16
_MIN_ZOOM_VIEW = (20, 12)


@dataclass(frozen=True)
class MapPresentation:
    """The world cells and exact output pixels occupied by the visible map."""

    view: MapViewport
    left: int
    top: int
    cell_px: int

    @property
    def rect(self) -> tuple[int, int, int, int]:
        return self.left, self.top, self.view.width * self.cell_px, self.view.height * self.cell_px

    def cell_rect(self, x: int, y: int) -> tuple[int, int, int, int]:
        size = self.cell_px
        return self.left + (x - self.view.left) * size, self.top + (y - self.view.top) * size, size, size

    def pick(self, x: float, y: float) -> tuple[int, int] | None:
        left, top, width, height = self.rect
        if left <= x < left + width and top <= y < top + height:
            col, row = int((x - left) // self.cell_px), int((y - top) // self.cell_px)
            return self.view.left + col, self.view.top + row
        return None


def _scale_cells(pixels: NDArray[np.uint8], source_px: int, cell_px: int) -> NDArray[np.uint8]:
    """Sample at pixel centers inside each atlas cell before uploading to SDL."""
    if source_px == cell_px:
        return pixels
    # Explicit sampling keeps integer enlargement exact on renderers that shift columns at 3x.
    samples = (2 * np.arange(cell_px) + 1) * source_px // (2 * cell_px)
    rows, columns = (np.arange(length // source_px) * source_px for length in pixels.shape[:2])
    y = (rows[:, None] + samples).ravel()
    x = (columns[:, None] + samples).ravel()
    scaled: NDArray[np.uint8] = pixels[y[:, None], x]
    return scaled


class SDLGame:
    """Own the reusable textures and the layout of the last drawn frame."""

    def __init__(
        self, renderer: Renderer, ui_tileset: Tileset, columns: int, rows: int,
        *, cell_px: int | None = None, pack: ArtPack = BUNDLED, zoomed: bool = False,
    ) -> None:
        if cell_px is not None and cell_px < 1:
            raise ValueError("Display cell size must be positive.")
        self.renderer = renderer
        self._pack = pack
        self._fixed_cell_px = cell_px
        self._cell_px = _DEFAULT_MAP_CELL_PX if cell_px is None else cell_px
        self._zoomed = zoomed
        self.columns, self.rows = columns, rows
        self.ui_native_size = columns * ui_tileset.tile_width, rows * ui_tileset.tile_height
        self.ui: SDLConsoleRender | None = SDLConsoleRender(SDLTilesetAtlas(renderer, ui_tileset))
        self._atlases: dict[tuple[Sheet, bool], Texture] = {}
        self._markers: dict[graphics.CombatMarker, Texture] = {}
        self._outlines: dict[Frame, Texture] = {}
        self._arcs: dict[int, Texture] = {}
        self._floor: GameMap | None = None
        self._terrain: Terrain = {}
        self._furniture: dict[tuple[int, int], Frame] = {}
        self._map: MapPresentation | None = None
        self._output_size = (0, 0)
        self._ui_rect = (0, 0, 0, 0)
        self._ui_blocks: NDArray[np.bool_] | None = None

    def toggle_zoom(self) -> bool:
        self._zoomed = not self._zoomed
        return self._zoomed

    def release_textures(self) -> None:
        """Release renderer-owned resources before the context destroys its SDL renderer."""
        self._atlases.clear()
        self._markers.clear()
        self._outlines.clear()
        self._arcs.clear()
        self.ui = None

    def _atlas(self, sheet: Sheet, warm: bool) -> Texture:
        key = sheet, warm
        texture = self._atlases.get(key)
        if texture is None:
            pixels = load_atlas(sheet)
            if warm:
                pixels = pixels[:, :, [2, 1, 0, 3]]
            texture = self.renderer.upload_texture(_scale_cells(pixels, sheet.cell_px, self._cell_px))
            texture.blend_mode = BlendMode.BLEND
            texture.scale_mode = ScaleMode.NEAREST
            self._atlases[key] = texture
        return texture

    def _draw_source(
        self, frame: Frame, x: int, y: int, tint: tuple[int, int, int],
        *, warm: bool = False, half: int | None = None,
        dest: tuple[int, int, int, int] | None = None, angle: float = 0,
    ) -> None:
        sheet = frame.sheet
        if not 0 <= frame.cell < sheet.columns * sheet.rows:
            raise ValueError(f"{sheet.filename}: missing tile {frame.cell}.")
        row, col = divmod(frame.cell, sheet.columns)
        size = self._cell_px
        source_x = col * size
        width = size
        if half == 0:
            width = size // 2
        elif half == 1:
            offset = size // 2
            width = size - offset
            source_x += offset
            x += offset
        if width == 0:
            return
        texture = self._atlas(sheet, warm)
        texture.color_mod = tint
        self.renderer.copy(
            texture, (source_x, row * size, width, size), dest or (x, y, width, size),
            angle=angle,
            flip=RendererFlip.HORIZONTAL if frame.flip_x else RendererFlip.NONE,
        )

    def _draw_material(
        self, tile: MaterialTile, x: int, y: int, tint: tuple[int, int, int], half: int | None = None,
    ) -> None:
        if isinstance(tile.material, FloorMaterial):
            material = self._pack.floor(tile.material)
        else:
            material = self._pack.wall(tile.material)
        self._draw_source(
            material.frame(tile.neighbors), x, y, tint,
            warm=material.swap_red_blue, half=half,
        )

    def _draw_terrain(self, game_map: GameMap, layout: MapPresentation) -> None:
        view = layout.view
        for y in range(view.top, view.bottom):
            for x in range(view.left, view.right):
                visible = game_map.visible[x, y]
                if not visible and not game_map.explored[x, y]:
                    continue
                rect = layout.cell_rect(x, y)
                pixel_x, pixel_y = rect[:2]
                tint = _LIT if visible else _REMEMBERED
                cell = self._terrain.get((x, y))
                if cell is None:
                    self.renderer.draw_color = (200, 180, 50, 255) if visible else (50, 50, 150, 255)
                    self.renderer.fill_rect(rect)
                    marker_tint = _LIT if visible else (127, 127, 127)
                    self._draw_source(Frame(COOZ, ord("#")), pixel_x, pixel_y, marker_tint)
                    continue
                self._draw_material(cell.base, pixel_x, pixel_y, tint, 0 if cell.right is not None else None)
                if cell.right is not None:
                    self._draw_material(cell.right, pixel_x, pixel_y, tint, 1)
                door = game_map.door_at.get((x, y))
                if door is not None:
                    sprite_id = door.parent.appearance.sprite
                    is_open = door.is_open if visible else (x, y) in game_map.remembered_open_doors
                    if is_open:
                        sprite_id = (SpriteId.DOOR_VERTICAL_OPEN if sprite_id is SpriteId.DOOR_VERTICAL
                                     else SpriteId.DOOR_HORIZONTAL_OPEN)
                    sprite = self._pack.sprite(sprite_id)
                    self._draw_source(sprite.frames[0], pixel_x, pixel_y, tint, angle=sprite.angle)

    def _draw_furniture(self, game_map: GameMap, layout: MapPresentation) -> None:
        for (x, y), frame in self._furniture.items():
            if not layout.view.contains(x, y):
                continue
            if game_map.visible[x, y] or game_map.explored[x, y]:
                tint = _LIT if game_map.visible[x, y] else _REMEMBERED
                self._draw_source(frame, *layout.cell_rect(x, y)[:2], tint)

    def _draw_reaction(
        self, source: Frame, dest: tuple[int, int, int, int], angle: float, age: float,
    ) -> None:
        # A mirrored sprite shares the same mask. Apply the body's exact pose
        # and anchor to the padded outline before drawing the body over it.
        key = Frame(source.sheet, source.cell)
        texture = self._outlines.get(key)
        if texture is None:
            texture = self.renderer.upload_texture(graphics.alarm_outline(key))
            texture.blend_mode = BlendMode.BLEND
            texture.scale_mode = ScaleMode.NEAREST
            self._outlines[key] = texture
        duration = graphics.AlarmEffect.REACTION.value
        texture.alpha_mod = round(255 * min(1., (duration - age) / (duration - graphics.REACTION_HOLD)))
        x, y, width, height = dest
        pad = max(1, round(self._cell_px / source.sheet.cell_px))
        self.renderer.copy(
            texture, dest=(x - pad, y - pad, width + 2 * pad, height + 2 * pad),
            angle=angle, flip=RendererFlip.HORIZONTAL if source.flip_x else RendererFlip.NONE,
        )

    def _draw_warnings(self, game_map: GameMap, layout: MapPresentation, now: float) -> None:
        for (actor, effect), start in game_map.alarm_effects.items():
            if effect is not graphics.AlarmEffect.WARNING or not layout.view.contains(actor.x, actor.y):
                continue
            x, y, size, _ = layout.cell_rect(actor.x, actor.y)
            for delay in (0., graphics.WAVE_DELAY):
                progress = (now - start - delay) / (effect.value - graphics.WAVE_DELAY)
                if not 0 <= progress < 1:
                    continue
                inner, outer = graphics.WAVE_RADIUS
                radius = max(1, round(size * (inner + (outer - inner) * progress)))
                texture = self._arcs.get(radius)
                if texture is None:
                    pixels = graphics.warning_arcs(radius, max(1, round(size / 16)))
                    texture = self.renderer.upload_texture(pixels)
                    texture.blend_mode = BlendMode.BLEND
                    self._arcs[radius] = texture
                texture.alpha_mod = round(255 * (1 - progress))
                offset = (size - texture.width) // 2
                self.renderer.copy(texture, dest=(x + offset, y + offset, texture.width, texture.height))

    def _draw_entities(
        self, game_map: GameMap, layout: MapPresentation, now: float, *, resting: bool = False,
    ) -> None:
        from household.ai import HouseholdAI
        for entity in game_map.render_entities(layout.view, now, self._pack):
            sprite = self._pack.sprite(entity.appearance.sprite)
            source = sprite.frame(entity.appearance.frame, entity.appearance.facing)
            anchor_x, anchor_y = sprite.anchor_px
            x, y, size, _ = layout.cell_rect(entity.x, entity.y)
            source_px = source.sheet.cell_px
            tint = _LIT if game_map.visible[entity.x, entity.y] else _REMEMBERED
            item = game_map.furniture_at.get((entity.x, entity.y))
            traversal = profile(item)
            reclining = (
                isinstance(entity, Actor) and (resting and entity is game_map.engine.player
                    or isinstance(entity.ai, HouseholdAI) and entity.ai.observable_activity in ("asleep", "lying down")) and item is not None
                and item.offering.kind is Kind.BED
            )
            angle = 0
            if isinstance(entity, Actor) and entity.is_alive and traversal is not None and (traversal.seating or reclining):
                # Compact seated and reclining sprites leave the furnishing
                # visible. Each body stays within its authoritative map cell.
                width = max(1, size * 9 // 10)
                height = max(1, size * 4 // 5)
                if reclining and item is not None:
                    if isinstance(item.site, RectSite):
                        angle = {"north": 0, "east": 90, "south": 180, "west": 270}[item.site.pose.back]
                    width = max(1, size * 4 // 5)
                    height = max(1, size * 9 // 10)
                dest = (x + (size - width) // 2, y + (size - height) // 2, width, height)
            else:
                dest = (x + size // 2 - anchor_x * size // source_px, y + size - anchor_y * size // source_px,
                        size, size)
            if game_map.alarm_effects and isinstance(entity, Actor):
                start = game_map.alarm_effects.get((entity, graphics.AlarmEffect.REACTION))
                if start is not None:
                    self._draw_reaction(source, dest, angle, now - start)
            self._draw_source(source, x, y, tint, dest=dest, angle=angle)

    def _draw_effects(self, game_map: GameMap, layout: MapPresentation, now: float) -> None:
        for position, markers in game_map.combat_markers(layout.view, now).items():
            rect = layout.cell_rect(*position)
            tint, strength = graphics.combat_tint(markers)
            self.renderer.draw_color = (*tint, round(strength * 255))
            self.renderer.fill_rect(rect)
            for marker in markers:
                texture = self._markers.get(marker)
                if texture is None:
                    size = BUNDLED.cell_px
                    pixels = np.zeros((size, size, 4), dtype=np.uint8)
                    graphics.paint_combat_marker(pixels, marker)
                    texture = self.renderer.upload_texture(_scale_cells(pixels, size, self._cell_px))
                    texture.blend_mode = BlendMode.BLEND
                    self._markers[marker] = texture
                self.renderer.copy(texture, dest=rect)

    def _draw_cursor(self, handler: SelectIndexHandler, layout: MapPresentation) -> None:
        left, top, size, _ = layout.cell_rect(*handler.engine.mouse_location)
        cursor_color = handler.cursor_color
        self.renderer.draw_color = (*cursor_color, 48)
        self.renderer.fill_rect((left, top, size, size))
        self.renderer.draw_color = (*cursor_color, 220)
        self._outline(left, top, size)
        if isinstance(handler, AreaRangedAttackHandler):
            x, y, cells = handler.preview_bounds()
            left, top, size, _ = layout.cell_rect(x, y)
            self.renderer.draw_color = (*color.red, 255)
            self._outline(left, top, cells * size)

    def _outline(self, left: int, top: int, size: int) -> None:
        # tcod 21.2.5's Renderer.draw_rect calls SDL_RenderFillRects.
        if not lib.SDL_RenderRects(self.renderer.p, ((left, top, size, size),), 1):
            raise RuntimeError(tcod.ffi.string(lib.SDL_GetError()).decode())

    def _draw_map(self, handler: EventHandler, layout: MapPresentation) -> None:
        if not layout.view.width or not layout.view.height:
            return
        game_map = handler.engine.game_map
        renderer = self.renderer
        now = time.monotonic()
        if game_map.alarm_effects:
            game_map.prune_alarm_effects(now)
        renderer.clip_rect = layout.rect
        try:
            self._draw_terrain(game_map, layout)
            self._draw_furniture(game_map, layout)
            if game_map.alarm_effects:
                self._draw_warnings(game_map, layout, now)
            self._draw_entities(game_map, layout, now, resting=isinstance(handler, RestingEventHandler))
            renderer.draw_blend_mode = BlendMode.BLEND
            self._draw_effects(game_map, layout, now)
            if isinstance(handler, SelectIndexHandler):
                self._draw_cursor(handler, layout)
        finally:
            renderer.clip_rect = None
            renderer.draw_blend_mode = BlendMode.NONE

    def _draw_ui(self, handler: EventHandler, console: Console, layout: MapPresentation) -> None:
        console.clear()
        console.rgba["bg"][:, :-HUD_HEIGHT, 3] = 0
        if isinstance(handler, InventoryHandler):
            player = handler.engine.player
            x, _, size, _ = layout.cell_rect(player.x, player.y)
            handler.on_render(console, player_on_left=2 * x + size < self._output_size[0])
        else:
            handler.on_render(console)
        assert self.ui is not None
        overlay = self.ui.render(console)
        overlay.blend_mode = BlendMode.BLEND
        overlay.scale_mode = ScaleMode.NEAREST
        self.renderer.copy(overlay, dest=self._ui_rect)
        self._ui_blocks = console.rgba["bg"][:, :, 3] != 0

    def draw(self, handler: EventHandler, console: Console) -> None:
        renderer = self.renderer
        # The tcod menu can set a logical size. Gameplay uses output pixels.
        if renderer.logical_size is not None:
            renderer.set_logical_presentation((0, 0), LogicalPresentation.DISABLED)
        width, height = self._output_size = renderer.output_size
        self._map = None
        if not width or not height:
            return
        game_map = handler.engine.game_map
        if game_map is not self._floor:
            self._terrain = paint_terrain(game_map.base_map, game_map.room_styles)
            self._furniture = furniture_frames(self._pack, game_map.furnished_rooms,
                                               {room.id: room.tiles() for room in game_map.base_map.rooms})
            self._floor = game_map

        native_width, native_height = self.ui_native_size
        ui_scale = min(width / native_width, height / native_height)
        if ui_scale >= 1:
            ui_scale = int(ui_scale)
        ui_width, ui_height = max(1, round(native_width * ui_scale)), max(1, round(native_height * ui_scale))
        self._ui_rect = (width - ui_width) // 2, height - ui_height, ui_width, ui_height
        hud_height = (HUD_HEIGHT * ui_height + self.rows - 1) // self.rows
        map_height = height - hud_height
        size = self._fixed_cell_px
        if size is None:
            reference_width, reference_height = _MAP_REFERENCE_SIZE
            size = _DEFAULT_MAP_CELL_PX * max(1, min(width // reference_width, height // reference_height))
        # Keep the requested zoom, falling back to the normal size when the
        # available map area is too small to show a useful neighborhood.
        min_columns, min_rows = _MIN_ZOOM_VIEW
        if self._zoomed and width // (2 * size) >= min_columns and map_height // (2 * size) >= min_rows:
            size *= 2
        if size != self._cell_px:
            self._cell_px = size
            self._atlases.clear()
            self._markers.clear()
            self._arcs.clear()
        target = handler.engine.mouse_location if isinstance(handler, SelectIndexHandler) else None
        view = game_map.get_viewport(width // size, map_height // size, target=target)
        layout = MapPresentation(view, (width - view.width * size) // 2, (map_height - view.height * size) // 2, size)

        renderer.draw_color = (0, 0, 0, 255)
        renderer.clear()
        self._draw_map(handler, layout)
        self._draw_ui(handler, console, layout)
        self._map = layout

    def pick(self, position: tuple[float, float], game_map: GameMap) -> tuple[int, int] | None:
        """Resolve a raw window position against the frame the player can see."""
        layout = self._map
        if layout is None or game_map is not self._floor or self.renderer.output_size != self._output_size:
            return None
        x, y = self.renderer.coordinates_from_window(position)
        location = layout.pick(x, y)
        if location is None:
            return None
        left, top, width, height = self._ui_rect
        if self._ui_blocks is not None and left <= x < left + width and top <= y < top + height:
            col = int((x - left) * self.columns / width)
            row = int((y - top) * self.rows / height)
            if self._ui_blocks[col, row]:
                return None
        return location

    def handle_event(self, handler: EventHandler, event: tcod.event.Event) -> BaseEventHandler:
        if isinstance(event, (tcod.event.MouseMotion, tcod.event.MouseButtonDown)):
            location = self.pick(event.position, handler.engine.game_map)
            if location is None:
                return handler
            return handler.handle_map_pointer(event, location)
        return handler.handle_events(event)
