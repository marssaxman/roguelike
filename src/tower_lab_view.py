"""Tower Lab's SDL rendering primitives and furnishing map presentation."""

from dataclasses import dataclass
from math import log, exp
from typing import TypeAlias

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from tcod import ffi, lib
from tcod.sdl.render import BlendMode, Renderer, Texture

from furnishing_experiment import Kind, Placement, Site, SYMBOLS, _walk
from furnishing_space import clear_behind, clear_patches, shifted, slots
from furnishing_geometry import occupied_tiles, Pose, RectSite, RejectedPose, aligned_ends, required_tiles, walkable_after
from maze.basemap import Position, Tile
from tower_lab_model import FACTOR_LAYERS, Layer, ObservedDecision, Playback, Viewport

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


@dataclass(frozen=True)
class FieldScale:
    layer: Layer
    maximum: float

    @classmethod
    def from_frame(cls, frame: ObservedDecision, layer: Layer, orientation: int | None = None) -> "FieldScale":
        values = np.asarray(list(frame.field_points(layer,orientation).values())) if frame.poses else frame.layer(layer)
        if layer in FACTOR_LAYERS:
            positive = values[values > 0]
            maximum = max(1.0, float(np.max(np.abs(np.log(positive))))) if len(positive) else 1.0
        else:
            maximum = float(values.max()) if len(values) else 0.0
        return cls(layer, maximum)

    @property
    def multiplier(self) -> bool:
        return self.layer in FACTOR_LAYERS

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
               overlays: set[str], selected: Position | None, hovered: Position | None,
               orientation: int | None = None, probe: frozenset[Position] = frozenset()) -> None:
    geometry = playback.geometry
    if geometry is None:
        return
    floor = geometry.floor
    current = playback.current
    colors: dict[Position, Color] = {}
    if layer is Layer.PATCH_VALUE:
        scale = FieldScale(layer, 9.0)
        colors = {point: scale.color(value) for point, value in playback.patch_values().items()}
    elif current is not None and layer is not Layer.MAP:
        scale = FieldScale.from_frame(current, layer, orientation)
        colors = {point: scale.color(value) for point,value in current.field_points(layer,orientation).items()}
    cell = view.cell
    canvas.clip(view.rect)
    base = geometry.base
    openings = {edge.position: edge.kind for room in floor.analysis.rooms.values() for edge in room.openings}
    lanes = set(floor.lane) if "Lane" in overlays else set()
    approaches = floor.approaches if "Lane" in overlays else frozenset()
    ordinary_overlays = {"Endpoints", "Reachable", "Routes", "Bottlenecks", "Use conflicts"}
    networks = playback.circulation_networks() if ordinary_overlays & overlays else {}
    ordinary_reached = frozenset(point for network in networks.values() for point in network.reached) if "Reachable" in overlays else frozenset()
    witness = frozenset(point for network in networks.values() for point in network.witness) if "Routes" in overlays else frozenset()
    endpoint_tiles = frozenset(point for network in networks.values() for point in network.endpoints) if "Endpoints" in overlays else frozenset()
    missing = frozenset(point for network in networks.values() for point in network.missing) if "Endpoints" in overlays else frozenset()
    bottlenecks = playback.circulation_bottlenecks() if "Bottlenecks" in overlays else frozenset()
    critical_use = frozenset(point for use in playback.circulation_uses().values() for point in use.critical) if "Use conflicts" in overlays else frozenset()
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
                color = colors.get(point, ILLEGAL if (current and layer is not Layer.MAP) or layer is Layer.PATCH_VALUE else (32, 51, 68))
                if point in openings or point == geometry.exterior:
                    color = (132, 105, 75) if openings.get(point) != "passage" else (62, 91, 108)
                canvas.fill(rect, color)
                if point in openings or point == geometry.exterior:
                    canvas.label("+" if openings.get(point) != "passage" else "·",
                                 px + w / 2, py, TEXT, max(9, min(18, int(cell * .65))), center=True)
                if point in lanes or point in approaches:
                    reference_color = (GOLD if geometry.settings.ordinary_policy == "strict" else
                                       MUTED if geometry.settings.ordinary_policy == "adaptive" else ACCENT)
                    canvas.fill((px + w * .12, py + h * .8, w * .76, max(2, h * .1)), reference_color)
                if point in ordinary_reached:
                    canvas.outline((px+w*.12,py+h*.12,w*.76,h*.76),(61,118,112))
                if point in witness:
                    canvas.fill((px+w*.31,py+h*.31,w*.38,h*.38),ACCENT)
                if point in endpoint_tiles:
                    canvas.outline((px+1,py+1,max(1,w-2),max(1,h-2)),(229,112,123) if point in missing else GOLD)
                if point in bottlenecks:
                    canvas.outline((px+w*.2,py+h*.2,w*.6,h*.6),GOLD)
                if point in critical_use:
                    canvas.line((px+w*.22,py+h*.22),(px+w*.78,py+h*.78),(229,112,123))
                    canvas.line((px+w*.78,py+h*.22),(px+w*.22,py+h*.78),(229,112,123))
                if current and "Legal" in overlays and current.rejection_at(point, orientation) is None:
                    canvas.outline((px+2, py+2, max(1,w-4), max(1,h-4)), (100, 198, 163))
                if current and "Legal" in overlays and point not in openings and current.rejection_at(point, orientation) is not None:
                    canvas.line((px+w*.30, py+h*.30), (px+w*.70, py+h*.70), (121, 80, 88))
    for landing, symbol in ((floor.analysis.arrival, "A"), (floor.analysis.destination, "U")):
        if landing is not None:
            px, py, w, h = view.tile_rect(landing)
            canvas.fill((px+w*.1, py+h*.1, w*.8, h*.8), (76, 95, 118))
            if cell >= 10:
                canvas.label(symbol, px+w/2, py+h*.11, TEXT, max(9, int(cell*.56)), center=True)
    def rectangle(anchor: Position, pose: Pose) -> Rect:
        px,py,w,h = view.tile_rect(anchor)
        return px,py,w*pose.width,h*pose.height

    def front_edge(rect: Rect, pose: Pose, color: Color) -> None:
        x,y,w,h = rect
        if pose.back == "north":
            canvas.line((x+2,y+h-2),(x+w-2,y+h-2),color)
        elif pose.back == "south":
            canvas.line((x+2,y+2),(x+w-2,y+2),color)
        elif pose.back == "east":
            canvas.line((x+2,y+2),(x+2,y+h-2),color)
        elif pose.back == "west":
            canvas.line((x+w-2,y+2),(x+w-2,y+h-2),color)

    def backing_edge(rect: Rect, pose: Pose, color: Color) -> None:
        if pose.back:
            opposite = {"north":"south", "south":"north", "east":"west", "west":"east"}
            front_edge(rect, Pose(pose.width,pose.height,opposite[pose.back]),color)

    occupied_cells = {point: item.offering.kind for item in objects for point in item.occupied}
    for item in objects:
        pose = item.pose or Pose()
        px,py,w,h = rectangle(item.anchor,pose)
        color = KIND_COLORS[item.offering.kind]
        margin = cell*.12
        body = (px+margin,py+margin,w-2*margin,h-2*margin)
        canvas.fill(body, BG if cell >= 8 else color)
        canvas.outline(body,color)
        if pose.back:
            front_edge(body,pose,TEXT)
            if "Faces" in overlays:
                backing_edge(body,pose,GOLD)
        symbol = SYMBOLS[item.offering.kind]
        if cell >= 8:
            font_size = max(7,min(24,int(cell*.65)))
            dimensions = f"{pose.width}×{pose.height}"
            label = f"{symbol} {dimensions}" if pose.width*pose.height > 1 and cell >= 15 else symbol
            if canvas.text_width(label,font_size) > w-6:
                label = symbol
                if pose.width*pose.height > 1 and cell >= 15 and h >= 2*cell:
                    canvas.label(dimensions,px+w/2,py+h/2+cell*.25,color,max(10,int(cell*.42)),center=True,max_width=w-6)
            canvas.label(label, px+w/2, py+h/2-cell*.35, color,font_size,center=True,max_width=w-4)
        if "IDs" in overlays and cell >= 16:
            canvas.label(str(item.offering.id),px+w-margin-6,py+h-cell*.55,TEXT,max(9,int(cell*.28)),center=True)
    if "Faces" in overlays or "Seats" in overlays:
        for item in objects:
            for face in item.interaction_positions:
                if "Faces" not in overlays and item.offering.kind is not Kind.WORKTABLE:
                    continue
                px,py,w,h = view.tile_rect(face)
                color = GOLD if face in item.required else ACCENT if face in item.reachable else (155,87,99)
                if "Seats" in overlays and item.offering.kind is Kind.WORKTABLE and occupied_cells.get(face) is Kind.CHAIR:
                    color = TEXT
                canvas.outline((px+w*.16,py+h*.16,w*.68,h*.68), color)
    if "Clearance" in overlays and geometry.settings.mode != "legacy":
        placed = playback.placements
        occupancy = {point: item for item in placed for point in occupied_tiles(item.site)}
        reached = _walk(floor.analysis.arrival, walkable_after(floor, placed))[0].keys()
        route = floor.landings | floor.approaches | frozenset(floor.lane)
        for placement in placed:
            for point, direction in slots(placement):
                occupant = occupancy.get(point)
                if point not in reached or (placement.offering.kind is Kind.WORKTABLE and point in floor.landings):
                    continue
                if occupant is not None and not (placement.offering.kind in (Kind.WORKTABLE,Kind.DESK)
                                                  and occupant.offering.kind is Kind.CHAIR):
                    continue
                behind = shifted(point, direction)
                if behind not in geometry.floor.analysis.rooms[placement.site.room_id].tiles:
                    # A blocked outward edge still matters; mark the slot rather than draw outside the map.
                    behind = point
                    shade = (140,78,90)
                else:
                    shade = (176,138,81) if point in route else (80,145,131) if clear_behind(
                        point,direction,occupancy,reached) else (140,78,90)
                bx,by,bw,bh = view.tile_rect(behind)
                canvas.fill((bx+bw*.43,by+bh*.43,max(2,bw*.14),max(2,bh*.14)),shade)
    for point in missing:
        px,py,w,h = view.tile_rect(point)
        canvas.line((px+2,py+2),(px+w-2,py+h-2),(229,112,123))
        canvas.line((px+w-2,py+2),(px+2,py+h-2),(229,112,123))
    if current and current.poses and "Preview" in overlays:
        anchor = selected if selected is not None else hovered
        if anchor is not None:
            pose = current.poses[current.pose_index_at(anchor,orientation)]
            result, candidate_reached = playback.inspect_context(anchor,orientation)
            if ordinary_overlays & overlays:
                provisional = playback.candidate_circulation(anchor,orientation)
                if provisional:
                    before, after = provisional
                    for point in after.witness - before.witness:
                        nx,ny,nw,nh = view.tile_rect(point)
                        canvas.outline((nx+1,ny+1,max(1,nw-2),max(1,nh-2)),(120,240,175))
                    for point in before.witness - after.witness:
                        nx,ny,nw,nh = view.tile_rect(point)
                        canvas.outline((nx+2,ny+2,max(1,nw-4),max(1,nh-4)),(213,107,121))
                    for point in after.missing:
                        nx,ny,nw,nh = view.tile_rect(point)
                        canvas.line((nx+2,ny+2),(nx+nw-2,ny+nh-2),(255,105,119))
                        canvas.line((nx+nw-2,ny+2),(nx+2,ny+nh-2),(255,105,119))
                    if isinstance(result, Site) and "Use conflicts" in overlays:
                        candidate_use = playback.candidate_use(result,after)
                        if candidate_use is not None:
                            for point in candidate_use.standing | candidate_use.seated:
                                nx,ny,nw,nh = view.tile_rect(point)
                                shade = (255,105,119) if point in candidate_use.critical else (120,240,175)
                                canvas.outline((nx+nw*.12,ny+nh*.12,nw*.76,nh*.76),shade)
            color = (229,112,123) if isinstance(result,RejectedPose) else ACCENT
            px,py,w,h = rectangle(anchor,pose)
            canvas.translucent((px+1,py+1,w-2,h-2),color)
            canvas.outline((px+1,py+1,w-2,h-2),color)
            front_edge((px,py,w,h),pose,TEXT)
            backing_edge((px,py,w,h),pose,GOLD if not isinstance(result,RejectedPose) else color)
            for face in pose.interactions(anchor):
                if current.decision.draw.offering.kind not in (Kind.WORKTABLE,Kind.BOOKCASE):
                    break
                fx,fy,fw,fh = view.tile_rect(face)
                reachable = isinstance(result,RectSite) and face in result.available
                shade = GOLD if isinstance(result,RectSite) and face in required_tiles(result) else ACCENT if reachable else (155,87,99)
                if reachable and occupied_cells.get(face) is Kind.CHAIR:
                    shade = TEXT
                canvas.outline((fx+2,fy+2,max(1,fw-4),max(1,fh-4)),shade)
            if isinstance(result,RejectedPose):
                if result.point is not None:
                    px,py,w,h = view.tile_rect(result.point)
                    canvas.line((px,py),(px+w,py+h),color)
                    canvas.line((px+w,py),(px,py+h),color)
                elif result.furnishing is not None:
                    for item in objects:
                        if item.offering.id == result.furnishing:
                            canvas.outline(rectangle(item.anchor,item.pose or Pose()),color)
            elif isinstance(result, Site) and ("Clearance" in overlays or layer is Layer.PATCH_LOSS):
                preview_item = Placement(current.decision.offering, result)
                occupied = set(occupied_cells) | occupied_tiles(result)
                route = floor.landings | floor.approaches | frozenset(floor.lane)
                room = floor.analysis.rooms[result.room_id]
                for point, direction in slots(preview_item) if "Clearance" in overlays else ():
                    behind = shifted(point, direction)
                    if point not in room.tiles:
                        continue
                    bx, by, bw, bh = view.tile_rect(behind)
                    usable = (point in candidate_reached and
                              (point not in occupied or current.decision.offering.kind in (Kind.WORKTABLE,Kind.DESK)
                               and occupied_cells.get(point) is Kind.CHAIR) and
                              (current.decision.offering.kind is not Kind.WORKTABLE or point not in floor.landings))
                    clear = usable and behind in candidate_reached and behind not in occupied
                    shade = GOLD if usable and point in route else ACCENT if clear else (229,112,123)
                    canvas.outline((bx+bw*.3,by+bh*.3,bw*.4,bh*.4),shade)
                if layer is Layer.PATCH_LOSS:
                    for patch in clear_patches(room.tiles - occupied_cells.keys()):
                        if patch & occupied_tiles(result):
                            px,py,w,h = rectangle(min(patch),Pose(3,3))
                            canvas.outline((px+2,py+2,w-4,h-4),GOLD)
            if isinstance(result,RectSite) and result.pose.back:
                for placement in playback.placements:
                    if isinstance(placement.site,RectSite) and aligned_ends(result,placement.site):
                        canvas.outline(rectangle(placement.site.position,placement.site.pose),ACCENT)
    actual_frame = playback.actual_current
    if actual_frame and actual_frame.decision.selected and "Selected" in overlays:
        site = actual_frame.decision.selected.site
        pose = site.pose if isinstance(site,RectSite) else Pose()
        px,py,w,h = rectangle(site.position,pose)
        canvas.outline((px+1,py+1,max(1,w-2),max(1,h-2)),TEXT)
        canvas.outline((px+3,py+3,max(1,w-6),max(1,h-6)),GOLD)
        if cell >= 14:
            canvas.label(SYMBOLS[actual_frame.decision.offering.kind],px+w/2,py+h/2-cell*.35,
                         GOLD,max(10,int(cell*.58)),center=True)
        else:
            canvas.fill((px+cell*.25,py+cell*.25,cell*.5,cell*.5),GOLD)
        if "Faces" in overlays:
            for point in required_tiles(site):
                fx,fy,fw,fh = view.tile_rect(point)
                canvas.outline((fx+fw*.2,fy+fh*.2,fw*.6,fh*.6),GOLD)
    if actual_frame and actual_frame.assembly and "Selected" in overlays:
        for member in actual_frame.assembly.members[1:]:
            px,py,w,h = view.tile_rect(member.site.position)
            canvas.outline((px+2,py+2,max(1,w-4),max(1,h-4)),GOLD)
            if cell >= 14:
                canvas.label(SYMBOLS[member.offering.kind],px+w/2,py+h/2-cell*.35,
                             GOLD,max(10,int(cell*.58)),center=True)
    for point in probe:
        px,py,w,h = view.tile_rect(point)
        canvas.fill((px+w*.35,py+h*.35,max(2,w*.3),max(2,h*.3)),ACCENT)
    for marked, color in ((hovered, MUTED), (selected, TEXT)):
        if marked is not None:
            px, py, w, h = view.tile_rect(marked)
            canvas.outline((px, py, w, h), color)
    canvas.clip(None)
