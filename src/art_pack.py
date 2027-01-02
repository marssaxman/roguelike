"""Source art and presentation metadata for the bundled pack."""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import tcod
from numpy.typing import NDArray
from PIL import Image

from art_ids import Facing, FloorMaterial, Neighbors, SpriteId, WallMaterial
from furnishing.craftsmanship import Craftsmanship
from maze.basemap import Position

if TYPE_CHECKING:
    from carpets import Rug


@dataclass(frozen=True)
class Sheet:
    filename: str
    columns: int
    rows: int
    cell_px: int = 16
    transparent_rgb: tuple[int, int, int] | None = None


@dataclass(frozen=True)
class Frame:
    sheet: Sheet
    cell: int
    flip_x: bool = False


_CARPETS = Sheet("bob-carpets.png", 12, 6)
# First cell and presence of a center ornament, in room style draw order.
_CARPET_BLOCKS = (
    (0, False),   # Barley Stripe
    (4, False),   # Woad Twill
    (8, False),   # Fritillaries
    (36, True),   # Damson Rose
    (40, False),  # Procession
    (44, True),   # Bob's Best
)


def carpet_frames(rugs: tuple["Rug", ...]) -> dict[Position, Frame]:
    """Stretch each block's borders and field across one rug at native pitch."""
    frames = {}
    for rug in rugs:
        first, ornament = _CARPET_BLOCKS[rug.style]
        box = rug.rect
        for x, y in box.tiles():
            col = 0 if x == box.left else 2 if x == box.right else 1
            row = 0 if y == box.top else 2 if y == box.bottom else 1
            if ornament and 2*x == box.left + box.right and 2*y == box.top + box.bottom:
                col = 3
            frames[x, y] = Frame(_CARPETS, first + row * _CARPETS.columns + col)
    return frames


@dataclass(frozen=True)
class Sprite:
    frames: tuple[Frame, ...]
    anchor_px: tuple[int, int] = (8, 16)
    frame_ms: int = 250
    mirror_right: bool = False
    angle: float = 0

    def frame(self, index: int, facing: Facing) -> Frame:
        source = self.frames[index % len(self.frames)]
        if facing is Facing.RIGHT and self.mirror_right:
            return Frame(source.sheet, source.cell, not source.flip_x)
        return source


@dataclass(frozen=True)
class Material:
    sheet: Sheet
    first_cell: int
    offsets: tuple[int, ...]
    swap_red_blue: bool = False
    center_ornament: int | None = None  # Offset from first_cell, like the neighbor variants.

    def frame(self, neighbors: Neighbors, *, center: bool = False) -> Frame:
        offset = self.offsets[neighbors]
        if center and neighbors == Neighbors.ALL and self.center_ornament is not None:
            offset = self.center_ornament
        return Frame(self.sheet, self.first_cell + offset)


@cache
def _warn_missing(pack: str, key: str, fallback: str) -> None:
    logging.getLogger(__name__).warning("%s: missing art key %r, using %r", pack, key, fallback)


@dataclass(frozen=True)
class FurniturePose:
    width: int
    height: int
    frames: Mapping[Craftsmanship, tuple[Frame, ...]]


@cache
def bundled_furniture() -> Mapping[str, FurniturePose]:
    """Resolve each row-major pose in every bank of the bundled sheet once."""
    source = Path("assets/furniture/poses.json")
    data = json.loads(source.read_text())
    sheet = Sheet("furniture/" + data["image"], data["columns"], data["rows"], data["tile_size"])
    if sheet.cell_px != BUNDLED.cell_px:
        raise ValueError(f"{source}: incompatible furniture atlas metadata")
    offsets = {grade: data["grade_row_offsets"][grade.value] for grade in Craftsmanship}
    poses = {}
    for key, pose in data["poses"].items():
        width, height = pose["width"], pose["height"]
        cells = pose["cells"]
        if width < 1 or height < 1 or len(cells) != width * height:
            raise ValueError(f"{source}: invalid dimensions for {key}")
        frames = {}
        for grade, offset in offsets.items():
            if any(not (0 <= col < sheet.columns and 0 <= row < sheet.rows - offset) for col, row in cells):
                raise ValueError(f"{source}: invalid atlas cell for {key}")
            frames[grade] = tuple(Frame(sheet, (row + offset) * sheet.columns + col) for col, row in cells)
        poses[key] = FurniturePose(width, height, frames)
    return poses


