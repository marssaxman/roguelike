"""Adapt the art catalog to tcod's console and draw legacy composites."""

from dataclasses import dataclass
from functools import cache, lru_cache
from itertools import count

import numpy as np
import tcod
from numpy.typing import NDArray

from art_ids import Facing, FloorMaterial, Neighbors, SpriteId, WallMaterial
from art_pack import BUNDLED, COOZ, FRAME_OVERRIDES, ODDBALL, Frame, Material, load_sheet
from components.appearance import Appearance
from map_painter import MaterialTile, Terrain
import tile_types

_Glyphs = dict[int, NDArray[np.uint8]]
_tileset: tcod.tileset.Tileset
PUA_BEGIN = 0xE000
PUA_END = 0xF8FF


# Codepoints are internal to the console adapter. World data uses art names.
@cache
def _console_glyphs() -> tuple[
    dict[tuple[SpriteId, Facing, int], int],
    dict[FloorMaterial, int],
    dict[WallMaterial, int],
    int,
]:
    codes = count(PUA_BEGIN)
    sprite_glyphs = {}
    for key in SpriteId:
        sprite = BUNDLED.sprite(key)
        facings = tuple(Facing) if sprite.mirror_right else (Facing.LEFT,)
        for index in range(len(sprite.frames)):
            for facing in facings:
                sprite_glyphs[key, facing, index] = next(codes)

    next_terrain = count(next(codes), 16)
    floors = {material: next(next_terrain) for material in FloorMaterial}
    walls = {material: next(next_terrain) for material in WallMaterial}
    return sprite_glyphs, floors, walls, next(next_terrain)


_next_codepoint: int


def _alloc() -> int:
    global _next_codepoint
    codepoint = _next_codepoint
    assert codepoint <= PUA_END
    _next_codepoint += 1
    return codepoint


def sprite_glyph(key: SpriteId, facing: Facing = Facing.LEFT, frame: int = 0) -> int:
    sprite_glyphs, _, _, _ = _console_glyphs()
    sprite = BUNDLED.sprite(key)
    resolved_facing = facing if sprite.mirror_right else Facing.LEFT
    return sprite_glyphs[key, resolved_facing, frame % len(sprite.frames)]


def animate(appearance: Appearance, elapsed_ms: float) -> None:
    sprite = BUNDLED.sprite(appearance.sprite)
    if len(sprite.frames) > 1:
        appearance.frame_elapsed_ms += elapsed_ms
        if appearance.frame_elapsed_ms >= sprite.frame_ms:
            appearance.frame_elapsed_ms = 0.0
            appearance.frame = (appearance.frame + 1) % len(sprite.frames)


def build_ui_tileset() -> tcod.tileset.Tileset:
    """Assemble the font and border glyphs shared by both presentation paths."""
    cp437 = tcod.tileset.CHARMAP_CP437
    tileset = load_sheet(COOZ, cp437).tiles
    oddball = load_sheet(ODDBALL, cp437)
    tileset += {
        ord(target): oddball[ord(source)]
        for target, source in FRAME_OVERRIDES
        if ord(source) in oddball.tiles
    }

    return tileset


def build_console_tileset() -> tcod.tileset.Tileset:
    """Include map glyphs for the console comparison renderer."""
    tileset = build_ui_tileset()
    sheet_for = cache(load_sheet)
    game_glyphs: _Glyphs = {}

    def pixels_for(frame: Frame) -> NDArray[np.uint8]:
        pixels = sheet_for(frame.sheet)[frame.cell]
        return pixels[:, ::-1] if frame.flip_x else pixels

    def add_material(first: int, material: Material) -> None:
        for index in range(16):
            pixels = pixels_for(material.frame(Neighbors(index)))
            # Warm variants use the same stone drawing with red and blue swapped.
            game_glyphs[first + index] = pixels[:, :, [2, 1, 0, 3]] if material.swap_red_blue else pixels

    sprite_glyphs, floor_glyphs, wall_glyphs, _ = _console_glyphs()
    for floor, glyphs in floor_glyphs.items():
        add_material(glyphs, BUNDLED.floor(floor))
    for wall, glyphs in wall_glyphs.items():
        add_material(glyphs, BUNDLED.wall(wall))
    for (sprite, facing, index), glyph in sprite_glyphs.items():
        game_glyphs[glyph] = pixels_for(BUNDLED.sprite(sprite).frame(index, facing))

    tileset += game_glyphs
    return tileset


def _material_glyph(tile: MaterialTile) -> int:
    _, floor_glyphs, wall_glyphs, _ = _console_glyphs()
    if isinstance(tile.material, FloorMaterial):
        return floor_glyphs[tile.material] + tile.neighbors
    return wall_glyphs[tile.material] + tile.neighbors


def console_terrain(terrain: Terrain, shape: tuple[int, int]) -> NDArray[np.void]:
    window: NDArray[np.void] = np.full(shape, tile_types.DEFAULT, order="F")
    for position, cell in terrain.items():
        glyph = _material_glyph(cell.base)
        if cell.right is not None:
            glyph = adjoin(glyph, _material_glyph(cell.right))
        if cell.door is not None:
            glyph = composite(glyph, sprite_glyph(cell.door))
        window[position] = tile_types.terrain(glyph)
    return window


