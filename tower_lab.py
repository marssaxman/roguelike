#!/usr/bin/env python3
"""Interactive desktop debugger for room furnishing."""

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
import sys
from time import monotonic, sleep

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PIL import Image
import tcod.event as events
from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import Window, new_window

from furnishing.activities import ACTIVITIES, activity_vector
from furnishing.inventory import InventorySettings
from furnishing.assemblies import ASSEMBLY_PRIMARY, AssemblyKind, AssemblySite
from furnishing.model import Kind, Rejection
from furnishing.geometry import RectSite, RejectedPose, SizedOffering, aligned_ends, size_of, sizes_for
from tower_lab_scenarios import SCENARIOS
from generation_seeds import choose_seed, parse_seed
from maze.basemap import Position
from maze.create import TOWER_STORIES
from tower_lab_model import FACTOR_LAYERS, Feasibility, GenerationFinished, Layer, Playback, Settings, Viewport
from tower_lab_view import (
    ACCENT, BG, BORDER, GOLD, ILLEGAL, INSET, KIND_COLORS, MUTED, PANEL, TEXT, ZERO,
    Canvas, FieldScale, Point, Rect, SYMBOLS, contains, draw_floor,
)
from tower_lab_worker import AlternativeJob, GenerationJob


@dataclass(frozen=True)
class Button:
    rect: Rect
    action: Callable[[], None]


REJECTION_TEXT = {
    Rejection.OUTSIDE_ROOM: "Outside interior furnishing tiles",
    Rejection.OCCUPIED: "Occupied by an existing furnishing",
    Rejection.LANDING: "Reserved landing",
    Rejection.PROTECTED: "Protected circulation or opening approach",
    Rejection.WORKING_FACE: "Required working face of an existing furnishing",
    Rejection.UNREACHABLE_ROOM: "Room access requirements cannot be reached",
    Rejection.UNREACHABLE_SEAT: "Seat is unreachable from the room's required points",
    Rejection.NEEDS_WALL: "Requires an eligible wall site",
    Rejection.NO_FREE_FACE: "No free working face",
    Rejection.BLOCKS_ACCESS: "Would disconnect a required point",
    Rejection.UNREACHABLE_FACE: "No reachable working face",
    Rejection.CIRCULATION_ENDPOINT: "Would occupy an ordinary circulation endpoint",
    Rejection.BLOCKS_CIRCULATION: "Would disconnect ordinary circulation endpoints",
    Rejection.INVALID_CIRCULATION_PREFIX: "Starting room already violates circulation requirements",
    Rejection.NO_ASSEMBLY_SEAT: "No reachable legal new assembly seat",
    Rejection.ISOLATES_FLOOR: "Would isolate otherwise walkable interior floor",
}


