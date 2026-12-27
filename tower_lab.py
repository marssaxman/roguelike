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
from furnishing.assemblies import ASSEMBLY_PRIMARY, AssemblyKind
from furnishing.model import Kind, Rejection
from furnishing.geometry import RectSite, RejectedPose, size_of, sizes_for, occupied_tiles
from tower_lab_scenarios import SCENARIOS
from generation_seeds import choose_seed, parse_seed
from maze.basemap import Position
from maze.create import TOWER_STORIES
from tower_lab_model import Feasibility, GenerationFinished, Layer, Playback, Settings, Viewport
from tower_lab_view import (
    ACCENT, BG, BORDER, GOLD, ILLEGAL, INSET, KIND_COLORS, MUTED, PANEL, TEXT, ZERO,
    Canvas, Point, Rect, SYMBOLS, contains, draw_floor,
)
from tower_lab_worker import GenerationJob


@dataclass(frozen=True)
class Button:
    rect: Rect
    action: Callable[[], None]


REJECTION_TEXT = {
    Rejection.OUTSIDE_ROOM: "Outside interior furnishing tiles",
    Rejection.OCCUPIED: "Occupied by an existing furnishing",
    Rejection.LANDING: "Reserved landing",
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
        self.layer = Layer.MAP
        self.overlays = {"Selected", "Endpoints", "Routes"}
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

    def run_probe(self, kind: Kind, size: tuple[int,int]) -> None:
        self.playback.playing = False
        self.probe = (self.playback.position, f"{kind.value} {size[0]}×{size[1]}", self.playback.feasibility(kind,size))
        self.detail_offset = 0

    def regenerate(self) -> None:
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
        self.probe = None
        self.detail_offset = 0
        self.dirty = False
        self.error = ""

    def randomize(self) -> None:
        self.seed_text = str(choose_seed(None))
        self.regenerate()

    def cancel(self) -> None:
        if self.job is not None:
            self.job.cancelled.set()
        self.playback.playing = False

    def shutdown(self) -> None:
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
        if self.playback.playing and monotonic() - self.last_step >= .65 / self.speed:
            if self.playback.position < self.playback.steps:
                self.playback.step(1)
                self.last_step = monotonic()
                self.detail_offset = 0
            elif self.finished is not None:
                self.playback.playing = False
        current = (id(self.playback.geometry), len(self.playback.history), len(self.playback.inventory_history), self.playback.position,
                   self.playback.playing, self.finished)
        return current != previous

    def seek(self, index: int) -> None:
        self.playback.playing = False
        self.playback.seek(index)
        self.probe=None
        self.detail_offset = 0

    def toggle_play(self) -> None:
        if self.playback.position == self.playback.steps and self.finished:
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
        x,y,w,h = rect
        choice = self.playback.current
        title = (f"{choice.selected.value.title()} · acquisition {self.playback.position+1}"
                 if choice and choice.selected else
                 f"Finished room · {len(self.playback.placements)} placed"
                 if self.playback.final is not None and self.playback.position == self.playback.steps else
                 f"Floor plan · {len(self.playback.placements)} placed")
        c.label(title,x+14,y+10,TEXT,22)
        self.menu_button((x+14,y+44,220,30),self.layer.value,
                         [(layer.value,partial(setattr,self,"layer",layer)) for layer in Layer])
        self.button((x+w-55,y+44,41,30),"Fit",self.fit)
        overlay_x=x+14
        for name,length in (("Lane",62),("Faces",62),("IDs",51),("Selected",83),("Seats",64)):
            self.button((overlay_x,y+82,length,26),name,partial(self.toggle_overlay,name),active=name in self.overlays)
            overlay_x+=length+6
        geometry=self.playback.geometry
        probe=self.probe[2] if self.probe and self.probe[0]==self.playback.position else None
        if geometry and probe is None and choice and self.layer is not Layer.MAP:
            primary=choice.members[0].offering
            self.probe=(self.playback.position,primary.kind.value,self.playback.feasibility(primary.kind,size_of(primary)))
            probe=self.probe[2]
        if probe:
            c.label(f"Fresh prefix · {probe.poses} legal poses · {len(probe.anchors)} anchors",x+14,y+113,MUTED,13,max_width=w-28)
        map_area=(int(x+10),int(y+136),int(w-20),int(h-186))
        c.fill(map_area,INSET)
        if geometry:
            if self.view is None:
                self.view=Viewport(map_area,geometry.bounds)
                self.fit()
            else:
                self.view.rect=map_area
            draw_floor(c,self.playback,self.view,self.layer,self.overlays,self.selected,self.hovered,probe)
        else:
            c.label("Generating tower geometry…",x+w/2,y+h/2,MUTED,20,center=True)
        legend="  ".join(f"{symbol} {kind.value}" for kind,symbol in SYMBOLS.items())
        c.label(legend,x+14,y+h-44,MUTED,12,max_width=w-28)
        c.label("A arrival · U upward stair · + door · · passage",x+14,y+h-25,MUTED,13,max_width=w-28)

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
            if choice.members:
                item = choice.members[0]
                a,b = size_of(item.offering)
                message += f" {a}×{b} at {item.site.position}"
            c.label(message,x+14,detail_y,ACCENT,15,max_width=w-28)
        self.detail_rect = (x+12,detail_y+22,w-24,y+h-detail_y-30)
        self.draw_detail(self.detail_rect)

    def detail_lines(self) -> list[tuple[str,bool]]:
        p=self.playback
        lines: list[tuple[str,bool]]=[]
        def add(value: str, heading: bool=False) -> None:
            lines.append((value,heading))
        geometry=p.geometry
        if geometry:
            realized=p.realized_activities()
            if realized:
                add("Intended / realized activity",True)
                for name,value,score,capacity in zip(ACTIVITIES,activity_vector(geometry.settings.activities),realized.scores,realized.capacities):
                    add(f"{name.title()} {value:.3g} / {score:.2f} · capacity {capacity}")
            rid=geometry.settings.room_id
            if rid is not None:
                network=p.circulation_networks()[rid]
                add(f"Bare floor reachable {len(network.reached)}/{len(network.clear)}")
        choice=p.inventory_current
        if choice:
            if choice.selected is None:
                add(f"Stopped: {choice.reason}",True)
            else:
                add(f"Acquisition {choice.index+1}: {choice.selected.value}",True)
                if len(choice.members)>1:
                    add("Assembly members",True)
                for member in choice.members:
                    site=member.site
                    add(f"{member.offering.kind.value} #{member.offering.id} {size_of(member.offering)} at {site.position}")
            add(f"Initial STOP {choice.stop_probability:.1%} · weight {choice.stop_weight:.3g}")
            if choice.failed_offerings:
                add("Exhausted: "+", ".join(k.value for k in choice.failed_offerings))
            add("Initial offering lottery",True)
            for demand in sorted(choice.demands,key=lambda d:-d.probability):
                add(f"{demand.kind.value} {demand.probability:.1%} · weight {demand.weight:.3g}")
        if self.probe and self.probe[0]==p.position:
            _,label,result=self.probe
            add(f"Fresh catalogue: {label}",True)
            add(f"{result.poses} exact legal poses · {len(result.anchors)} anchors")
            for pose,count in zip(result.orientations,result.by_orientation):
                add(f"{pose.label}: {count}")
        point=self.selected if self.selected is not None else self.hovered
        if point is not None and geometry:
            add(f"Tile {point}",True)
            for item in p.placements:
                if point in occupied_tiles(item.site):
                    add(f"{item.offering.kind.value} #{item.offering.id}")
                    add(f"Working face {item.site.working_face}")
                    use=p.circulation_uses().get(item.offering.id)
                    if use:add(f"{len(use.standing)} standing · {len(use.seated)} seated opportunities")
            proposal=p.inspect(point)
            if isinstance(proposal,RejectedPose):
                add(REJECTION_TEXT[proposal.reason])
            elif proposal is not None:
                add(f"Next primary: legal at {point}")
        return lines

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
            (204, "▶▶", lambda: self.seek(self.playback.steps)),
        ):
            self.button((x,y,40,38), label, action, active=x == 112)
        self.menu_button((width-96,y,76,38), f"{self.speed:g}×",
                         [(f"{speed:g}×", partial(setattr, self, "speed", speed)) for speed in (.25,.5,1,2,4,8)])
        total = self.playback.steps
        current = self.playback.position
        generated = self.playback.steps
        count_label = f"{current}/{total} steps"
        count_width = c.text_width(f"{total}/{total} steps", 15)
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
        self.seek(round(ratio * self.playback.steps))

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
            self.seek(self.playback.steps)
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
