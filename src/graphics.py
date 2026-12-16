"""Bundled console art and the runtime composites built from it."""

from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import tcod
from numpy.typing import NDArray
from PIL import Image

from components import appearance

_CELL_SIZE = 16
_Glyphs = dict[int, NDArray[np.uint8]]
_tileset: tcod.tileset.Tileset


@dataclass(frozen=True)
class _TileSheet:
    path: Path
    tiles: tcod.tileset.Tileset

    def __getitem__(self, index: int) -> NDArray[np.uint8]:
        try:
            return self.tiles[index]
        except KeyError as exc:
            raise ValueError(f"{self.path}: missing tile {index}.") from exc


# Basic multilingual plane private use area: 6400 code points
PUA_BEGIN = 0xE000
PUA_END = 0xF8FF

_next_codepoint = PUA_BEGIN
def _alloc():
    global _next_codepoint
    ret = _next_codepoint
    _next_codepoint += 1
    # in future, switch from the BMP PUA to the plane 15 PUA
    assert _next_codepoint <= PUA_END
    return ret

def _alloc_pair():
    return _alloc(), _alloc()

def _alloc_actor():
    # inner pairs are the left and right directionals
    # outer pair represents 0/1 animation frames
    return _alloc_pair(), _alloc_pair()


class TileGroup:
    """Group of tile codes related by LARB proximity."""
    sheet_offsets: tuple[int, ...]

    def __init__(self):
        self._codes = [_alloc() for _ in range(16)]

    def index(
        self,
        *,
        left: bool=False,
        above: bool=False,
        right: bool=False,
        below: bool=False
    ):
        index = 0
        index += 8 if left else 0
        index += 4 if above else 0
        index += 2 if right else 0
        index += 1 if below else 0
        return index

    def pick(self, **kwargs):
        return self._codes[self.index(**kwargs)]

    def add_glyphs(
        self, glyphs: _Glyphs, sheet: _TileSheet, start: int, *, warm: bool = False,
    ) -> None:
        for codepoint, offset in zip(self._codes, self.sheet_offsets, strict=True):
            pixels = sheet[start + offset]
            # The warm variants use DawnLike's cool stone with red and blue swapped.
            glyphs[codepoint] = pixels[:, :, [2, 1, 0, 3]] if warm else pixels


class FloorTiles(TileGroup):
    sheet_offsets = (5, 3, 25, 0, 45, 24, 42, 21, 27, 2, 26, 1, 44, 23, 43, 22)


class WallTiles(TileGroup):
    sheet_offsets = (21, 20, 1, 0, 20, 20, 40, 23, 1, 2, 1, 4, 42, 25, 44, 24)


def _actor_appearance(quad):
    # Using an actor quad returned by _alloc_actor(), create an Appearance
    return appearance.Looped((
        appearance.Directional(
            left=appearance.Static(char=quad[0][0]),
            right=appearance.Static(char=quad[0][1]),
        ),
        appearance.Directional(
            left=appearance.Static(char=quad[1][0]),
            right=appearance.Static(char=quad[1][1]),
        ),
    ))


# We have to store the codepoints we allocated, instead of just passing them
# directly in to the appearance constructor, so we can load the relevant
# graphic tiles in later.
_PLAYER = _alloc_actor()
player = _actor_appearance(_PLAYER)

_RAT = _alloc_actor()
rat = _actor_appearance(_RAT)

_ARMORED_RAT = _alloc_actor()
armored_rat = _actor_appearance(_ARMORED_RAT)

_ORC = _alloc_actor()
orc = _actor_appearance(_ORC)

_SOLDIER =_alloc_actor()
soldier =_actor_appearance(_SOLDIER)

_TROLL = _alloc_actor()
troll = _actor_appearance(_TROLL)

_GIANT =_alloc_actor()
giant =_actor_appearance(_GIANT)

_ARCHER =_alloc_actor()
archer =_actor_appearance(_ARCHER)


# The rest of these are just codepoints.
corpse = appearance.Static(_alloc(), (191, 0, 0))

DOOR_H = _alloc()
DOOR_V = _alloc()
door_outside = appearance.Static(_alloc(), (0x80,0x80,0x80))