class Lab:
    def __init__(self, window: Window, canvas: Canvas, settings: Settings) -> None:
        self.window = window
        self.canvas = canvas
        self.settings = settings
        self.seed_text = str(settings.seed)
        self.inventory_text = {"inventory_seed": str(settings.inventory_seed),
                               "room": str(settings.room_id) if settings.room_id is not None else "",
                               "spaciousness": f"{settings.spaciousness:g}",
                               **{a: f"{v:g}" for a,v in zip(ACTIVITIES, activity_vector(settings.activities))}}
        self.playback = Playback()
        self.job: GenerationJob | None = None
        self.finished: GenerationFinished | None = None
        self.layer = Layer.PROBABILITY
        self.overlays = {"Selected", "Preview", "Endpoints", "Routes"}
        self.orientation: int | None = None
        self.alternative_job: AlternativeJob | None = None
        self.probe: tuple[int, str, Feasibility] | None = None
        self.view: Viewport | None = None
        self.focus: str | None = None
        self.replace_text = False
        self.hovered: Position | None = None
        self.selected: Position | None = None
        self.pointer: Point = (0, 0)
        self.pan_from: Point | None = None
        self.scrubbing = False
        self.speed = 1.0
        self.last_step = monotonic()
        self.detail_offset = 0
        self.buttons: list[Button] = []
        self.menu: tuple[Rect, Sequence[tuple[str, Callable[[], None]]]] | None = None
        self.timeline: Rect = (0, 0, 1, 1)
        self.detail_rect: Rect = (0, 0, 1, 1)
        self.error = ""
        self.dirty = False
        self.regenerate()

    def stop_focus(self) -> None:
        if self.focus is not None:
            lib.SDL_StopTextInput(self.window.p)
        self.focus = None

    def edit(self, field: str) -> None:
        self.focus = field
        self.replace_text = True
        lib.SDL_StartTextInput(self.window.p)

    def toggle_planned(self) -> None:
        self.settings = replace(self.settings, planned=not self.settings.planned)
        self.dirty = True
        self.regenerate()

    def update_setting(self, *, floor: int) -> None:
        self.settings = replace(self.settings, floor=floor, room_id=None, scenario=None)
        self.inventory_text["room"] = ""
        self.dirty = True

    def set_scenario(self, name: str | None) -> None:
        self.settings = replace(self.settings, scenario=name, room_id=None, planned=self.settings.planned and name is None)
        self.inventory_text["room"] = ""
        self.dirty = True

    def cancel_alternative(self) -> None:
        if self.alternative_job:
            self.alternative_job.dispose()
            self.alternative_job = None

    def inspect_size(self, size: tuple[int, int] | None) -> None:
        self.cancel_alternative()
        self.playback.playing = False
        self.playback.alternative = None
        self.orientation = None
        self.detail_offset = 0
        if size is not None:
            self.alternative_job = AlternativeJob(self.playback, size)

    def set_orientation(self, orientation: int | None) -> None:
        self.orientation = orientation
        self.detail_offset = 0

    def run_probe(self, kind: Kind, size: tuple[int,int]) -> None:
        self.playback.playing = False
        self.probe = (self.playback.position, f"{kind.value} {size[0]}×{size[1]}", self.playback.feasibility(kind,size))
        self.detail_offset = 0

    def regenerate(self) -> None:
        self.cancel_alternative()
        self.stop_focus()
        try:
            seed = parse_seed(self.seed_text)
            v = self.inventory_text
            activities = (float(v["cooking"]), float(v["eating"]), float(v["reading"]), float(v["writing"]),
                          float(v["sleeping"]), float(v["bathing"]), float(v["lounging"]), float(v["storage"]))
            spec = InventorySettings(activities, parse_seed(v["inventory_seed"]), float(v["spaciousness"]))
            self.settings = replace(self.settings, activities=activities, inventory_seed=spec.seed,
                                    spaciousness=spec.spaciousness, room_id=int(v["room"]) if v["room"] else None)
        except (ValueError, argparse.ArgumentTypeError) as exc:
            self.error = str(exc)
            return
        if self.job is not None:
            self.job.dispose()
        self.settings = replace(self.settings, seed=seed)
        self.playback = Playback()
        self.job = GenerationJob(self.settings)
        self.finished = None
        self.view = None
        self.selected = self.hovered = None
        self.orientation = None
        self.probe = None
        self.detail_offset = 0
        self.dirty = False
        self.error = ""

    def randomize(self) -> None:
        self.seed_text = str(choose_seed(None))
        self.regenerate()

    def cancel(self) -> None:
        self.cancel_alternative()
        if self.job is not None:
            self.job.cancelled.set()
        self.playback.playing = False

    def shutdown(self) -> None:
        self.cancel_alternative()
        if self.job is not None:
            self.job.dispose()
            self.job = None

    def tick(self) -> bool:
        previous = (id(self.playback.geometry), len(self.playback.history), len(self.playback.inventory_history), self.playback.position,
                    self.playback.playing, self.finished)
        if self.job is not None and self.finished is None:
            result = self.job.poll(self.playback)
            if result is not None:
                self.finished = result
                if result.error:
                    self.error = result.error
        alternative_changed = False
        if self.alternative_job:
            if self.alternative_job.position != self.playback.position:
                self.cancel_alternative()
            else:
                alternative = self.alternative_job.poll()
                if alternative is not None:
                    if isinstance(alternative, str):
                        self.error = alternative
                    else:
                        self.playback.alternative = self.playback.position, alternative
                    self.cancel_alternative()
                    alternative_changed = True
        if self.playback.playing and monotonic() - self.last_step >= .65 / self.speed:
            if self.playback.position < len(self.playback.history):
                self.playback.step(1)
                self.last_step = monotonic()
                self.detail_offset = 0
            elif self.finished is not None:
                self.playback.playing = False
        current = (id(self.playback.geometry), len(self.playback.history), len(self.playback.inventory_history), self.playback.position,
                   self.playback.playing, self.finished)
        return current != previous or alternative_changed

    def seek(self, index: int) -> None:
        self.cancel_alternative()
        self.playback.playing = False
        self.playback.seek(index)
        self.detail_offset = 0

    def toggle_play(self) -> None:
        if self.playback.position == len(self.playback.history) and self.finished:
            self.playback.seek(0)
        self.playback.playing = not self.playback.playing
        self.last_step = monotonic()

    def toggle_overlay(self, name: str) -> None:
        if name in self.overlays:
            self.overlays.remove(name)
        else:
            self.overlays.add(name)

    def button(self, rect: Rect, label: str, action: Callable[[], None],
               *, active: bool = False, enabled: bool = True) -> None:
        c = self.canvas
        c.fill(rect, ACCENT if active else (35, 49, 65) if enabled else INSET)
        if not active:
            c.outline(rect, BORDER)
        x, y, w, h = rect
        c.label(label, x + w / 2, y + (h - 19) / 2, BG if active else TEXT if enabled else MUTED,
                15, center=True, max_width=w - 8)
        if enabled:
            self.buttons.append(Button(rect, action))

    def menu_button(self, rect: Rect, label: str, choices: Sequence[tuple[str, Callable[[], None]]]) -> None:
        self.button(rect, label + "  ▾", lambda: self.open_menu(rect, choices))

    def open_menu(self, rect: Rect, choices: Sequence[tuple[str, Callable[[], None]]]) -> None:
        self.menu = (rect, choices)

    def entry(self, rect: Rect, label: str, field: str, *, enabled: bool = True) -> None:
        c = self.canvas
        c.fill(rect, INSET)
        c.outline(rect, ACCENT if self.focus == field else BORDER)
        x, y, w, h = rect
        c.label(label, x + 9, y + (h - 19) / 2, TEXT if enabled else MUTED, 16,
                max_width=w - 18)
        if enabled:
            self.buttons.append(Button(rect, lambda: self.edit(field)))

    def controls(self, width: int) -> None:
        c = self.canvas
        c.label("Tower Lab", 20, 10, TEXT, 29)
        c.label("Local furnishing", 180, 20, ACCENT, 16)
        count = len(self.playback.history)
        cancelling = self.job is not None and self.job.cancelled.is_set() and self.finished is None
        status = (f"Cancelling · {count} acquisitions" if cancelling else
                  f"Generating · {count} acquisitions" if self.finished is None else
                  "Generation failed" if self.finished.error else
                  f"Cancelled · {count} acquisitions" if self.finished.cancelled else
                  f"{count} acquisitions · {self.finished.seconds:.2f}s")
        c.label(status, width - c.text_width(status, 16) - 20, 20, GOLD if self.finished is None else MUTED, 16)
        self.inventory_controls(width)

    def inventory_controls(self, width: int) -> None:
        c = self.canvas
        v = self.inventory_text
        def entry(x: int, y: int, w: int, label: str, key: str, enabled: bool = True) -> None:
            c.label(label, x, y-20, MUTED, 13)
            geometry = self.playback.geometry
            if self.settings.planned and geometry and key in ACTIVITIES:
                value = f"{activity_vector(geometry.settings.activities)[ACTIVITIES.index(key)]:.3g}"
            elif self.settings.planned and geometry and key == "inventory_seed":
                value = str(geometry.settings.inventory_seed)
            elif self.settings.planned and geometry and key == "spaciousness":
                value = f"{geometry.settings.spaciousness:g}"
            else:
                value = self.seed_text if key == "seed" else v[key]
            self.entry((x,y,w,29), value, key, enabled=enabled)
        entry(20,64,120,"Tower seed","seed")
        c.label("Floor",148,44,MUTED,13)
        self.menu_button((148,64,66,29), str(self.settings.floor),
                         [(str(i),partial(self.update_setting,floor=i)) for i in range(1,TOWER_STORIES+1)])
        c.label("Room geometry",222,44,MUTED,13)
        self.menu_button((222,64,150,29), self.settings.scenario or "Tower floor",
                         [("Tower floor",partial(self.set_scenario,None))]+
                         [(name,partial(self.set_scenario,name)) for name in SCENARIOS])
        entry(380,64,56,"Room ID","room")
        entry(444,64,110,"Inventory seed","inventory_seed",enabled=not self.settings.planned)
        entry(562,64,96,"Spaciousness","spaciousness",enabled=not self.settings.planned)
        self.button((666,64,84,29),"Random",self.randomize)
        self.button((758,64,104,29),"Regenerate",self.regenerate,active=self.dirty)
        self.button((870,64,90,29),"Cancel",self.cancel,enabled=self.finished is None)
        for i,activity in enumerate(ACTIVITIES):
            entry(20+i*106,123,98,activity.title(),activity,enabled=not self.settings.planned)
        self.button((20,165,148,29),"Fit whole floor",self.fit_floor)
        self.button((180,165,180,29),"Planned demand" if self.settings.planned else "Manual demand",self.toggle_planned,
                    enabled=self.settings.scenario is None)
        self.ordinary_menu((370,165,180,29))
        geometry = self.playback.geometry
        if geometry:
            probes = [("Clear probe", partial(setattr, self, "probe", None))]
            probes += [(f"{kind.value} {size[0]}×{size[1]}", partial(self.run_probe, kind, size))
                       for kind in Kind for size in sizes_for(kind)]
            self.menu_button((560,165,162,29), "Probe legal poses", probes)
        rooms = ""
        if geometry:
            rooms = f"Selected room {geometry.settings.room_id} · Room IDs: " + ", ".join(str(r) for r in sorted(geometry.floor.analysis.rooms))
        c.label(self.error or ("Settings changed · Regenerate" if self.dirty else rooms),
                20,202,GOLD if self.error or self.dirty else MUTED,14,max_width=width-40)

    def ordinary_menu(self, rect: Rect) -> None:
        names = ("Endpoints","Reachable","Routes","Bottlenecks","Use conflicts")
        self.menu_button(rect,"Ordinary overlays",
                         [(("✓ " if name in self.overlays else "○ ") + name,partial(self.toggle_overlay,name))
                          for name in names])

    def draw(self, *, present: bool = True) -> None:
        c = self.canvas
        width, height = c.renderer.output_size
        self.buttons.clear()
        c.fill((0, 0, width, height), BG)
        self.controls(width)
        top, bottom = 226, height - 78
        right_width = max(340, min(440, width // 3))
        map_rect = (16, top, width - right_width - 40, bottom - top)
        side = (width - right_width - 16, top, right_width, bottom - top)
        c.fill(map_rect, PANEL)
        c.fill(side, PANEL)
        self.draw_map_panel(map_rect)
        self.draw_inventory_log(side)
        self.draw_playback(width, height)
        self.draw_menu(width, height)
        if present:
            c.renderer.present()

    def draw_map_panel(self, rect: Rect) -> None:
        c = self.canvas
        x, y, w, h = rect
        frame = self.playback.current
        title = (f"{frame.decision.offering.kind.value.title()} · decision {self.playback.position + 1}"
                 if frame else f"Floor plan · {len(self.playback.placements)} placed")
        if frame and frame.poses:
            a,b = size_of(frame.decision.offering)
            name = frame.assembly.selected.value.title() if frame.assembly and frame.assembly.selected else frame.decision.offering.kind.value.title()
            title = f"{name} {a}×{b} · draw {self.playback.position+1}"
            if self.playback.alternative:
                title += " · alternative"
        c.label(title, x + 14, y + 10, TEXT, 22)
        layer_rect = (x + 14, y + 44, 211, 30)
        self.menu_button(layer_rect, self.layer.value, [(layer.value, partial(self.set_layer, layer)) for layer in Layer])
        orientation = self.field_orientation()
        if frame and frame.poses:
            choices = [("All anchors",partial(self.set_orientation,None))]
            choices += [(pose.label,partial(self.set_orientation,i)) for i,pose in enumerate(frame.poses)]
            self.menu_button((x+234,y+44,170,30),"All anchors" if orientation is None else frame.poses[orientation].label,choices)
        if frame and self.layer is not Layer.MAP:
            lx = x + w - 185
            FieldScale.from_frame(frame, self.layer,orientation).legend(c, (lx, y + 39, 150, 30))
            legend = "Relative to this draw"
            if frame.poses and self.layer is Layer.PROBABILITY:
                legend = ("Anchor sum" if orientation is None else "Pose") + (" · given size" if frame.decision.size_choices else " · global draw")
            elif frame.poses and self.layer is Layer.WEIGHT:
                legend = "Anchor weights summed" if orientation is None else "Relative pose weight"
            c.label(legend, lx, y + 18, MUTED, 13)
        actual = self.playback.actual_current
        if actual and actual.decision.size_choices:
            choices = [("Actual size",partial(self.inspect_size,None))]
            choices += [(f"{choice.size[0]}×{choice.size[1]} · {choice.probability:.1%}",
                         partial(self.inspect_size,choice.size)) for choice in actual.decision.size_choices
                        if choice.size != size_of(actual.decision.offering)]
            size_label = "Loading size…" if self.alternative_job else "Inspect size"
            if self.playback.alternative:
                sw,sh = size_of(frame.decision.offering) if frame else (1,1)
                size_label = f"Alt {sw}×{sh}"
            self.menu_button((x+14,y+110,150,24),size_label,choices)
        overlay_x = x + 14
        overlay_buttons: tuple[tuple[str,int], ...] = (("Lane", 62), ("Faces", 66), ("IDs", 51), ("Legal", 65), ("Selected", 83))
        overlay_buttons += (("Preview",78),("Seats",64),("Clearance",91))
        for name, length in overlay_buttons:
            if name == "Clearance" and overlay_x + length > x + w - 61:
                self.button((x + w - 150, y + 110, 96, 24),name,
                            partial(self.toggle_overlay,name),active=name in self.overlays)
                continue
            self.button((overlay_x, y + 82, length, 26), name,
                        partial(self.toggle_overlay, name), active=name in self.overlays)
            overlay_x += length + 6
        self.button((x + w - 55, y + 82, 41, 26), "Fit", self.fit)
        map_area = (int(x + 10), int(y + 136), int(w - 20), int(h - 186))
        c.fill(map_area, INSET)
        geometry = self.playback.geometry
        if geometry is not None:
            if self.view is None:
                self.view = Viewport(map_area, geometry.bounds)
                self.fit()
            else:
                self.view.rect = map_area
            probe = self.probe[2].anchors if self.probe and self.probe[0] == self.playback.position else frozenset()
            draw_floor(c, self.playback, self.view, self.layer, self.overlays, self.selected, self.hovered,orientation,probe)
        else:
            message = "Generating tower geometry…" if self.finished is None else "Generation stopped"
            c.label(message, x + w / 2, y + h / 2, MUTED, 20, center=True)
        legend_x = x + 14
        for kind, symbol in SYMBOLS.items():
            text = f"{symbol} {kind.value}"
            c.label(text, legend_x, y + h - 44, KIND_COLORS[kind], 14)
            legend_x += c.text_width(text, 14) + 12
        if frame:
            description = (f"{len(frame.sites)} legal poses · {frame.anchor_count} anchors" if frame.poses else
                           f"{frame.decision.candidate_count} legal sites  ·  outlined candidate = selected")
            if frame.poses and orientation is not None:
                description += f" · {frame.orientation_counts[orientation]} in this orientation"
            c.label(description,
                    x + (174 if actual and actual.decision.size_choices else 14), y + 113, MUTED, 13, max_width=max(0,w-320 if actual and actual.decision.size_choices else w-160))
            if self.layer is not Layer.MAP:
                for offset, color, label in ((0, ILLEGAL, "Rejected"), (100, ZERO, "Zero weight")):
                    c.fill((x+14+offset, y+h-22, 12, 12), color)
                    c.label(label, x+32+offset, y+h-25, MUTED, 13)
        c.label("A arrival   U up   + door   · passage", x+240, y+h-25, MUTED, 13, max_width=w-255)

    def set_layer(self, layer: Layer) -> None:
        self.layer = layer

    def field_orientation(self) -> int | None:
        frame = self.playback.current
        if frame is None or not frame.poses:
            return None
        if self.orientation is not None:
            return min(self.orientation,len(frame.poses)-1)
        if self.layer in FACTOR_LAYERS:
            return 0
        return None

    def fit_floor(self) -> None:
        if self.view is not None:
            self.view.fit()

    def fit(self) -> None:
        if self.view is not None:
            self.view.fit()
            geometry = self.playback.geometry
            if geometry and geometry.settings.room_id is not None:
                room = geometry.floor.analysis.rooms[geometry.settings.room_id]
                x,y,w,h = self.view.rect
                (x0,y0),(x1,y1) = room.bounds
                self.view.zoom = min(12.0,min(w/(x1-x0+5),h/(y1-y0+5))/self.view.cell)
                ox,oy = self.view.origin
                self.view.pan_x = x+w/2-ox-(x0+x1+1)*self.view.cell/2
                self.view.pan_y = y+h/2-oy-(y0+y1+1)*self.view.cell/2

    def draw_inventory_log(self, rect: Rect) -> None:
        c = self.canvas
        x,y,w,h = rect
        p = self.playback
        choice = p.inventory_current
        c.label("Inventory lottery",x+14,y+10,TEXT,22)
        c.label(f"Decision {p.position+1}",x+w-116,y+16,MUTED,14)
        rows = []
        if choice:
            rows = [(d.kind.value, d.probability, KIND_COLORS[ASSEMBLY_PRIMARY[d.kind] if isinstance(d.kind,AssemblyKind) else d.kind], d.exclusion)
                    for d in choice.demands]
            rows.append(("STOP",choice.stop_probability,GOLD,None))
            rows.sort(key=lambda row: -row[1])
        for i,(label,probability,color,exclusion) in enumerate(rows):
            yy = y+40+i*19
            c.label(label.title(),x+14,yy,color,13,max_width=112)
            c.fill((x+128,yy+3,(w-242)*probability,12),color)
            c.label(f"{probability:.1%}" if not exclusion else exclusion,x+w-108,yy,MUTED,13,max_width=104)
        detail_y = y+max(198,43+19*len(rows))
        if choice:
            message = choice.reason or (f"Selected {choice.selected.value}" if choice.selected else "")
            frame = p.actual_current
            if frame and frame.decision.selected:
                a,b = size_of(frame.decision.offering)
                message += f" {a}×{b} at {frame.decision.selected.site.position}"
            c.label(message,x+14,detail_y,ACCENT,15,max_width=w-28)
        self.detail_rect = (x+12,detail_y+22,w-24,y+h-detail_y-30)
        self.draw_detail(self.detail_rect)

    def detail_lines(self) -> list[tuple[str, bool]]:
        p = self.playback
        frame = p.current
        geometry = p.geometry
        point = self.selected if self.selected is not None else self.hovered
        if point is None and frame and frame.decision.selected:
            point = frame.decision.selected.site.position
        lines: list[tuple[str, bool]] = []
        factors: list[tuple[str, bool]] = []
        def add(value: str, heading: bool = False) -> None:
            lines.append((value, heading))
        if geometry:
            lottery = p.inventory_current
            realized = p.realized_activities()
            add("Intended / realized activity", True)
            if realized:
                for a, intended, measured in zip(ACTIVITIES, activity_vector(geometry.settings.activities), realized.scores):
                    add(f"{a.title()} {intended:g} / {measured:.2f}")
                add(f"Prep stations {realized.cooking_stations} · dining seats {realized.dining_seats}")
                add(f"Reading seats {realized.reading_seats} · writing seats {realized.writing_seats}")
                add(f"Sleeping places {realized.sleeping_places} · bathing facilities {realized.bathing_facilities}")
                add(f"Comfortable seats {realized.comfortable_seats} · storage {realized.storage_facilities}")
                add(f"Shared seats {realized.shared_seats} · usable {realized.ordinarily_usable}/{len(p.placements)}")
            if lottery:
                add(f"Occupied {lottery.occupied}")
                add(f"STOP weight {lottery.stop_weight:.3g} · kind q {lottery.quantile:.4f}")
                if lottery.reason:
                    add(f"Stopped: {lottery.reason}",True)
                if lottery.assembly:
                    info = lottery.assembly
                    add("Assembly members",True)
                    add(f"Seats requested {info.requested} · potential {info.potential} · achieved {info.achieved}")
                    add(f"Primary poses {info.primary_poses} · chair attempts {info.chair_attempts}")
                    add(f"Rejected chair candidates {info.rejected_chair_candidates}")
                    if info.shortfall:
                        add(info.shortfall)
                    for member in lottery.members:
                        add(f"{member.offering.kind.value} #{member.offering.id} at {member.site.position}")
                add("Offering demand: activity contributions",True)
                for demand in sorted(lottery.demands,key=lambda d:-d.probability):
                    add(f"{demand.kind.value}  {demand.probability:.1%} · {demand.exclusion or 'feasible'}")
                    add(f"  {' / '.join(f'{v:.2g}' for v in demand.contributions)} + {demand.induced:.2g} − {demand.satisfied:.2g}")
                    repeat = demand.repetition
                    add(f"  count {demand.count} × {repeat:g} · / {demand.divisor:g} → weight {demand.weight:.3g}")
        if frame:
            d = frame.decision
            add(f"Draw {p.position+1} · {d.draw.offering.kind.value} #{d.draw.offering.id}", True)
            add(f"{d.candidate_count} legal · total weight {d.total_weight:.5g} · q {d.draw.quantile:.4f}")
            if isinstance(d.selected,AssemblySite):
                add(f"Assembly seating factor {d.selected.seating_factor:.3f} · {d.selected.potential}/{d.selected.requested} potential/requested")
            if frame.poses:
                w,h = size_of(d.offering)
                add(f"{w}×{h} · {frame.anchor_count} distinct anchors")
                actual = p.actual_current
                if actual and actual.decision.size_choices:
                    nominal = size_of(actual.decision.draw.offering)
                    resolved = size_of(actual.decision.offering)
                    add(f"Nominal {nominal[0]}×{nominal[1]} · selected {resolved[0]}×{resolved[1]}",True)
                    add("Intrinsic size floor 0.05")
                    inspected = next((s for s in actual.decision.size_choices if s.size == size_of(d.offering)),None)
                    if inspected:
                        add(f"Size probability {inspected.probability:.1%} · prior {inspected.prior:.1%}")
                        add(f"Best {inspected.maximum:.3f} · top-three {inspected.suitability:.3f}")
                        add(f"Conditional expected {inspected.expected:.3f}")
                    selected = actual.decision.selected
                    if selected:
                        add(f"Realized suitability {selected.space.total_factor if selected.space else 1.0:.3f}")
                    if p.alternative:
                        add("Alternative size · conditional field",True)
                    factors.append(("Size options (prior → probability)",True))
                    for choice in actual.decision.size_choices:
                        factors.append((f"{choice.size[0]}×{choice.size[1]}: {choice.prior:.1%} → {choice.probability:.1%} · {choice.poses}/{choice.anchors} poses/anchors",False))
                        factors.append((f"  G {choice.suitability:.3f} · best {choice.maximum:.3f} · E {choice.expected:.3f}",False))
                if isinstance(d.draw.offering,SizedOffering) and d.draw.offering.size_quantile is not None:
                    add(f"Size draw q={d.draw.offering.size_quantile:.5f}")
                for pose,count in zip(frame.poses,frame.orientation_counts):
                    add(f"{pose.label}: {count} legal poses")
            if d.skip_reason:
                add("No permitted size has a legal pose" if len(d.size_choices)>1 and not any(s.poses for s in d.size_choices) else d.skip_reason)
        if self.probe and self.probe[0] == p.position:
            _,label,result = self.probe
            add(f"Feasibility probe: {label}",True)
            add(f"{result.poses} poses, {len(result.anchors)} anchors")
            for pose,count in zip(result.orientations,result.by_orientation):
                add(f"{pose.label}: {count} legal poses")
        if point is not None and geometry:
            room = next((r.id for r in geometry.floor.analysis.rooms.values() if point in r.tiles), None)
            add(f"Tile {point}   ·   Room {room if room is not None else '—'}", True)
            if room is not None:
                network = p.circulation_networks(room_id=room)[room]
                add(f"Ordinary endpoints {len(network.endpoints)-len(network.missing)}/{len(network.endpoints)} connected")
                if point in network.endpoints:
                    add("Architectural endpoint")
                if point in network.witness:
                    add("On illustrative route network")
                if point in network.reached:
                    add("Chair-free reachable in room")
                    if network.critical(point):
                        add("Occupying this tile would cut ordinary circulation",True)
                add("Original lane is a soft reference")
                if frame and frame.poses:
                    comparison = p.candidate_circulation(point,self.field_orientation())
                    if comparison:
                        before_net, after_net = comparison
                        if after_net.missing:
                            add(f"Candidate disconnects {', '.join(map(str, sorted(after_net.missing)))}",True)
                        elif before_net.witness != after_net.witness:
                            add(f"Candidate reroutes: {len(after_net.witness-before_net.witness)} new route tiles")
            for item in p.objects:
                if point in item.occupied:
                    add(f"Occupied: {item.offering.kind.value} #{item.offering.id}")
                    if (use := p.circulation_uses().get(item.offering.id)) is not None:
                        add(f"Ordinary interactions: {len(use.standing)} standing · {len(use.seated)} seated")
                        add(f"Critical standing positions: {len(use.critical)}" if room is not None and network.connected else "Ordinary conflicts undefined while endpoints disconnected")
                        if not use.available:
                            add("No ordinarily accessible interaction",True)
                    if item.pose:
                        add(f"{item.pose.label} · anchor {item.anchor}")
                        add(f"{len(item.occupied)} occupied tiles · {len(item.reachable)}/{len(item.interaction_positions)} reachable positions")
                        if item.offering.kind is Kind.WORKTABLE:
                            occupied = {tile: other.offering.kind for other in p.objects for tile in other.occupied}
                            chairs = sum(occupied.get(face) is Kind.CHAIR for face in item.reachable)
                            vacant = sum(face not in occupied for face in item.reachable)
                            add(f"Seating: {chairs} occupied · {vacant} available")
                            add("Required: any one reachable seat")
                        elif item.offering.kind is Kind.BOOKCASE:
                            occupied_positions = {tile for other in p.objects for tile in other.occupied}
                            add(f"Required full frontage · {sum(face not in occupied_positions for face in item.reachable)} clear positions")
                    else:
                        add(f"Working faces {', '.join(map(str, item.interaction_positions))}")
                elif point in item.interaction_positions:
                    add(f"Working face of {item.offering.kind.value} #{item.offering.id}")
            if frame:
                orientation = self.field_orientation()
                if frame.poses and orientation is None and self.selected is None and self.hovered is None and frame.decision.selected:
                    chosen = frame.decision.selected.site
                    orientation = frame.poses.index(chosen.pose) if isinstance(chosen,RectSite) else 0
                idx = frame.index_at(point,orientation)
                if frame.poses:
                    pose = frame.poses[frame.pose_index_at(point,orientation)]
                    add(f"Preview: {pose.label}",True)
                    add(f"Conditional anchor probability {frame.anchor_probability(point):.3%}")
                    anchor_choice = next((s for s in frame.decision.size_choices if s.size == size_of(frame.decision.offering)),None)
                    if anchor_choice:
                        add(f"Joint size and anchor probability {anchor_choice.probability * frame.anchor_probability(point):.3%}")
                if idx is None:
                    detail = p.inspect(point,orientation) if frame.poses else None
                    if isinstance(detail,RejectedPose):
                        add(REJECTION_TEXT[detail.reason])
                        if detail.point is not None:
                            add(f"Offending position {detail.point}")
                        if detail.furnishing is not None:
                            add(f"Furnishing #{detail.furnishing} loses access or conflicts")
                    else:
                        reason = frame.rejection_at(point,orientation)
                        if reason is not None:
                            add(REJECTION_TEXT[reason])
                else:
                    score = p.explain(point,orientation)
                    assert score is not None
                    if isinstance(score,AssemblySite):
                        add(f"Assembly seating ×{score.seating_factor:.3g} · {score.potential} potential / {score.requested} requested")
                    if isinstance(score.site,RectSite):
                        add(f"Legal · {len(score.site.available)} reachable positions of {len(score.site.interactions)}")
                        if score.site.pose.back:
                            matches = [item.offering.id for item in p.placements if aligned_ends(score.site,item.site)]
                            if matches:
                                add(f"Compatible shelving ends: {', '.join(map(str,matches))}")
                    else:
                        add(f"Legal · working face {score.site.working_face}")
                    ordinary_preview = p.candidate_circulation(point,orientation) if frame.poses else None
                    if ordinary_preview:
                        preview_use = p.candidate_use(score.site,ordinary_preview[1])
                        if preview_use:
                            add(f"Proposed ordinary use: {len(preview_use.standing)} standing · {len(preview_use.seated)} seated")
                            add(f"Critical standing positions {len(preview_use.critical)}" if ordinary_preview[1].connected else "Conflict undefined: ordinary endpoints disconnected")
                            if not preview_use.available:
                                add("No ordinarily accessible proposed interaction",True)
                    add(f"Weight {frame.values[idx, 3]:.6g}    ·    Probability {frame.values[idx, 4]:.3%}", True)
                    add(f"Architecture ×{score.architectural_weight:.4g} · Coarse ×{frame.values[idx, 1]:.4g}")
                    add(f"Spatial ×{frame.values[idx, 2]:.4g}")
                    if pose_choice := next((s for s in frame.decision.size_choices if s.size == size_of(frame.decision.offering)),None):
                        add(f"Joint size and pose probability {pose_choice.probability * frame.values[idx,4]:.3%}")
                    if score.space:
                        space = score.space
                        add(f"Clearance ×{space.clearance:.3g} · circulation ×{space.circulation:.3g}",True)
                        add(f"Combined ×{space.total_factor:.3g}")
                        add(f"Proposed clearance quality {space.quality:.3f}")
                        for identity,old_quality,new_quality in space.quality_changes:
                            add(f"  #{identity} clearance {old_quality:.3f} → {new_quality:.3f}")
                        add(f"Route conflict fraction {space.conflict:.3f} · shoulder lost {space.shoulder_loss:.3f}")
                        for identity,old_conflict,new_conflict in space.conflict_changes:
                            add(f"  #{identity} route conflict {old_conflict:.3f} → {new_conflict:.3f}")
                        if frame.decision.offering.kind is Kind.CHAIR:
                            lane = dict(score.architectural_factors)["outside through lane and approaches"]
                            add(f"Chair lane ×{lane:g} × circulation {space.circulation:.3g} = ×{lane*space.circulation:.3g}")
                    factors.append(("Architectural factors", True))
                    for name, factor in score.architectural_factors:
                        factors.append((f"  {name} ×{factor:.4g}", False))
                    factors.append(("Neighborhood influences", True))
                    for influence in score.influences:
                        source = influence.source.offering
                        factors.append((f"  {source.kind.value} #{source.id} ×{influence.factor:.4g} (p={influence.proximity:g})", False))
                        factors.append((f"  at {influence.source.site.position} · authored ×{influence.multiplier:g}", False))
                    factors.append(("Spatial influences", True))
                    for spatial in score.spatial_influences:
                        source = spatial.source.offering
                        factors.append((f"  {source.kind.value} #{source.id} ×{spatial.multiplier:g}", False))
                        factors.append((f"  {spatial.reason}", False))
        elif not frame:
            add("Hover a tile to inspect it. Click to pin.", True)
        return lines + factors

    def draw_detail(self, rect: Rect) -> None:
        c = self.canvas
        x, y, w, h = rect
        title = "Demand & tile inspector" if self.playback.inventory_history else "Tile inspector"
        c.label(title + (" · pinned" if self.selected is not None else ""), x+2, y, TEXT, 18)
        if self.selected is not None:
            self.button((x+w-62, y, 62, 23), "Unpin", self.unpin)
        lines = self.detail_lines()
        # Wrap at the actual available pixel width, for narrow windows and long reasons.
        wrapped: list[tuple[str, bool]] = []
        for value, heading in lines:
            line = ""
            for word in value.split():
                proposal = f"{line} {word}".strip()
                if line and c.text_width(proposal, 15) > w - 8:
                    wrapped.append((line, heading))
                    line = word
                else:
                    line = proposal
            wrapped.append((line, heading))
        visible = max(1, int((h-30)//22))
        self.detail_offset = max(0, min(self.detail_offset, max(0, len(wrapped)-visible)))
        for i, (line, heading) in enumerate(wrapped[self.detail_offset:self.detail_offset+visible]):
            c.label(line, x+3, y+30+i*22, ACCENT if heading else TEXT, 15, max_width=w-8)
        if len(wrapped) > visible:
            c.fill((x+w-3, y+30, 3, max(1,h-32)), BORDER)
            size = (h-32)*visible/len(wrapped)
            c.fill((x+w-3, y+30+(h-32-size)*self.detail_offset/max(1,len(wrapped)-visible), 3, size), ACCENT)

    def unpin(self) -> None:
        self.selected = None
        self.detail_offset = 0

    def draw_playback(self, width: int, height: int) -> None:
        c = self.canvas
        y = height - 59
        for x, label, action in (
            (20, "|◀", lambda: self.seek(0)), (66, "◀", lambda: self.seek(self.playback.position-1)),
            (112, "Ⅱ" if self.playback.playing else "▶", self.toggle_play),
            (158, "▶|", lambda: self.seek(self.playback.position+1)),
            (204, "▶▶", lambda: self.seek(len(self.playback.history))),
        ):
            self.button((x,y,40,38), label, action, active=x == 112)
        self.menu_button((width-96,y,76,38), f"{self.speed:g}×",
                         [(f"{speed:g}×", partial(setattr, self, "speed", speed)) for speed in (.25,.5,1,2,4,8)])
        total = len(self.playback.history)
        current = self.playback.position
        generated = len(self.playback.history)
        count_label = f"{current}/{total} committed"
        count_width = c.text_width(f"{total}/{total} committed", 15)
        self.timeline = (263, y+7, width-263-96-count_width-28, 26)
        x, ty, w, h = self.timeline
        c.fill((x,ty+11,w,5), BORDER)
        if total:
            c.fill((x,ty+11,w*generated/total,5), (72,103,119))
            c.fill((x,ty+11,w*current/total,5), ACCENT)
            c.fill((x+w*current/total-5,ty+6,10,15), ACCENT)
        c.label(count_label, x+w+12, y+9, TEXT, 15)
        c.label("Playback", x, y-12, MUTED, 13)
        c.label("Generated", x+w-c.text_width("Generated", 13), y-12, MUTED, 13)

    def scrub(self, x: float) -> None:
        if self.playback.geometry is None:
            return
        left, _, w, _ = self.timeline
        ratio = max(0.0, min(1.0, (x-left)/w))
        self.seek(round(ratio * len(self.playback.history)))

    def draw_menu(self, width: int, height: int) -> None:
        if self.menu is None:
            return
        c = self.canvas
        rect, choices = self.menu
        x,y,w,h = rect
        menu_w = min(width - 8, max(w, max(c.text_width(value,16) for value,_ in choices)+24))
        x = min(x, width-menu_w-4)
        menu_h = 30*len(choices)
        y = y+h+3 if y+h+3+menu_h <= height else max(4,y-menu_h-3)
        c.fill((x,y,menu_w,menu_h), INSET)
        c.outline((x,y,menu_w,menu_h), BORDER)
        for i,(label,action) in enumerate(choices):
            row = (x+1,y+i*30+1,menu_w-2,29)
            if contains(row,self.pointer):
                c.fill(row,(43,67,81))
            c.label(label,x+10,y+i*30+4,TEXT,16)
            self.buttons.append(Button(row, action))

    def pixels(self, x: float, y: float) -> Point:
        w,h = self.window.size
        rw,rh = self.canvas.renderer.output_size
        return x*rw/max(1,w), y*rh/max(1,h)

    def event(self, event: events.Event) -> bool:
        if isinstance(event, events.Quit) or (isinstance(event, events.WindowEvent) and event.type == "WindowClose"):
            return False
        if isinstance(event, events.TextInput) and self.focus:
            self.text_input(event.text)
        elif isinstance(event, events.KeyDown):
            self.key(event.sym)
        elif isinstance(event, events.MouseMotion):
            self.pointer = self.pixels(*event.position)
            if self.pan_from is not None and self.view is not None:
                self.view.pan_x += self.pointer[0]-self.pan_from[0]
                self.view.pan_y += self.pointer[1]-self.pan_from[1]
                self.pan_from = self.pointer
            elif self.scrubbing:
                self.scrub(self.pointer[0])
            if self.view is not None:
                hover = self.view.pick(*self.pointer)
                if hover != self.hovered and self.selected is None:
                    self.detail_offset = 0
                self.hovered = hover
        elif isinstance(event, events.MouseButtonDown):
            self.pointer = self.pixels(*event.position)
            if event.button in (events.MouseButton.RIGHT, events.MouseButton.MIDDLE):
                if self.view and contains(self.view.rect,self.pointer):
                    self.pan_from = self.pointer
            elif event.button == events.MouseButton.LEFT:
                self.click(self.pointer)
        elif isinstance(event, events.MouseButtonUp):
            self.pan_from = None
            self.scrubbing = False
        elif isinstance(event, events.MouseWheel):
            self.pointer = self.pixels(*event.position)
            scroll = -event.y if event.flipped else event.y
            if self.view and contains(self.view.rect,self.pointer):
                self.view.zoom_at(*self.pointer,1.18**scroll)
            elif contains(self.detail_rect,self.pointer):
                self.detail_offset -= scroll*3
        return True

    def click(self, point: Point) -> None:
        self.stop_focus()
        if self.menu:
            _, choices = self.menu
            for button in reversed(self.buttons[-len(choices):]):
                if contains(button.rect,point):
                    self.menu = None
                    button.action()
                    return
            self.menu = None
            return
        for button in reversed(self.buttons):
            if contains(button.rect,point):
                button.action()
                return
        if contains(self.timeline,point):
            self.scrubbing = True
            self.scrub(point[0])
        elif self.view:
            self.selected = self.view.pick(*point)
            self.detail_offset = 0

    def text_input(self, text: str) -> None:
        if self.focus == "seed":
            value = "".join(ch for ch in text if ch.isascii() and ch.isdigit())
            self.seed_text = (("" if self.replace_text else self.seed_text) + value)[:10]
        elif self.focus in self.inventory_text:
            value = "".join(ch for ch in text if ch.isascii() and (ch.isdigit() or ch == "."))
            self.inventory_text[self.focus] = (("" if self.replace_text else self.inventory_text[self.focus]) + value)[:12]
        self.replace_text = False
        self.dirty = True

    def key(self, key: events.KeySym) -> None:
        if self.focus:
            if key == events.KeySym.BACKSPACE or key == events.KeySym.DELETE:
                value = self.seed_text if self.focus == "seed" else self.inventory_text.get(self.focus,"")
                value = "" if self.replace_text or key == events.KeySym.DELETE else value[:-1]
                if self.focus == "seed":
                    self.seed_text = value
                elif self.focus in self.inventory_text:
                    self.inventory_text[self.focus] = value
                self.replace_text = False
                self.dirty = True
            elif key == events.KeySym.RETURN:
                self.regenerate()
            elif key == events.KeySym.ESCAPE:
                self.stop_focus()
            return
        if key == events.KeySym.SPACE:
            self.toggle_play()
        elif key == events.KeySym.LEFT:
            self.seek(self.playback.position-1)
        elif key == events.KeySym.RIGHT:
            self.seek(self.playback.position+1)
        elif key == events.KeySym.HOME:
            self.seek(0)
        elif key == events.KeySym.END:
            self.seek(len(self.playback.history))
        elif key == events.KeySym.F:
            self.fit()
        elif key == events.KeySym.R:
            self.regenerate()
        elif key == events.KeySym.ESCAPE:
            self.menu = None
            self.unpin()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=parse_seed, default=42)
    parser.add_argument("--floor", type=int, choices=range(1,TOWER_STORIES+1), default=9)
    parser.add_argument("--scenario", choices=SCENARIOS)
    parser.add_argument("--room", type=int, help="room ID (defaults to the first room)")
    parser.add_argument("--screenshot", type=Path, help="capture and exit after generation")
    parser.add_argument("--decision", type=int, default=8, help="one-based acquisition for screenshot")
    parser.add_argument("--inventory-seed", type=parse_seed, default=11)
    parser.add_argument("--activities", type=float, nargs="+", metavar="INTENSITY", default=(1,0,0,0),
                        help="Four or eight intensities in cooking, eating, reading, writing, sleeping, bathing, lounging, storage order")
    parser.add_argument("--planned", action="store_true", help="Inspect the production activity plan and room seed")
    parser.add_argument("--spaciousness", type=float, default=1.)
    args = parser.parse_args()
    settings = Settings(seed=args.seed, floor=args.floor, scenario=args.scenario, room_id=args.room,
                        activities=tuple(args.activities), inventory_seed=args.inventory_seed,
                        spaciousness=args.spaciousness, planned=args.planned and not args.scenario)
    try:
        settings.inventory_settings
    except ValueError as exc:
        parser.error(str(exc))
    window = new_window(1200, 800, title="Tower Lab", flags=lib.SDL_WINDOW_RESIZABLE)
    window.min_size = (1010, 680)
    renderer = new_renderer(window, vsync=True)
    app = Lab(window, Canvas(renderer), settings)
    running = True
    redraw = True
    try:
        while running:
            for event in events.get():
                redraw = True
                if not app.event(event):
                    running = False
            redraw = app.tick() or redraw
            if args.screenshot and app.finished:
                if app.finished.error:
                    raise RuntimeError(app.finished.error)
                app.seek(args.decision-1)
                app.draw(present=False)
                Image.fromarray(renderer.read_pixels(format="RGB")).save(args.screenshot)
                break
            if redraw:
                app.draw()
                redraw = False
            sleep(.015)
    finally:
        app.shutdown()


if __name__ == "__main__":
    main()
