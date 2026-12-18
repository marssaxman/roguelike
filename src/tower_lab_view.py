"""Tower Lab's SDL rendering primitives and furnishing map presentation."""

from dataclasses import dataclass
from math import log, exp
from typing import TypeAlias

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from tcod import ffi, lib
from tcod.sdl.render import BlendMode, Renderer, Texture

from furnishing_experiment import Kind, SYMBOLS
from maze.basemap import Position, Tile
from tower_lab_model import Layer, ObservedDecision, Playback, Viewport

Color: TypeAlias = tuple[int, int, int]
Rect: TypeAlias = tuple[float, float, float, float]
Point: TypeAlias = tuple[float, float]

BG = (17, 23, 32)
PANEL = (25, 35, 48)
INSET = (21, 29, 40)
BORDER = (53, 70, 87)
TEXT = (230, 237, 247)
MUTED = (155, 174, 192)
ACCENT = (89, 224, 202)
GOLD = (255, 196, 104)
WALL = (132, 150, 167)
ILLEGAL = (45, 47, 57)
ZERO = (74, 42, 69)
LOW = (29, 54, 78)
NEUTRAL = (52, 79, 96)
HIGH = (250, 155, 68)

KIND_COLORS: dict[Kind, Color] = {
    Kind.RANGE: (249, 172, 106), Kind.WORKTABLE: (238, 201, 125),
    Kind.CUPBOARD: (169, 220, 174), Kind.BOOKCASE: (124, 192, 241),
    Kind.DESK: (204, 180, 243), Kind.CHAIR: (226, 234, 242),
}


def contains(rect: Rect, point: Point) -> bool:
    x, y, w, h = rect
    return x <= point[0] < x + w and y <= point[1] < y + h


def blend(a: Color, b: Color, ratio: float) -> Color:
    r, g, blue = (round(x + (y - x) * ratio) for x, y in zip(a, b))
    return r, g, blue