FLOOR_STONE = [FloorTiles() for _ in range(8)]
FLOOR_WOOD = [FloorTiles() for _ in range(4)]
FLOORS = {
    **{f"stone-{n}": tile for n, tile in enumerate(FLOOR_STONE[:4], 1)},
    **{f"warm-stone-{n}": tile for n, tile in enumerate(FLOOR_STONE[4:], 1)},
    **{f"wood-{n}": tile for n, tile in enumerate(FLOOR_WOOD, 1)},
}
WALL_BRICK = [WallTiles() for _ in range(8)]
WALL_ROCK = [WallTiles() for _ in range(8)]
WALL_STRIPE = [WallTiles() for _ in range(12)]
WALLS = {
    **{f"brick-{n}": tile for n, tile in enumerate(WALL_BRICK[:4], 1)},
    **{f"warm-brick-{n}": tile for n, tile in enumerate(WALL_BRICK[4:], 1)},
    **{f"rock-{n}": tile for n, tile in enumerate(WALL_ROCK, 1)},
    **{f"stripe-{n}": tile for n, tile in enumerate(WALL_STRIPE, 1)},
}

stairs_up = appearance.Static(_alloc())
stairs_down = appearance.Static(_alloc())

POTION = _alloc()
SCROLL = _alloc()
_AMULET_OF_YENDOR=(_alloc(), _alloc())
amulet_of_yendor = appearance.Looped([
    appearance.Static(_AMULET_OF_YENDOR[0]),
    appearance.Static(_AMULET_OF_YENDOR[1]),
])

pantry_shelves = appearance.Static(_alloc())
kitchen_oven = appearance.Static(_alloc())
kitchen_counter = appearance.Static(_alloc())
# Keep this glyph outside the range used for saved terrain composites.
RATION = PUA_END

_FIRST_COMPOSITE_GLYPH = _next_codepoint


# Each entry is (console glyph, Oddball source glyph). Cooz supplies the
# fallback when an Oddball override is absent.
_FRAME_OVERRIDES = (
    ("┌", "╔"), ("─", "═"), ("┐", "╗"),
    ("│", "║"), ("└", "╚"), ("┘", "╝"),
)


def _load_sheet(
    filename: str, columns: int, rows: int, charmap: Iterable[int] | None = None,
) -> _TileSheet:
    path = Path("assets", filename)
    expected = (columns * _CELL_SIZE, rows * _CELL_SIZE)
    with Image.open(path) as image:
        if image.size != expected:
            raise ValueError(
                f"{path}: expected a {expected[0]}×{expected[1]} tilesheet, "
                f"found {image.width}×{image.height}."
            )
        if charmap is None:
            # The indexed sprite sheets use cell zero. libtcod reserves it
            # as a blank, so copy its original RGBA pixels from the PNG.
            first_tile = np.array(image.crop((0, 0, _CELL_SIZE, _CELL_SIZE)).convert("RGBA"))

    sheet = tcod.tileset.load_tilesheet(
        path, columns, rows, range(columns * rows) if charmap is None else charmap,
    )
    if charmap is None:
        sheet[0] = first_tile
    return _TileSheet(path, sheet)


def _frame_glyphs(oddball: _TileSheet) -> _Glyphs:
    return {
        ord(target): oddball[ord(source)]
        for target, source in _FRAME_OVERRIDES
        if ord(source) in oddball.tiles
    }


def _add_terrain_glyphs(glyphs: _Glyphs) -> None:
    floor = _load_sheet("DawnLike/Objects/Floor.png", 21, 39)
    for stone, warm_stone, start in zip(FLOOR_STONE[:4], FLOOR_STONE[4:], (63, 126, 189, 252), strict=True):
        stone.add_glyphs(glyphs, floor, start)
        warm_stone.add_glyphs(glyphs, floor, start, warm=True)
    for wood, start in zip(FLOOR_WOOD, (322, 385, 448, 511), strict=True):
        wood.add_glyphs(glyphs, floor, start)

    wall = _load_sheet("DawnLike/Objects/Wall.png", 20, 51)
    for brick, warm_brick, start in zip(WALL_BRICK[:4], WALL_BRICK[4:], (60, 120, 180, 240), strict=True):
        brick.add_glyphs(glyphs, wall, start)
        warm_brick.add_glyphs(glyphs, wall, start, warm=True)
    for rock, start in zip(WALL_ROCK, (307, 367, 427, 487, 314, 374, 434, 494), strict=True):
        rock.add_glyphs(glyphs, wall, start)
    for stripe, start in zip(
        WALL_STRIPE, (540, 547, 554, 600, 607, 614, 660, 667, 674, 720, 727, 734), strict=True,
    ):
        stripe.add_glyphs(glyphs, wall, start)


def _add_mirrored_glyphs(
    glyphs: _Glyphs, facings: tuple[int, int], pixels: NDArray[np.uint8],
) -> None:
    left, right = facings
    glyphs[left] = pixels
    glyphs[right] = pixels[:, ::-1]


