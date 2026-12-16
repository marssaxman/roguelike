
import tcod
from components import appearance
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from PIL import Image

"""
Load the graphic tiles we will use from the files in the assets directory.
Allocate a private-use codepoint for each graphic.
Create appearances which govern the use and animation of these graphics.

The main program must call `load_into`, passing in the tcod tileset. This will
load all the graphics into the tileset under the allocated codepoints.

Published codepoints are names in ALL_CAPS. Appearance objects are published
using lower_case names.
"""

_tileset: tcod.tileset.Tileset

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

    def flip_red_and_blue(self, tileset):
        """
        Recolor all of these tiles by swapping the red and blue channels.
        This is useful because DawnLike only includes one set of brick tiles,
        which are all cool-toned. We'd like warmer-toned brick options.
        """
        for code in self._codes:
            old = tileset.get_tile(code)
            new = old[:, :, [2,1,0,3]]
            tileset[code] = new


class FloorTiles(TileGroup):
    def load(self, tileset, floorpng, start):
        """
        Load a group of floor tiles from the DawnLike set.
        floorpng is "Floor.png" loaded as a tileset.
        start is an offset identifying the tile group.
        """
        offsets = [5, 3, 25, 0, 45, 24, 42, 21, 27, 2, 26, 1, 44, 23, 43, 22]
        for i in range(16):
            tile = floorpng.get_tile(start + offsets[i])
            tileset[self._codes[i]] = tile


class WallTiles(TileGroup):
    def load(self, tileset, wallpng, start):
        """Load a group of wall tiles from the DawnLike set.
        wallpng is "Wall.png" loaded as a tileset.
        start is an offset in the tileset identifying the tile group.
        """
        offsets = [21, 20, 1, 0, 20, 20, 40, 23, 1, 2, 1, 4, 42, 25, 44, 24]
        for i in range(16):
            tile = wallpng.get_tile(start + offsets[i])
            tileset[self._codes[i]] = tile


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

def _set_mirrored(tileset, left_right, image):
    left, right = left_right
    tileset[left] = image
    tileset[right] = image[...,::-1,:]


def _load_sheet_with_first_tile(path: str, columns: int, rows: int) -> tcod.tileset.Tileset:
    sheet = tcod.tileset.load_tilesheet(path, columns, rows, range(columns * rows))
    # libtcod's sheet loader reserves the first tile as its default blank.
    with Image.open(path) as image:
        first_tile = image.crop((0, 0, sheet.tile_width, sheet.tile_height)).convert("RGBA")
        sheet[0] = np.asarray(first_tile)
    return sheet


