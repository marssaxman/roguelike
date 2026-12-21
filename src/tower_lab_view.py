"""Tower Lab's SDL rendering primitives and furnishing map presentation."""

from typing import TypeAlias

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from tcod import ffi, lib
from tcod.sdl.render import BlendMode, Renderer, Texture

from furnishing.model import Kind
from furnishing.geometry import Pose, RectSite, occupied_tiles, interaction_tiles, required_tiles
from maze.basemap import Position, Tile
from tower_lab_model import Feasibility, Layer, Playback, Viewport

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
    Kind.BED: (234, 146, 179), Kind.BEDSIDE_STAND: (212, 164, 151),
    Kind.BATHTUB: (111, 222, 216), Kind.WASHSTAND: (169, 224, 238),
    Kind.SETTEE: (241, 154, 213), Kind.ARMCHAIR: (206, 135, 207),
    Kind.CHEST: (200, 166, 107),
}


SYMBOLS = {
    Kind.RANGE: "R", Kind.WORKTABLE: "T", Kind.CUPBOARD: "C",
    Kind.BOOKCASE: "B", Kind.DESK: "D", Kind.CHAIR: "h",
    Kind.BED: "Z", Kind.BEDSIDE_STAND: "N", Kind.BATHTUB: "V",
    Kind.WASHSTAND: "W", Kind.SETTEE: "S", Kind.ARMCHAIR: "a", Kind.CHEST: "X",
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

    def translucent(self, rect: Rect, color: Color) -> None:
        previous = self.renderer.draw_blend_mode
        self.renderer.draw_blend_mode = BlendMode.BLEND
        self.renderer.draw_color = (*color, 85)
        self.renderer.fill_rect(rect)
        self.renderer.draw_blend_mode = previous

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


def draw_floor(canvas: Canvas, playback: Playback, view: Viewport, layer: Layer,
               overlays: set[str], selected: Position | None, hovered: Position | None,
               probe: Feasibility | None = None) -> None:
    geometry = playback.geometry
    if geometry is None:
        return
    floor = geometry.floor
    points = probe.field(layer) if probe and layer is not Layer.MAP else {}
    maximum = max(points.values(), default=1.)
    openings = {o.position: o.kind for r in floor.analysis.rooms.values() for o in r.openings}
    owners = {p: rid for rid, room in floor.analysis.rooms.items() for p in room.tiles}
    networks = playback.circulation_networks()
    reached = frozenset(p for n in networks.values() for p in n.reached)
    witness = frozenset(p for n in networks.values() for p in n.witness)
    missing = frozenset(p for n in networks.values() for p in n.clear - n.reached)
    bottlenecks = playback.circulation_bottlenecks() if "Bottlenecks" in overlays else frozenset()
    uses = playback.circulation_uses() if overlays & {"Faces", "Seats", "Use conflicts"} else {}
    endpoints = floor.approaches | floor.landings
    lane = frozenset(floor.lane)
    cell = view.cell
    canvas.clip(view.rect)
    left, top, right, bottom = geometry.bounds
    for x in range(left, right):
        for y in range(top, bottom):
            point = (x, y)
            tile = geometry.base.tiles[point]
            if tile is Tile.VOID:
                continue
            rect = view.tile_rect(point)
            px,py,w,h = rect
            if tile is Tile.WALL:
                canvas.fill(rect,WALL)
                continue
            color = (38,56,68) if owners.get(point) == geometry.settings.room_id else INSET
            if point in openings or point == geometry.exterior:
                color = (132,105,75) if openings.get(point) != "passage" else (62,91,108)
            if point in points:
                color = blend(LOW,HIGH,min(1.,points[point]/maximum)) if maximum else LOW
            canvas.fill(rect,color)
            if "Lane" in overlays and point in lane:
                canvas.fill((px+w*.12,py+h*.8,w*.76,max(2,h*.1)),MUTED)
            if "Reachable" in overlays and point in reached:
                canvas.outline((px+w*.12,py+h*.12,w*.76,h*.76),ACCENT)
            if "Routes" in overlays and point in witness:
                canvas.fill((px+w*.31,py+h*.31,w*.38,h*.38),ACCENT)
            if "Endpoints" in overlays and point in endpoints:
                canvas.outline((px+1,py+1,max(1,w-2),max(1,h-2)),GOLD)
            if point in bottlenecks or point in missing:
                canvas.outline((px+2,py+2,max(1,w-4),max(1,h-4)),(229,112,123))
            if point in openings and cell>=10:
                canvas.label("·" if openings[point]=="passage" else "+",px+w/2,py,TEXT,max(9,min(18,int(cell*.65))),center=True)
    for landing,symbol in ((floor.analysis.arrival,"A"),(floor.analysis.destination,"U")):
        if landing is not None:
            px,py,w,h=view.tile_rect(landing)
            canvas.fill((px+w*.1,py+h*.1,w*.8,h*.8),(76,95,118))
            if cell>=10:canvas.label(symbol,px+w/2,py+h*.11,TEXT,max(9,int(cell*.56)),center=True)

    def rectangle(anchor: Position, pose: Pose) -> Rect:
        px,py,w,h=view.tile_rect(anchor)
        return px,py,w*pose.width,h*pose.height

    for item in playback.placements:
        site=item.site
        pose=site.pose if isinstance(site,RectSite) else Pose()
        px,py,w,h=rectangle(site.position,pose)
        margin=cell*.12
        body=(px+margin,py+margin,w-2*margin,h-2*margin)
        color=KIND_COLORS[item.offering.kind]
        canvas.fill(body,BG if cell>=8 else color)
        canvas.outline(body,color)
        if pose.back:
            dx,dy={"north":(0,-1),"south":(0,1),"west":(-1,0),"east":(1,0)}[pose.back]
            bx,by,bw,bh=body
            if dx:
                edge=bx if dx<0 else bx+bw
                canvas.line((edge,by),(edge,by+bh),GOLD)
            else:
                edge=by if dy<0 else by+bh
                canvas.line((bx,edge),(bx+bw,edge),GOLD)
        if cell>=8:
            label=SYMBOLS[item.offering.kind]
            if pose.width*pose.height>1 and cell>=15:label+=f" {pose.width}×{pose.height}"
            canvas.label(label,px+w/2,py+h/2-cell*.35,color,max(7,min(24,int(cell*.65))),center=True,max_width=w-4)
        if "IDs" in overlays and cell>=16:
            canvas.label(str(item.offering.id),px+w/2,py+h-cell*.45,TEXT,max(9,int(cell*.28)),center=True)
        use=uses.get(item.offering.id)
        if use:
            if "Faces" in overlays:
                for point in interaction_tiles(site):
                    fx,fy,fw,fh=view.tile_rect(point)
                    shade=GOLD if point in required_tiles(site) else ACCENT if point in use.standing or point in use.seated else (155,87,99)
                    canvas.outline((fx+fw*.16,fy+fh*.16,fw*.68,fh*.68),shade)
            if "Seats" in overlays:
                for point in use.seated:
                    fx,fy,fw,fh=view.tile_rect(point)
                    canvas.outline((fx+fw*.2,fy+fh*.2,fw*.6,fh*.6),TEXT)
            if "Use conflicts" in overlays:
                for point in use.critical:
                    fx,fy,fw,fh=view.tile_rect(point)
                    canvas.line((fx+2,fy+2),(fx+fw-2,fy+fh-2),(229,112,123))
    if "Selected" in overlays and playback.current:
        for member in playback.current.members:
            site=member.site
            px,py,w,h=rectangle(site.position,site.pose if isinstance(site,RectSite) else Pose())
            canvas.outline((px+2,py+2,max(1,w-4),max(1,h-4)),GOLD)
            if cell>=14:canvas.label(SYMBOLS[member.offering.kind],px+w/2,py+h/2-cell*.35,GOLD,max(10,int(cell*.58)),center=True)
    if probe:
        for point in probe.anchors:
            px,py,w,h=view.tile_rect(point)
            canvas.fill((px+w*.35,py+h*.35,max(2,w*.3),max(2,h*.3)),ACCENT)
    for marked,color in ((hovered,MUTED),(selected,TEXT)):
        if marked is not None:
            canvas.outline(view.tile_rect(marked),color)
    canvas.clip(None)