def _add_actor_glyphs(glyphs: _Glyphs) -> None:
    for frame in range(2):
        player_sheet = _load_sheet(f"DawnLike/Characters/Player{frame}.png", 8, 15)
        _add_mirrored_glyphs(glyphs, _PLAYER[frame], player_sheet[0])
        _add_mirrored_glyphs(glyphs, _ARCHER[frame], player_sheet[3 * 8 + 2])

        rodent = _load_sheet(f"DawnLike/Characters/Rodent{frame}.png", 8, 4)
        _add_mirrored_glyphs(glyphs, _RAT[frame], rodent[9])
        _add_mirrored_glyphs(glyphs, _ARMORED_RAT[frame], rodent[11])

        humanoid = _load_sheet(f"DawnLike/Characters/Humanoid{frame}.png", 8, 27, range(8 * 17))
        for actor, index in ((_TROLL, 8), (_ORC, 64), (_SOLDIER, 32)):
            _add_mirrored_glyphs(glyphs, actor[frame], humanoid[index])

        if frame == 1:
            # Cell 168 is outside the legacy mapping. Keep the Giant's
            # existing blank fallback while its art fix is tracked in rog-sigz.
            giant = humanoid.tiles.get_tile(168)
            for facings in _GIANT:
                _add_mirrored_glyphs(glyphs, facings, giant)


def _add_object_glyphs(glyphs: _Glyphs) -> None:
    # Each assignment is (console codepoint, source cell index).
    for filename, columns, rows, assignments in (
        ("DawnLike/Objects/Door0.png", 8, 6, ((DOOR_H, 0), (DOOR_V, 1), (door_outside.char, 45))),
        ("DawnLike/Objects/Decor0.png", 8, 22, (
            (pantry_shelves.char, 4 * 8 + 3), (kitchen_oven.char, 5 * 8 + 1), (kitchen_counter.char, 5 * 8 + 3),
        )),
        ("DawnLike/Items/Potion.png", 8, 5, ((POTION, 0),)),
        ("DawnLike/Items/Food.png", 8, 6, ((RATION, 4 * 8 + 1),)),
        ("DawnLike/Items/Scroll.png", 8, 6, ((SCROLL, 0),)),
        ("Redjack17.png", 16, 16, ((corpse.char, 35), (stairs_up.char, 3 * 16 + 12), (stairs_down.char, 3 * 16 + 14))),
    ):
        sheet = _load_sheet(filename, columns, rows)
        glyphs.update((codepoint, sheet[index]) for codepoint, index in assignments)

    amulet = _load_sheet("DawnLike/Items/Amulet.png", 8, 3)
    glyphs[_AMULET_OF_YENDOR[0]] = amulet[2 * 8 + 1]
    glyphs[_AMULET_OF_YENDOR[1]] = amulet[2 * 8][:, ::-1]


def build_console_tileset() -> tcod.tileset.Tileset:
    """Assemble the bundled font, frame overrides and game art for a new console."""
    cp437 = tcod.tileset.CHARMAP_CP437
    tileset = _load_sheet("Cooz_curses_square_16x16.png", 16, 16, cp437).tiles
    tileset += _frame_glyphs(_load_sheet("Oddball_16x16.png", 16, 16, cp437))

    game_glyphs: _Glyphs = {}
    _add_terrain_glyphs(game_glyphs)
    _add_actor_glyphs(game_glyphs)
    _add_object_glyphs(game_glyphs)
    tileset += game_glyphs
    return tileset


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
    window: np.ndarray, markers_by_tile: dict[tuple[int, int], list[CombatMarker]]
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
    height, width = pixels.shape[:2]
    hit_frames = [marker.frame for marker in markers if marker.hit]
    if hit_frames:
        tint = (255, 73, 27)
        strength = 0.4 if min(hit_frames) == 0 else 0.15
    else:
        tint = (56, 119, 255)
        strength = 0.28 if any(marker.frame == 0 for marker in markers) else 0.12
    pixels[:, :, :3] = pixels[:, :, :3] * (1 - strength) + np.array(tint) * strength

    for marker in markers:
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

    _tileset[glyph] = pixels


@lru_cache(maxsize=None)
def composite(below: int, above: int):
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
def adjoin(left: int, right: int):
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
    _next_codepoint = _FIRST_COMPOSITE_GLYPH
    _combat_glyph_buffer = 0
    composite.cache_clear()
    adjoin.cache_clear()