@dataclass(frozen=True)
class ArtPack:
    name: str
    cell_px: int
    sprites: Mapping[SpriteId, Sprite]
    floors: Mapping[FloorMaterial, Material]
    walls: Mapping[WallMaterial, Material]
    furniture: Mapping[str, FurniturePose] | None = None

    def furniture_pose(self, key: str) -> FurniturePose:
        if self.furniture is not None and key in self.furniture:
            return self.furniture[key]
        if self is not BUNDLED:
            _warn_missing(self.name, key, BUNDLED.name)
        return bundled_furniture()[key]

    def sprite(self, key: SpriteId) -> Sprite:
        sprite = self.sprites.get(key)
        if sprite is not None:
            return sprite
        if key in _SPRITES:
            _warn_missing(self.name, key.value, BUNDLED.name)
            return _SPRITES[key]
        _warn_missing(self.name, key.value, SpriteId.MISSING.value)
        return _SPRITES[SpriteId.MISSING]

    def floor(self, key: FloorMaterial) -> Material:
        material = self.floors.get(key)
        if material is not None:
            return material
        _warn_missing(self.name, key.value, BUNDLED.name)
        return _FLOORS[key]

    def wall(self, key: WallMaterial) -> Material:
        material = self.walls.get(key)
        if material is not None:
            return material
        _warn_missing(self.name, key.value, BUNDLED.name)
        return _WALLS[key]


COOZ = Sheet("Cooz_curses_square_16x16.png", 16, 16, transparent_rgb=(255, 0, 255))
ODDBALL = Sheet("Oddball_16x16.png", 16, 16)
# Oddball overrides these borders when present. Cooz provides the base glyphs.
FRAME_OVERRIDES = (
    ("┌", "╔"), ("─", "═"), ("┐", "╗"),
    ("│", "║"), ("└", "╚"), ("┘", "╝"),
)

_REDJACK = Sheet("Redjack17.png", 16, 16, transparent_rgb=(255, 0, 255))
_DOOR = Sheet("DawnLike/Objects/Door0.png", 8, 6)
_AMULET = Sheet("DawnLike/Items/Amulet.png", 8, 3)
_PLAYER = tuple(Sheet(f"DawnLike/Characters/Player{frame}.png", 8, 15) for frame in range(2))
_RODENT = tuple(Sheet(f"DawnLike/Characters/Rodent{frame}.png", 8, 4) for frame in range(2))
_HUMANOID = tuple(Sheet(f"DawnLike/Characters/Humanoid{frame}.png", 8, 27) for frame in range(2))
_CAT = tuple(Sheet(f"DawnLike/Characters/Cat{frame}.png", 8, 5) for frame in range(2))


def _actor(sheets: tuple[Sheet, ...], cell: int) -> Sprite:
    return Sprite(tuple(Frame(sheet, cell) for sheet in sheets), mirror_right=True)


