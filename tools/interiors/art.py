"""Offline, native-resolution layers for the bundled pack."""
from base64 import b64encode
from functools import cache
from io import BytesIO

from PIL import Image

from art_ids import FloorMaterial, Neighbors, SpriteId, WallMaterial
from art_pack import BUNDLED, Frame, Material, Sheet, carpet_frames, load_atlas
from carpets import Rug
from map_painter import MaterialTile, RoomStyle, paint_terrain
from maze.basemap import BaseMap, Position

PITCH = BUNDLED.cell_px


@cache
def atlas(sheet: Sheet) -> Image.Image:
    return Image.fromarray(load_atlas(sheet))


@cache
def source(frame: Frame, swap: bool = False) -> Image.Image:
    row, col = divmod(frame.cell, frame.sheet.columns)
    size = frame.sheet.cell_px
    image = atlas(frame.sheet).crop((col*size, row*size, (col+1)*size, (row+1)*size))
    if swap:
        r, g, b, a = image.split()
        image = Image.merge("RGBA", (b, g, r, a))
    if frame.flip_x:
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return image


def material_for(key: FloorMaterial | WallMaterial) -> Material:
    return BUNDLED.floor(key) if isinstance(key, FloorMaterial) else BUNDLED.wall(key)


def tile(cell: MaterialTile) -> Image.Image:
    material = material_for(cell.material)
    return source(material.frame(cell.neighbors, center=cell.center), material.swap_red_blue)


def sample(key: FloorMaterial | WallMaterial) -> Image.Image:
    """Show the field, edges and corners together at their in-game pitch."""
    image = Image.new("RGBA", (5*PITCH, 3*PITCH), "black")
    for y in range(3):
        for x in range(5):
            if isinstance(key, WallMaterial) and y == 1 and 0 < x < 4:
                continue
            mask = Neighbors(0)
            if isinstance(key, FloorMaterial) or x in (0, 4):
                if y > 0:
                    mask |= Neighbors.NORTH
                if y < 2:
                    mask |= Neighbors.SOUTH
            if isinstance(key, FloorMaterial) or y in (0, 2):
                if x > 0:
                    mask |= Neighbors.WEST
                if x < 4:
                    mask |= Neighbors.EAST
            image.alpha_composite(tile(MaterialTile(key, mask, center=(x, y) == (2, 1))), (x*PITCH, y*PITCH))
    return image


def png(image: Image.Image) -> str:
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return "data:image/png;base64," + b64encode(buffer.getvalue()).decode("ascii")


def pixel(position: Position) -> Position:
    x, y = position
    return x*PITCH, y*PITCH


def paint(level: BaseMap, styles: dict[int, RoomStyle], exterior: Position | None,
          rugs: tuple[Rug, ...]) -> Image.Image:
    """Composite on black as SDL does. Only the void outside the castle is clear."""
    image = Image.new("RGBA", pixel(level.shape))
    carpets = carpet_frames(rugs)
    for point, cell in paint_terrain(level, styles).items():
        x, y = pixel(point)
        image.paste("black", (x, y, x+PITCH, y+PITCH))
        if cell.right is None:
            image.alpha_composite(tile(cell.base), (x, y))
        else:
            half = PITCH // 2
            image.alpha_composite(tile(cell.base), (x, y), (0, 0, half, PITCH))
            image.alpha_composite(tile(cell.right), (x+half, y), (half, 0, PITCH, PITCH))
        if point in carpets:
            image.alpha_composite(source(carpets[point]), (x, y))
        if cell.door:
            image.alpha_composite(source(BUNDLED.sprite(cell.door).frames[0]), (x, y))
    for location, sprite in ((level.exit, SpriteId.STAIRS_UP),
                             (exterior or level.entry, SpriteId.ENTRANCE if exterior else SpriteId.STAIRS_DOWN)):
        if location:
            image.alpha_composite(source(BUNDLED.sprite(sprite).frames[0]), pixel(location))
    return image


def furniture(level: BaseMap, frames: dict[Position, Frame]) -> Image.Image:
    image = Image.new("RGBA", pixel(level.shape))
    for point, frame in frames.items():
        image.paste(source(frame), pixel(point))
    return image