class Canvas:
    def __init__(self, renderer: Renderer) -> None:
        self.renderer = renderer
        self.fonts: dict[int, ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
        self.textures: dict[tuple[str, int, Color], tuple[Texture, int, int]] = {}
        self.widths: dict[tuple[str, int], float] = {}

    def font(self, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        if size not in self.fonts:
            for name in ("DejaVuSans.ttf", "Arial.ttf", "/usr/share/fonts/truetype/lato/Lato-Regular.ttf"):
                try:
                    self.fonts[size] = ImageFont.truetype(name, size)
                    break
                except OSError:
                    continue
            else:
                self.fonts[size] = ImageFont.load_default()
        return self.fonts[size]

    def fill(self, rect: Rect, color: Color) -> None:
        self.renderer.draw_color = (*color, 255)
        self.renderer.fill_rect(rect)

    def outline(self, rect: Rect, color: Color) -> None:
        self.renderer.draw_color = (*color, 255)
        # tcod 21.2.5's draw_rect calls the filled rectangle API.
        if not lib.SDL_RenderRects(self.renderer.p, (rect,), 1):
            raise RuntimeError(ffi.string(lib.SDL_GetError()).decode())

    def line(self, a: Point, b: Point, color: Color) -> None:
        self.renderer.draw_color = (*color, 255)
        self.renderer.draw_line(a, b)

    def text_width(self, value: str, size: int) -> float:
        key = (value, size)
        if key not in self.widths:
            if len(self.widths) >= 2048:
                self.widths.clear()
            self.widths[key] = float(self.font(size).getlength(value))
        return self.widths[key]

    def label(self, value: str, x: float, y: float, color: Color = TEXT, size: int = 16,
              *, center: bool = False, max_width: float | None = None) -> None:
        if max_width is not None:
            while value and self.text_width(value, size) > max_width:
                value = value[:-2] + "…" if len(value) > 2 else ""
        if not value:
            return
        key = value, size, color
        if key not in self.textures:
            font = self.font(size)
            left, top, right, bottom = font.getbbox(value)
            width, height = max(1, int(right - left + 2)), max(1, int(bottom - min(0, top) + 2))
            image = Image.new("RGBA", (width, height))
            ImageDraw.Draw(image).text((-left + 1, -min(0, top)), value, font=font, fill=(*color, 255))
            texture = self.renderer.upload_texture(np.asarray(image))
            texture.blend_mode = BlendMode.BLEND
            if len(self.textures) > 768:
                self.textures.clear()
            self.textures[key] = texture, width, height
        texture, width, height = self.textures[key]
        self.renderer.copy(texture, dest=(x - width / 2 if center else x, y, width, height))

    def clip(self, rect: Rect | None) -> None:
        if rect is None:
            self.renderer.clip_rect = None
        else:
            x, y, w, h = map(int, rect)
            self.renderer.clip_rect = x, y, w, h


@dataclass(frozen=True)
class FieldScale:
    layer: Layer
    maximum: float

    @classmethod
    def from_frame(cls, frame: ObservedDecision, layer: Layer) -> "FieldScale":
        values = frame.layer(layer)
        if layer in (Layer.ARCHITECTURE, Layer.AFFINITY, Layer.SPATIAL):
            positive = values[values > 0]
            maximum = max(1.0, float(np.max(np.abs(np.log(positive))))) if len(positive) else 1.0
        else:
            maximum = float(values.max()) if len(values) else 0.0
        return cls(layer, maximum)

    @property
    def multiplier(self) -> bool:
        return self.layer in (Layer.ARCHITECTURE, Layer.AFFINITY, Layer.SPATIAL)

    def color(self, value: float) -> Color:
        if value == 0.0:
            return ZERO
        if self.layer is Layer.ELIGIBILITY:
            return (44, 120, 112)
        if self.multiplier:
            delta = min(1.0, abs(log(value)) / self.maximum)
            return blend(NEUTRAL, (213, 107, 121) if value < 1 else (80, 222, 179), delta)
        ratio = min(1.0, value / self.maximum) if self.maximum else 0
        if ratio < .55:
            return blend(LOW, (36, 163, 170), ratio / .55)
        return blend((36, 163, 170), HIGH, (ratio - .55) / .45)

    def legend(self, canvas: Canvas, rect: Rect) -> None:
        x, y, w, _ = rect
        if self.layer is Layer.ELIGIBILITY:
            canvas.fill((x, y + 4, 12, 12), self.color(1.0))
            canvas.label("Legal", x + 18, y, MUTED, 14)
            canvas.fill((x + 75, y + 4, 12, 12), ILLEGAL)
            canvas.label("Rejected", x + 93, y, MUTED, 14)
            return
        for i in range(80):
            ratio = i / 79
            value = exp((ratio * 2 - 1) * self.maximum) if self.multiplier else max(1e-300, ratio * self.maximum)
            canvas.fill((x + w * i / 80, y, w / 80 + 1, 9), self.color(value))
        if self.multiplier:
            labels = (f"×{exp(-self.maximum):.2g}", "×1", f"×{exp(self.maximum):.2g}")
        elif self.layer is Layer.PROBABILITY:
            labels = ("0%", f"{self.maximum / 2:.2%}", f"{self.maximum:.2%}")
        else:
            labels = ("0", f"{self.maximum / 2:.3g}", f"{self.maximum:.3g}")
        for i, label in enumerate(labels):
            px = x + i * w / 2
            canvas.label(label, px, y + 11, MUTED, 13, center=True)


def draw_floor(canvas: Canvas, playback: Playback, view: Viewport, layer: Layer,
               overlays: set[str], selected: Position | None, hovered: Position | None) -> None:
    geometry = playback.geometry
    if geometry is None:
        return
    floor = geometry.floor
    current = playback.current
    colors: dict[Position, Color] = {}
    if current is not None and layer is not Layer.MAP:
        scale = FieldScale.from_frame(current, layer)
        colors = {(int(site[1]), int(site[2])): scale.color(float(value))
                  for site, value in zip(current.sites, current.layer(layer))}
    cell = view.cell
    canvas.clip(view.rect)
    base = geometry.base
    openings = {edge.position: edge.kind for room in floor.analysis.rooms.values() for edge in room.openings}
    lanes = set(floor.lane) if "Lane" in overlays else set()
    approaches = floor.approaches if "Lane" in overlays else frozenset()
    objects = playback.objects
    for x in range(base.shape[0]):
        for y in range(base.shape[1]):
            point = x, y
            tile = base.tiles[point]
            if tile is Tile.VOID and point != geometry.exterior:
                continue
            px, py, w, h = view.tile_rect(point)
            rect = (px + .5, py + .5, max(1, w - 1), max(1, h - 1))
            if tile is Tile.WALL and point != geometry.exterior:
                canvas.fill(rect, WALL)
            else:
                color = colors.get(point, ILLEGAL if current and layer is not Layer.MAP else (32, 51, 68))
                if point in openings or point == geometry.exterior:
                    color = (132, 105, 75) if openings.get(point) != "passage" else (62, 91, 108)
                canvas.fill(rect, color)
                if point in openings or point == geometry.exterior:
                    canvas.label("+" if openings.get(point) != "passage" else "·",
                                 px + w / 2, py, TEXT, max(9, min(18, int(cell * .65))), center=True)
                if point in lanes or point in approaches:
                    canvas.fill((px + w * .12, py + h * .8, w * .76, max(2, h * .1)), ACCENT)
                if current and "Legal" in overlays and current.rejected[point] == 0:
                    canvas.outline((px+2, py+2, max(1,w-4), max(1,h-4)), (100, 198, 163))
                if current and "Legal" in overlays and point not in openings and current.rejected[point] != 0:
                    canvas.line((px+w*.30, py+h*.30), (px+w*.70, py+h*.70), (121, 80, 88))
    for landing, symbol in ((floor.analysis.arrival, "A"), (floor.analysis.destination, "U")):
        if landing is not None:
            px, py, w, h = view.tile_rect(landing)
            canvas.fill((px+w*.1, py+h*.1, w*.8, h*.8), (76, 95, 118))
            if cell >= 10:
                canvas.label(symbol, px+w/2, py+h*.11, TEXT, max(9, int(cell*.56)), center=True)
    for item in objects:
        for occupied in item.occupied:
            px, py, w, h = view.tile_rect(occupied)
            canvas.fill((px+w*.12, py+h*.12, w*.76, h*.76), BG if cell >= 8 else KIND_COLORS[item.offering.kind])
            canvas.outline((px+w*.12, py+h*.12, w*.76, h*.76), KIND_COLORS[item.offering.kind])
        px, py, w, h = view.tile_rect(item.anchor)
        symbol = SYMBOLS[item.offering.kind]
        if cell >= 8:
            canvas.label(symbol, px+w/2, py+h*.09, KIND_COLORS[item.offering.kind],
                         max(7, min(24, int(cell*.65))), center=True)
        if "IDs" in overlays and cell >= 20:
            canvas.label(str(item.offering.id), px+w*.87, py+h*.6, TEXT, max(9, int(cell*.28)), center=True)
    if "Faces" in overlays:
        for item in objects:
            for face in item.interaction_positions:
                px, py, w, h = view.tile_rect(face)
                canvas.outline((px+w*.16, py+h*.16, w*.68, h*.68), GOLD)
    if current and current.decision.selected and "Selected" in overlays:
        site = current.decision.selected.site
        px, py, w, h = view.tile_rect(site.position)
        canvas.outline((px+1, py+1, max(1,w-2), max(1,h-2)), TEXT)
        canvas.outline((px+3, py+3, max(1,w-6), max(1,h-6)), GOLD)
        if cell >= 14:
            canvas.fill((px+w*.22, py+h*.22, w*.56, h*.56), BG)
            canvas.label(SYMBOLS[current.decision.draw.offering.kind], px+w/2, py+h*.1,
                         GOLD, max(10, int(cell*.58)), center=True)
        else:
            canvas.fill((px+w*.25, py+h*.25, w*.5, h*.5), GOLD)
        if "Faces" in overlays:
            px, py, w, h = view.tile_rect(site.working_face)
            canvas.outline((px+w*.2, py+h*.2, w*.6, h*.6), GOLD)
    for marked, color in ((hovered, MUTED), (selected, TEXT)):
        if marked is not None:
            px, py, w, h = view.tile_rect(marked)
            canvas.outline((px, py, w, h), color)
    canvas.clip(None)