# Recycle these supplementary private-use glyphs each frame.
_COMBAT_GLYPH_START = 0xF0000
_combat_glyph_buffer = 0


@dataclass(frozen=True)
class CombatMarker:
    dx: int
    dy: int
    hit: bool
    frame: int


def draw_combat_markers(
    window: NDArray[np.void], markers_by_tile: dict[tuple[int, int], list[CombatMarker]]
) -> None:
    global _combat_glyph_buffer
    # SDL caches console cells by glyph, so alternate between two sets of slots.
    _combat_glyph_buffer ^= 1
    for slot, (position, markers) in enumerate(markers_by_tile.items()):
        tile = window[position]
        glyph = _COMBAT_GLYPH_START + 2 * slot + _combat_glyph_buffer
        _set_combat_effect_tile(int(tile["ch"]), markers, glyph)
        tile["ch"] = glyph


def _set_combat_effect_tile(base: int, markers: list[CombatMarker], glyph: int) -> None:
    """Draw impact sparks and deflection streaks over a rendered map tile."""
    pixels = _tileset.get_tile(base)
    tint, strength = combat_tint(markers)
    pixels[:, :, :3] = pixels[:, :, :3] * (1 - strength) + np.array(tint) * strength
    for marker in markers:
        paint_combat_marker(pixels, marker)
    _tileset[glyph] = pixels


def combat_tint(markers: list[CombatMarker]) -> tuple[tuple[int, int, int], float]:
    hit_frames = [marker.frame for marker in markers if marker.hit]
    if hit_frames:
        tint = (255, 73, 27)
        strength = 0.4 if min(hit_frames) == 0 else 0.15
    else:
        tint = (56, 119, 255)
        strength = 0.28 if any(marker.frame == 0 for marker in markers) else 0.12
    return tint, strength


def paint_combat_marker(pixels: NDArray[np.uint8], marker: CombatMarker) -> None:
    height, width = pixels.shape[:2]
    distance = 4 + marker.frame
    x = width // 2 + distance * marker.dx
    y = height // 2 + distance * marker.dy
    if marker.hit:
        radius = 2 - marker.frame
        spark = (255, 245, 184, 255) if marker.frame == 0 else (255, 167, 82, 255)
        pixels[y, x - radius:x + radius + 1] = spark
        pixels[y - radius:y + radius + 1, x] = spark
    else:
        offsets = np.arange(-3 + marker.frame, 4 - marker.frame)
        streak_x = x - marker.dy * offsets
        streak_y = y + marker.dx * offsets
        streak = (212, 251, 255, 255) if marker.frame == 0 else (153, 220, 255, 255)
        backing = (57, 129, 255, 255) if marker.frame == 0 else (49, 95, 184, 255)
        pixels[streak_y - 2 * marker.dy, streak_x - 2 * marker.dx] = (24, 36, 79, 255)
        pixels[streak_y - marker.dy, streak_x - marker.dx] = backing
        pixels[streak_y - marker.dy, streak_x] = backing
        pixels[streak_y, streak_x - marker.dx] = backing
        pixels[streak_y, streak_x] = streak


@lru_cache(maxsize=None)
def composite(below: int, above: int) -> int:
    """Layer one tile on another to create a new tile."""
    global _tileset
    below_tile = _tileset.get_tile(below)
    above_tile = _tileset.get_tile(above)
    source_rgb = above_tile[..., :3]
    dest_rgb = below_tile[..., :3]
    # Keep the alpha axis for broadcasting over RGB.
    source_alpha = above_tile[..., 3:] / 255.0
    dest_alpha = below_tile[..., 3:] / 255.0
    alpha = source_alpha + dest_alpha * (1 - source_alpha)
    rgb_sum = source_rgb * source_alpha + dest_rgb * dest_alpha * (1 - source_alpha)
    # Pixels with zero alpha in both layers stay transparent black.
    rgb = np.divide(rgb_sum, alpha, out=np.zeros_like(rgb_sum), where=alpha != 0)
    out_rgba = np.dstack((rgb, alpha * 255)).astype(np.uint8)
    # Allocate a new codepoint and store the new tile image
    out_code = _alloc()
    _tileset[out_code] = out_rgba
    return out_code

@lru_cache(maxsize=None)
def adjoin(left: int, right: int) -> int:
    """Combine the left half of one tile with the right half of another."""
    global _tileset
    left_tile = _tileset.get_tile(left)
    right_tile = _tileset.get_tile(right)
    assert left_tile.shape == right_tile.shape
    outRGBA = np.zeros_like(left_tile)
    half_width = left_tile.shape[0] // 2
    outRGBA[::,:half_width,...] = left_tile[::,:half_width,...]
    outRGBA[::,half_width:,...] = right_tile[::,half_width:,...]
    out_code = _alloc()
    _tileset[out_code] = outRGBA
    return out_code


def set_render_tileset(tileset: tcod.tileset.Tileset) -> None:
    """Bind a freshly assembled tileset for runtime drawing in a new console."""
    global _tileset, _next_codepoint, _combat_glyph_buffer
    _tileset = tileset
    _, _, _, _next_codepoint = _console_glyphs()
    _combat_glyph_buffer = 0
    composite.cache_clear()
    adjoin.cache_clear()