def load_into(tileset):
    """Load all the graphics we might use and assign them codepoints."""
    global _tileset
    _tileset = tileset

    door_tiles = _load_sheet_with_first_tile("assets/DawnLike/Objects/Door0.png", 8, 6)
    tileset[DOOR_H] = door_tiles.get_tile(0)
    tileset[DOOR_V] = door_tiles.get_tile(1)
    tileset[door_outside.char] = door_tiles.get_tile(45)

    decor_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Objects/Decor0.png", 8, 22, range(8*22)
    )
    tileset[pantry_shelves.char] = decor_tiles.get_tile(4 * 8 + 3)
    tileset[kitchen_oven.char] = decor_tiles.get_tile(5 * 8 + 1)
    tileset[kitchen_counter.char] = decor_tiles.get_tile(5 * 8 + 3)

    floor_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Objects/Floor.png", 21, 39, range(819)
    )
    FLOOR_STONE[0].load(tileset, floor_tiles, 63)
    FLOOR_STONE[1].load(tileset, floor_tiles, 126)
    FLOOR_STONE[2].load(tileset, floor_tiles, 189)
    FLOOR_STONE[3].load(tileset, floor_tiles, 252)
    FLOOR_STONE[4].load(tileset, floor_tiles, 63)
    FLOOR_STONE[4].flip_red_and_blue(tileset)
    FLOOR_STONE[5].load(tileset, floor_tiles, 126)
    FLOOR_STONE[5].flip_red_and_blue(tileset)
    FLOOR_STONE[6].load(tileset, floor_tiles, 189)
    FLOOR_STONE[6].flip_red_and_blue(tileset)
    FLOOR_STONE[7].load(tileset, floor_tiles, 252)
    FLOOR_STONE[7].flip_red_and_blue(tileset)
    FLOOR_WOOD[0].load(tileset, floor_tiles, 322)
    FLOOR_WOOD[1].load(tileset, floor_tiles, 385)
    FLOOR_WOOD[2].load(tileset, floor_tiles, 448)
    FLOOR_WOOD[3].load(tileset, floor_tiles, 511)

    wall_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Objects/Wall.png", (320//16), (816//16), range(1020)
    )
    WALL_BRICK[0].load(tileset, wall_tiles, 60)
    WALL_BRICK[1].load(tileset, wall_tiles, 120)
    WALL_BRICK[2].load(tileset, wall_tiles, 180)
    WALL_BRICK[3].load(tileset, wall_tiles, 240)
    # The second set of brick tiles are the same as the first, color-swapped.
    WALL_BRICK[4].load(tileset, wall_tiles, 60)
    WALL_BRICK[4].flip_red_and_blue(tileset)
    WALL_BRICK[5].load(tileset, wall_tiles, 120)
    WALL_BRICK[5].flip_red_and_blue(tileset)
    WALL_BRICK[6].load(tileset, wall_tiles, 180)
    WALL_BRICK[6].flip_red_and_blue(tileset)
    WALL_BRICK[7].load(tileset, wall_tiles, 240)
    WALL_BRICK[7].flip_red_and_blue(tileset)
    WALL_ROCK[0].load(tileset, wall_tiles, 307)
    WALL_ROCK[1].load(tileset, wall_tiles, 367)
    WALL_ROCK[2].load(tileset, wall_tiles, 427)
    WALL_ROCK[3].load(tileset, wall_tiles, 487)
    WALL_ROCK[4].load(tileset, wall_tiles, 314)
    WALL_ROCK[5].load(tileset, wall_tiles, 374)
    WALL_ROCK[6].load(tileset, wall_tiles, 434)
    WALL_ROCK[7].load(tileset, wall_tiles, 494)
    WALL_STRIPE[0].load(tileset, wall_tiles, 540)
    WALL_STRIPE[1].load(tileset, wall_tiles, 547)
    WALL_STRIPE[2].load(tileset, wall_tiles, 554)
    WALL_STRIPE[3].load(tileset, wall_tiles, 600)
    WALL_STRIPE[4].load(tileset, wall_tiles, 607)
    WALL_STRIPE[5].load(tileset, wall_tiles, 614)
    WALL_STRIPE[6].load(tileset, wall_tiles, 660)
    WALL_STRIPE[7].load(tileset, wall_tiles, 667)
    WALL_STRIPE[8].load(tileset, wall_tiles, 674)
    WALL_STRIPE[9].load(tileset, wall_tiles, 720)
    WALL_STRIPE[10].load(tileset, wall_tiles, 727)
    WALL_STRIPE[11].load(tileset, wall_tiles, 734)

    player0_tiles = _load_sheet_with_first_tile("assets/DawnLike/Characters/Player0.png", 8, 15)
    _set_mirrored(tileset, _PLAYER[0], player0_tiles.get_tile(0))
    player1_tiles = _load_sheet_with_first_tile("assets/DawnLike/Characters/Player1.png", 8, 15)
    _set_mirrored(tileset, _PLAYER[1], player1_tiles.get_tile(0))
    _set_mirrored(tileset, _ARCHER[1], player1_tiles.get_tile(3 * 8 + 2))
    _set_mirrored(tileset, _ARCHER[0], player0_tiles.get_tile(3 * 8 + 2))


    rodent0_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Characters/Rodent0.png", 8, 4, range(8*4)
    )
    rodent1_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Characters/Rodent1.png", 8, 4, range(8*4)
    )
    _set_mirrored(tileset, _RAT[0], rodent0_tiles.get_tile(9))
    _set_mirrored(tileset, _RAT[1], rodent1_tiles.get_tile(9))
    _set_mirrored(tileset, _ARMORED_RAT[0], rodent0_tiles.get_tile(11))
    _set_mirrored(tileset, _ARMORED_RAT[1], rodent1_tiles.get_tile(11))

    humanoid0_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Characters/Humanoid0.png", 8, 27, range(8*17)
    )
    humanoid1_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Characters/Humanoid1.png", 8, 27, range(8*17)
    )
    _set_mirrored(tileset, _TROLL[0], humanoid0_tiles.get_tile(8))
    _set_mirrored(tileset, _TROLL[1], humanoid1_tiles.get_tile(8))
    _set_mirrored(tileset, _ORC[0], humanoid0_tiles.get_tile(64))
    _set_mirrored(tileset, _ORC[1], humanoid1_tiles.get_tile(64))
    _set_mirrored(tileset, _SOLDIER[0], humanoid0_tiles.get_tile(32))
    _set_mirrored(tileset, _SOLDIER[1], humanoid1_tiles.get_tile(32))
    _set_mirrored(tileset, _GIANT[0], humanoid1_tiles.get_tile(168))
    _set_mirrored(tileset, _GIANT[1], humanoid1_tiles.get_tile(168))

    potion_tiles = _load_sheet_with_first_tile("assets/DawnLike/Items/Potion.png", 8, 5)
    tileset[POTION] = potion_tiles.get_tile(0)

    food_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Items/Food.png", 8, 6, range(8*6)
    )
    tileset[RATION] = food_tiles.get_tile(4 * 8 + 1)

    scroll_tiles = _load_sheet_with_first_tile("assets/DawnLike/Items/Scroll.png", 8, 6)
    tileset[SCROLL] = scroll_tiles.get_tile(0)

    amulet_tiles = tcod.tileset.load_tilesheet(
        "assets/DawnLike/Items/Amulet.png", 8, 3, range(24)
    )
    tileset[_AMULET_OF_YENDOR[0]] = amulet_tiles.get_tile((8*2)+1)
    tileset[_AMULET_OF_YENDOR[1]] = amulet_tiles.get_tile(8*2)[...,::-1,:]

    redjack = tcod.tileset.load_tilesheet(
        "assets/Redjack17.png", 16, 16, range(16*16)
    )
    tileset[corpse.char] = redjack.get_tile(35)
    tileset[stairs_up.char] = redjack.get_tile((16*3)+12)
    tileset[stairs_down.char] = redjack.get_tile((16*3)+14)