_SPRITES = {
    SpriteId.MISSING: Sprite((Frame(COOZ, ord("?")),)),
    SpriteId.PLAYER: _actor(_PLAYER, 0),
    SpriteId.RAT: _actor(_RODENT, 9),
    SpriteId.ARMORED_RAT: _actor(_RODENT, 11),
    SpriteId.ORC: _actor(_HUMANOID, 64),
    SpriteId.SOLDIER: _actor(_HUMANOID, 32),
    SpriteId.GUARD: _actor(_PLAYER, 25),
    SpriteId.TROLL: _actor(_HUMANOID, 8),
    SpriteId.GIANT: _actor(_HUMANOID, 168),
    SpriteId.ARCHER: _actor(_PLAYER, 26),
    SpriteId.WIZARD: Sprite((Frame(COOZ, ord("w")),)),
    SpriteId.HELPER: Sprite((Frame(COOZ, ord("x")),)),
    SpriteId.BUTLER: _actor(_PLAYER, 14),
    SpriteId.COOK: _actor(_PLAYER, 15),
    SpriteId.SCULLION: _actor(_PLAYER, 117),
    SpriteId.HOUSEKEEPER: _actor(_HUMANOID, 49),
    SpriteId.GUEST: _actor(_PLAYER, 6),
    SpriteId.SCHOLAR: _actor(_HUMANOID, 16),
    SpriteId.ORC_GUEST: _actor(_PLAYER, 96),
    SpriteId.DISTINGUISHED_GUEST: _actor(_HUMANOID, 122),
    SpriteId.CAT: _actor(_CAT, 0),
    SpriteId.PLAYER_2: _actor(_PLAYER, 2),
    SpriteId.PLAYER_7: _actor(_PLAYER, 7),
    SpriteId.PLAYER_10: _actor(_PLAYER, 10),
    SpriteId.PLAYER_11: _actor(_PLAYER, 11),
    SpriteId.PLAYER_33: _actor(_PLAYER, 33),
    SpriteId.PLAYER_35: _actor(_PLAYER, 35),
    SpriteId.PLAYER_63: _actor(_PLAYER, 63),
    SpriteId.PLAYER_56: _actor(_PLAYER, 56),
    SpriteId.PLAYER_67: _actor(_PLAYER, 67),
    SpriteId.PLAYER_88: _actor(_PLAYER, 88),
    SpriteId.PLAYER_92: _actor(_PLAYER, 92),
    SpriteId.PLAYER_95: _actor(_PLAYER, 95),
    SpriteId.PLAYER_99: _actor(_PLAYER, 99),
    SpriteId.HUMANOID_25: _actor(_HUMANOID, 25),
    SpriteId.HUMANOID_48: _actor(_HUMANOID, 48),
    SpriteId.HUMANOID_50: _actor(_HUMANOID, 50),
    SpriteId.HUMANOID_53: _actor(_HUMANOID, 53),
    SpriteId.HUMANOID_65: _actor(_HUMANOID, 65),
    SpriteId.HUMANOID_66: _actor(_HUMANOID, 66),
    SpriteId.HUMANOID_67: _actor(_HUMANOID, 67),
    SpriteId.HUMANOID_81: _actor(_HUMANOID, 81),
    SpriteId.HUMANOID_83: _actor(_HUMANOID, 83),
    SpriteId.HUMANOID_120: _actor(_HUMANOID, 120),
    SpriteId.CORPSE: Sprite((Frame(_REDJACK, 35),)),
    SpriteId.DOOR_HORIZONTAL: Sprite((Frame(_DOOR, 0),)),
    SpriteId.DOOR_VERTICAL: Sprite((Frame(_DOOR, 1),)),
    SpriteId.DOOR_HORIZONTAL_OPEN: Sprite((Frame(_DOOR, 40),)),
    SpriteId.DOOR_VERTICAL_OPEN: Sprite((Frame(_DOOR, 40),), angle=90),
    SpriteId.ENTRANCE: Sprite((Frame(_DOOR, 45),)),
    SpriteId.STAIRS_UP: Sprite((Frame(_REDJACK, 60),)),
    SpriteId.STAIRS_DOWN: Sprite((Frame(_REDJACK, 62),)),
    SpriteId.POTION: Sprite((Frame(Sheet("DawnLike/Items/Potion.png", 8, 5), 0),)),
    SpriteId.SCROLL: Sprite((Frame(Sheet("DawnLike/Items/Scroll.png", 8, 6), 0),)),
    SpriteId.AMULET: Sprite((Frame(_AMULET, 17), Frame(_AMULET, 16, flip_x=True))),
    SpriteId.BLADE: Sprite((Frame(COOZ, ord("/")),)),
    SpriteId.ARMOR: Sprite((Frame(COOZ, ord("[")),)),
}

# Use the PNGs' palette transparency. Orange boards and green stripes are opaque.
_FLOOR = Sheet("DawnLike/Objects/Floor.png", 21, 39)
_STONEWORK = Sheet("bob-stonework.png", 21, 6)
_WOODWORK = Sheet("bob-woodwork.png", 21, 6)
_WALL = Sheet("DawnLike/Objects/Wall.png", 20, 51)
# Source-cell offsets indexed by the Neighbors mask.
_FLOOR_OFFSETS = (5, 3, 25, 0, 45, 24, 42, 21, 27, 2, 26, 1, 44, 23, 43, 22)
# Only the isolated tile moved, one column left of its DawnLike position.
_BOB_FLOOR_OFFSETS = (4, *_FLOOR_OFFSETS[1:])
_WALL_OFFSETS = (21, 20, 1, 0, 20, 20, 40, 23, 1, 2, 1, 4, 42, 25, 44, 24)


def _floor(cell: int, *, swap_red_blue: bool = False) -> Material:
    return Material(_FLOOR, cell, _FLOOR_OFFSETS, swap_red_blue=swap_red_blue)


def _bob_floor(sheet: Sheet, cell: int, *, center_ornament: int | None = None) -> Material:
    return Material(sheet, cell, _BOB_FLOOR_OFFSETS, center_ornament=center_ornament)


def _wall(cell: int, *, swap_red_blue: bool = False) -> Material:
    return Material(_WALL, cell, _WALL_OFFSETS, swap_red_blue=swap_red_blue)


_FLOORS = {
    FloorMaterial.STONE_1: _floor(63),
    FloorMaterial.STONE_2: _floor(126),
    FloorMaterial.STONE_3: _floor(189),
    FloorMaterial.STONE_4: _floor(252),
    FloorMaterial.WARM_STONE_1: _floor(63, swap_red_blue=True),
    FloorMaterial.WARM_STONE_2: _floor(126, swap_red_blue=True),
    FloorMaterial.WARM_STONE_3: _floor(189, swap_red_blue=True),
    FloorMaterial.WARM_STONE_4: _floor(252, swap_red_blue=True),
    FloorMaterial.WOOD_1: _floor(322),
    FloorMaterial.WOOD_2: _floor(385),
    FloorMaterial.WOOD_3: _floor(448),
    FloorMaterial.WOOD_4: _floor(511),
    FloorMaterial.BUTTONSTONE: _bob_floor(_STONEWORK, 0),
    FloorMaterial.HERRINGBONE: _bob_floor(_STONEWORK, 7),
    FloorMaterial.HARLEQUIN: _bob_floor(_STONEWORK, 14),
    FloorMaterial.KINGFISHER: _bob_floor(_STONEWORK, 63),
    FloorMaterial.MEANDER: _bob_floor(_STONEWORK, 70),
    FloorMaterial.PEGGED_ELM: _bob_floor(_WOODWORK, 0),
    FloorMaterial.HONEY_ASH: _bob_floor(_WOODWORK, 7),
    FloorMaterial.CHESTNUT_CHEVRON: _bob_floor(_WOODWORK, 14),
    FloorMaterial.WALNUT_BASKET: _bob_floor(_WOODWORK, 63),
    FloorMaterial.COURT_LATTICE: _bob_floor(_WOODWORK, 70),
    FloorMaterial.STAR_OF_BOB: _bob_floor(_WOODWORK, 77, center_ornament=48),
    FloorMaterial.NORTH_BY_BOB: _bob_floor(_STONEWORK, 77, center_ornament=48),
}

_WALLS = {
    WallMaterial.BRICK_1: _wall(60),
    WallMaterial.BRICK_2: _wall(120),
    WallMaterial.BRICK_3: _wall(180),
    WallMaterial.BRICK_4: _wall(240),
    WallMaterial.WARM_BRICK_1: _wall(60, swap_red_blue=True),
    WallMaterial.WARM_BRICK_2: _wall(120, swap_red_blue=True),
    WallMaterial.WARM_BRICK_3: _wall(180, swap_red_blue=True),
    WallMaterial.WARM_BRICK_4: _wall(240, swap_red_blue=True),
    WallMaterial.ROCK_1: _wall(307),
    WallMaterial.ROCK_2: _wall(367),
    WallMaterial.ROCK_3: _wall(427),
    WallMaterial.ROCK_4: _wall(487),
    WallMaterial.ROCK_5: _wall(314),
    WallMaterial.ROCK_6: _wall(374),
    WallMaterial.ROCK_7: _wall(434),
    WallMaterial.ROCK_8: _wall(494),
    WallMaterial.STRIPE_1: _wall(540),
    WallMaterial.STRIPE_2: _wall(547),
    WallMaterial.STRIPE_3: _wall(554),
    WallMaterial.STRIPE_4: _wall(600),
    WallMaterial.STRIPE_5: _wall(607),
    WallMaterial.STRIPE_6: _wall(614),
    WallMaterial.STRIPE_7: _wall(660),
    WallMaterial.STRIPE_8: _wall(667),
    WallMaterial.STRIPE_9: _wall(674),
    WallMaterial.STRIPE_10: _wall(720),
    WallMaterial.STRIPE_11: _wall(727),
    WallMaterial.STRIPE_12: _wall(734),
}

BUNDLED = ArtPack("Bundled DawnLike", 16, _SPRITES, _FLOORS, _WALLS)


def _read_sheet(source: Sheet) -> Image.Image:
    path = Path("assets", source.filename)
    size = source.cell_px
    expected = (source.columns * size, source.rows * size)
    with Image.open(path) as image:
        if image.size != expected:
            raise ValueError(
                f"{path}: expected a {expected[0]}×{expected[1]} tilesheet, "
                f"found {image.width}×{image.height}."
            )
        return image.convert("RGBA")


def load_atlas(source: Sheet) -> NDArray[np.uint8]:
    """Load source pixels for SDL, including the color key on older sheets."""
    pixels = np.array(_read_sheet(source))
    if source.transparent_rgb is not None:
        pixels[np.all(pixels[:, :, :3] == source.transparent_rgb, axis=2)] = 0
    return pixels


def load_font(source: Sheet) -> tcod.tileset.Tileset:
    """Validate a font sheet and load its fixed character mapping."""
    _read_sheet(source)
    return tcod.tileset.load_tilesheet(
        Path("assets", source.filename), source.columns, source.rows, tcod.tileset.CHARMAP_CP437,
    )
