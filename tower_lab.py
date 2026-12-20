#!/usr/bin/env python3
"""Interactive desktop debugger for the furnishing experiments."""

import argparse
import json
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

from furnishing_activities import ACTIVITIES
from furnishing_inventory import INVENTORY_CONDITIONS, InventorySettings, OfferingDemand, OfferingDecision
from furnishing_assemblies import ASSEMBLY_PRIMARY, AssemblyKind, AssemblySite
from furnishing_experiment import Condition, Kind, Layout, Rejection, SYMBOLS
from furnishing_geometry import RectSite, RejectedPose, SizedOffering, aligned_ends, area_of, size_of, sizes_for
from furnishing_rectangle_observations import summarize_rectangles
from furnishing_scenarios import SCENARIOS
from generation_seeds import choose_seed, parse_seed
from maze.basemap import Position
from maze.create import TOWER_STORIES
from tower_lab_model import FACTOR_LAYERS, Feasibility, GenerationFinished, Layer, Playback, Settings, Viewport
from tower_lab_view import (
    ACCENT, BG, BORDER, GOLD, ILLEGAL, INSET, KIND_COLORS, MUTED, PANEL, TEXT, ZERO,
    Canvas, FieldScale, Point, Rect, contains, draw_floor,
)
from tower_lab_worker import AlternativeJob, GenerationJob


@dataclass(frozen=True)
class Button:
    rect: Rect
    action: Callable[[], None]


CONDITIONS = {"Architecture": Condition.ARCHITECTURE, "Coarse affinity": Condition.AFFINITY,
              "Spatial affinity": Condition.SPATIAL}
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
    Rejection.FIXED_LANE: "Would occupy the strictly protected lane",
    Rejection.BLOCKS_CIRCULATION: "Would disconnect ordinary circulation endpoints",
    Rejection.INVALID_CIRCULATION_PREFIX: "Starting room already violates circulation requirements",
    Rejection.NO_ASSEMBLY_SEAT: "No reachable legal new assembly seat",
}


class Lab:
    def __init__(self, window: Window, canvas: Canvas, settings: Settings) -> None:
        self.window = window
        self.canvas = canvas
        if settings.mode == "inventory":
            settings = replace(settings.recommended(), mode="inventory")
        elif settings.scenario:
            settings = replace(settings,mode="prescribed")
            if settings.scenario == "B-19-room10":
                settings = replace(settings,seed=42,floor=1,room_id=10,density=None)
        elif settings.mode == "legacy" and (settings.rules.enabled or settings.size_policy != "original" or settings.ordinary_policy != "existing"):
            settings = replace(settings,mode="variable" if settings.density is not None else "prescribed")
        self.settings = settings
        self.seed_text = str(settings.seed)
        self.density_text = f"{100 * (settings.density if settings.density is not None else .10):g}"
        self.use_density = settings.density is not None
        self.inventory_text = {"inventory_seed": str(settings.inventory_seed),
                               "room": str(settings.room_id or 1),
                               "budget": f"{100*(settings.density if settings.density is not None else .15):g}",
                               "spaciousness": f"{settings.spaciousness:g}",
                               **{a: f"{v:g}" for a,v in zip(ACTIVITIES, settings.activities)}}
        self.playback = Playback()
        self.job: GenerationJob | None = None
        self.finished: GenerationFinished | None = None
        self.revealed = settings.blind_label is None
        self.layer = Layer.PROBABILITY if self.revealed else Layer.MAP
        self.overlays = {"Selected"}
        self.orientation: int | None = None
        self.alternative_job: AlternativeJob | None = None
        self.probe: tuple[int, str, Feasibility] | None = None
        if settings.mode != "legacy" or settings.scenario:
            self.overlays.add("Preview")
        if settings.ordinary_policy != "existing" and self.revealed:
            self.overlays.update(("Endpoints","Routes"))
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
        self.log_offset = 0
        self.log_follow = True
        self.detail_offset = 0
        self.buttons: list[Button] = []
        self.menu: tuple[Rect, Sequence[tuple[str, Callable[[], None]]]] | None = None
        self.timeline: Rect = (0, 0, 1, 1)
        self.log_rect: Rect = (0, 0, 1, 1)
        self.detail_rect: Rect = (0, 0, 1, 1)
        self.log_rows = 1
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

    def update_setting(self, *, floor: int | None = None, condition: Condition | None = None,
                       order: str | None = None) -> None:
        self.settings = replace(self.settings, floor=self.settings.floor if floor is None else floor,
                                condition=self.settings.condition if condition is None else condition,
                                order=self.settings.order if order is None else order)
        self.dirty = True

    def set_inventory(self, density: bool) -> None:
        self.use_density = density
        if density and self.settings.mode == "prescribed":
            self.settings = replace(self.settings,mode="variable",scenario=None)
        if not density and self.settings.order == "shuffled" and self.settings.mode == "legacy":
            self.settings = replace(self.settings, order="standard")
        self.dirty = True

    def set_mode(self, mode: str) -> None:
        order = self.settings.order
        if mode == "legacy" and (order == "largest" or order == "shuffled" and not self.use_density):
            order = "standard"
        self.settings = replace(self.settings,mode=mode,scenario=None,order=order)
        if mode == "inventory":
            self.settings = replace(self.settings.recommended(), mode="inventory", room_id=None)
            self.overlays.update(("Endpoints","Routes"))
        if mode == "legacy":
            self.settings = replace(self.settings,clearance=False,circulation=False,openness=False,size_policy="original",ordinary_policy="existing",lane_reference=True,use_conflicts=False,intrinsic_size_floor=.25)
        if mode == "prescribed":
            self.use_density = False
        self.dirty = True

    def set_scenario(self, name: str | None) -> None:
        mode = self.settings.mode if self.settings.mode == "inventory" else "prescribed" if name else self.settings.mode
        self.settings = replace(self.settings,scenario=name,room_id=None,mode=mode)
        self.inventory_text["room"] = "1"
        if name:
            self.use_density = False
        if name == "B-19-room10":
            self.settings = replace(self.settings,seed=42,floor=1,room_id=10)
            self.seed_text = "42"
        self.dirty = True

    def toggle_rule(self, rule: str) -> None:
        if rule == "edges":
            self.settings = replace(self.settings,table_edges=not self.settings.table_edges)
        elif rule == "alignment":
            self.settings = replace(self.settings,alignment=not self.settings.alignment)
        elif rule == "clearance":
            self.settings = replace(self.settings,clearance=not self.settings.clearance)
        elif rule == "circulation":
            self.settings = replace(self.settings,circulation=not self.settings.circulation)
        elif rule == "openness":
            self.settings = replace(self.settings,openness=not self.settings.openness)
        elif rule == "lane_reference":
            self.settings = replace(self.settings,lane_reference=not self.settings.lane_reference)
        elif rule == "use_conflicts":
            self.settings = replace(self.settings,use_conflicts=not self.settings.use_conflicts)
        self.dirty = True

    def set_ordinary_policy(self, policy: str) -> None:
        self.settings = replace(self.settings,ordinary_policy=policy,
                                lane_reference=self.settings.lane_reference if policy == "adaptive" else True,
                                use_conflicts=self.settings.use_conflicts if policy != "existing" else False)
        if self.settings.mode == "legacy" and policy != "existing":
            self.settings = replace(self.settings,mode="variable" if self.use_density else "prescribed")
        self.dirty = True

    def apply_recommended(self) -> None:
        self.settings = self.settings.recommended()
        self.dirty = True
        self.overlays.update(("Endpoints","Routes"))

    def set_intrinsic_size_floor(self, floor: float) -> None:
        self.settings = replace(self.settings,intrinsic_size_floor=floor)
        self.dirty = True

    def set_size_policy(self, policy: str) -> None:
        self.settings = replace(self.settings, size_policy=policy,
                                mode="variable" if policy != "original" and not self.settings.scenario else self.settings.mode)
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
        self.probe = (self.playback.position, f"{kind.value} {size[0]}×{size[1]}", self.playback.feasibility(kind,size))
        self.detail_offset = 0

    def reveal_case(self) -> None:
        self.revealed = True
        self.layer = Layer.PROBABILITY
        if self.settings.ordinary_policy != "existing":
            self.overlays.update(("Endpoints","Routes"))
        self.detail_offset = 0

    def regenerate(self) -> None:
        self.cancel_alternative()
        self.stop_focus()
        try:
            seed = parse_seed(self.seed_text)
            density = None
            if self.settings.mode == "inventory":
                v = self.inventory_text
                activities = (float(v["cooking"]), float(v["eating"]), float(v["reading"]), float(v["writing"]))
                spec = InventorySettings(activities, parse_seed(v["inventory_seed"]), self.settings.inventory_condition,
                                         float(v["budget"])/100, float(v["spaciousness"]))
                density = spec.density
                self.settings = replace(self.settings, activities=activities, inventory_seed=spec.seed,
                                        spaciousness=spec.spaciousness, room_id=int(v["room"]))
            elif self.use_density:
                density = float(self.density_text) / 100
            if density is not None and not 0 <= density <= 1:
                raise ValueError("Density must be between 0 and 100%.")
        except (ValueError, argparse.ArgumentTypeError) as exc:
            self.error = str(exc)
            return
        if self.job is not None:
            self.job.dispose()
        self.settings = replace(self.settings, seed=seed, density=density)
        if self.settings.scenario == "B-19-room10":
            self.settings = replace(self.settings,seed=42,floor=1,room_id=10,density=None)
            self.seed_text = "42"
            self.use_density = False
        self.playback = Playback()
        self.job = GenerationJob(self.settings)
        self.finished = None
        self.view = None
        self.selected = self.hovered = None
        self.orientation = None
        self.probe = None
        if self.settings.mode != "legacy" or self.settings.scenario:
            self.overlays.add("Preview")
        self.log_offset = self.detail_offset = 0
        self.log_follow = True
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
            if not self.revealed:
                self.playback.seek(len(self.playback.history))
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
        self.log_follow = True
        self.detail_offset = 0

    def toggle_play(self) -> None:
        if self.playback.position == len(self.playback.history) and self.finished:
            self.playback.seek(0)
        self.playback.playing = not self.playback.playing
        self.last_step = monotonic()
        self.log_follow = True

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
        c.label("Furnishing experiment", 180, 20, ACCENT, 16)
        geometry = self.playback.geometry
        total = geometry.total if geometry else 0
        count = len(self.playback.history)
        if self.settings.mode == "inventory":
            total = count
        cancelling = self.job is not None and self.job.cancelled.is_set() and self.finished is None
        status = (f"Cancelling {count}/{total}" if cancelling else
                  f"Generating {count}/{total}" if self.finished is None else
                  "Generation failed" if self.finished.error else
                  f"Cancelled · {count}/{total}" if self.finished.cancelled else
                  f"Generated {count}/{total} · {self.finished.seconds:.2f}s")
        if self.settings.mode == "inventory" and self.finished is None:
            status = f"{'Cancelling' if cancelling else 'Generating'} · {count} placed"
        if not self.revealed and self.finished is not None and not self.finished.error and not self.finished.cancelled:
            status = "Ready for review"
        c.label(status, width - c.text_width(status, 16) - 20, 20, GOLD if self.finished is None else MUTED, 16)
        if not self.revealed:
            label = f"Blind case {self.settings.blind_label}   ·   seed {self.settings.seed}, floor {self.settings.floor}"
            if self.settings.scenario:
                label += f"   ·   {self.settings.scenario}"
            c.label(label,20,58,TEXT,18,max_width=width-280)
            self.button((width-230,52,100,34),"Reveal",self.reveal_case,active=True)
            self.button((width-122,52,102,34),"Cancel",self.cancel,enabled=self.finished is None)
            c.label("Inspect the arrangement before revealing its generation settings and decisions.",20,97,MUTED,14)
            return
        if self.settings.mode == "inventory":
            self.inventory_controls(width)
            return
        x, y, h = 20, 64, 32
        def field(label: str, w: int) -> Rect:
            nonlocal x
            c.label(label, x, y - 22, MUTED, 14)
            rect = (x, y, w, h)
            x += w + 9
            return rect
        self.entry(field("Tower seed", 126), self.seed_text, "seed")
        self.button((x, y, 39, h), "↻", self.randomize)
        x += 48
        self.menu_button(field("Floor", 75), f"{self.settings.floor} / {TOWER_STORIES}",
                         [(str(i), partial(self.update_setting, floor=i)) for i in range(1, TOWER_STORIES)])
        condition_label = next(name for name, value in CONDITIONS.items() if value == self.settings.condition)
        self.menu_button(field("Condition", 156), condition_label,
                         [(name, partial(self.update_setting, condition=value)) for name, value in CONDITIONS.items()])
        self.menu_button(field("Inventory", 119), "Fixture" if self.settings.scenario else "Density" if self.use_density else "Fixed · 11",
                         [("Fixed · 11", lambda: self.set_inventory(False)), ("Density", lambda: self.set_inventory(True))])
        self.entry(field("Density %", 74), self.density_text, "density", enabled=self.use_density)
        orders = (("standard", "reverse", "shuffled", "largest") if self.settings.mode != "legacy" else
                  ("standard", "reverse", "shuffled") if self.use_density else ("standard", "reverse"))
        self.menu_button(field("Offering order", 112), self.settings.order.title(),
                         [(order.title(), partial(self.update_setting, order=order)) for order in orders])
        self.button((x, y, 110, h), "Regenerate", self.regenerate, active=self.dirty)
        x += 119
        self.button((x, y, 79, h), "Cancel", self.cancel, enabled=(self.finished is None and not cancelling) or self.alternative_job is not None)
        self.menu_button((20,102,154,25),self.settings.mode.title(),
                         [("Recommended local",self.apply_recommended)]+
                         [(mode.title(),partial(self.set_mode,mode)) for mode in ("legacy","unit","prescribed","variable","inventory")])
        probe_text = ""
        if self.settings.mode != "legacy":
            self.menu_button((182,102,170,25),self.settings.scenario or "Tower floor",
                             [("Tower floor",partial(self.set_scenario,None))]+[(name,partial(self.set_scenario,name)) for name in SCENARIOS])
            self.menu_button((360,102,140,25), "Probe size", [("Clear probe",lambda:setattr(self,"probe",None))]+[(f"{kind.value} {w}×{h}",partial(self.run_probe,kind,(w,h)))
                             for kind in (Kind.WORKTABLE,Kind.BOOKCASE) for w,h in sizes_for(kind, extended=True)])
            self.button((508,102,126,25),"Table edges",partial(self.toggle_rule,"edges"),active=self.settings.table_edges)
            self.button((642,102,120,25),"Alignment",partial(self.toggle_rule,"alignment"),active=self.settings.alignment)
            self.button((770,102,100,25),"Clearance",partial(self.toggle_rule,"clearance"),active=self.settings.clearance)
            self.button((876,102,105,25),"Circulation",partial(self.toggle_rule,"circulation"),active=self.settings.circulation)
            self.button((20,133,110,25),"Openness",partial(self.toggle_rule,"openness"),active=self.settings.openness)
            self.menu_button((136,133,180,25), "Size: " + self.settings.size_policy,
                             [(policy.title(),partial(self.set_size_policy,policy)) for policy in
                              ("original","independent","feasible","geometry")])
            self.menu_button((324,133,174,25),"Route: " + self.settings.ordinary_policy,
                             [(policy.title(),partial(self.set_ordinary_policy,policy)) for policy in
                              ("existing","strict","adaptive")])
            self.button((504,133,137,25),"Lane reference",partial(self.toggle_rule,"lane_reference"),
                        active=self.settings.lane_reference,enabled=self.settings.ordinary_policy=="adaptive")
            self.button((647,133,105,25),"In-use",partial(self.toggle_rule,"use_conflicts"),
                        active=self.settings.use_conflicts,enabled=self.settings.ordinary_policy!="existing")
            self.ordinary_menu((758,133,222,25))
            self.button((20,164,142,23),"Recommended",self.apply_recommended,
                        active=self.settings == self.settings.recommended())
            self.menu_button((168,164,148,23),f"Size floor {self.settings.intrinsic_size_floor:g}",
                             [(f"{floor:.2f}",partial(self.set_intrinsic_size_floor,floor))
                              for floor in (.25,.10,.05)])
            if self.probe and self.probe[0]==self.playback.position:
                _,label,counts=self.probe
                probe_text = f"{label}: {counts.poses} poses / {len(counts.anchors)} anchors"
        else:
            self.ordinary_menu((width-230,102,210,25))
        c.label(self.error or ("Settings changed · click Regenerate" if self.dirty else
                  (probe_text or "Space · play/pause    ← → · step    Wheel · zoom    Right drag · pan")),
                325 if self.settings.mode != "legacy" else 184, 167 if self.settings.mode != "legacy" else 104,
                GOLD if self.error or self.dirty else MUTED, 14, max_width=width-(40 if self.settings.mode != "legacy" else 440))

    def inventory_controls(self, width: int) -> None:
        c = self.canvas
        v = self.inventory_text
        def entry(x: int, y: int, w: int, label: str, key: str, enabled: bool = True) -> None:
            c.label(label, x, y-20, MUTED, 13)
            self.entry((x,y,w,29), self.seed_text if key == "seed" else v[key], key, enabled=enabled)
        entry(20,64,120,"Tower seed","seed")
        c.label("Floor",148,44,MUTED,13)
        self.menu_button((148,64,66,29), str(self.settings.floor),
                         [(str(i),partial(self.update_setting,floor=i)) for i in range(1,TOWER_STORIES)])
        c.label("Room geometry",222,44,MUTED,13)
        self.menu_button((222,64,150,29), self.settings.scenario or "Tower floor",
                         [("Tower floor",partial(self.set_scenario,None))]+
                         [(name,partial(self.set_scenario,name)) for name in SCENARIOS if name != "B-19-room10"])
        entry(380,64,56,"Room ID","room")
        entry(444,64,110,"Inventory seed","inventory_seed")
        c.label("Condition",562,44,MUTED,13)
        self.menu_button((562,64,80,29), self.settings.inventory_condition,
                         [(label,partial(self.set_inventory_condition,name)) for name,label in
                          zip(INVENTORY_CONDITIONS,("6A · activity","6B · induced","6C · STOP",
                                                    "7A · assemblies","7B · repetition","7AB · combined",
                                                    "7AB-E0 · eating table demand removed",
                                                    "7AB-W0 · writing table demand removed",
                                                    "7AB-EW0 · both removed"))])
        entry(650,64,84,"Budget %","budget",self.settings.inventory_condition in ("6A","6B"))
        entry(742,64,96,"Spaciousness","spaciousness",self.settings.inventory_condition not in ("6A","6B"))
        self.button((846,64,104,29),"Regenerate",self.regenerate,active=self.dirty)
        self.button((958,64,min(70,width-963),29),"Cancel",self.cancel,enabled=self.finished is None)
        self.menu_button((20,123,148,29),"Inventory lab",
                         [(mode.title(),partial(self.set_mode,mode)) for mode in ("legacy","unit","prescribed","variable","inventory")])
        for i,activity in enumerate(ACTIVITIES):
            entry(180+i*106,123,98,activity.title(),activity)
        self.ordinary_menu((610,123,180,29))
        c.label("Recommended local geometry",800,130,MUTED,14)
        geometry = self.playback.geometry
        rooms = ""
        if geometry:
            rooms = "Room IDs: " + ", ".join(str(r) for r in sorted(geometry.floor.analysis.rooms))
        c.label(self.error or ("Settings changed · Regenerate" if self.dirty else rooms),
                20,166,GOLD if self.error or self.dirty else MUTED,14,max_width=width-40)

    def set_inventory_condition(self, condition: str) -> None:
        self.settings = replace(self.settings, inventory_condition=condition)
        self.dirty = True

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
        top, bottom = (190 if self.settings.mode != "legacy" and self.revealed else 128), height - 78
        right_width = max(340, min(440, width // 3))
        map_rect = (16, top, width - right_width - 40, bottom - top)
        side = (width - right_width - 16, top, right_width, bottom - top)
        c.fill(map_rect, PANEL)
        c.fill(side, PANEL)
        self.draw_map_panel(map_rect)
        if self.revealed:
            self.draw_log(side)
            self.draw_playback(width, height)
        else:
            x,y,w,h=side
            c.label("Blind review",x+14,y+10,TEXT,22)
            self.detail_rect=(x+10,y+45,w-20,h-52)
            self.draw_detail(self.detail_rect)
            c.label("Reveal to inspect the placement history and weighting fields.",20,height-50,MUTED,15)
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
        c.label(title if self.revealed else "Floor plan", x + 14, y + 10, TEXT, 22)
        layer_rect = (x + 14, y + 44, 211, 30)
        if self.revealed:
            self.menu_button(layer_rect, self.layer.value, [(layer.value, partial(self.set_layer, layer)) for layer in Layer])
        else:
            c.label("Floor plan",x+14,y+48,MUTED,16)
        orientation = self.field_orientation()
        if frame and frame.poses:
            choices = [("All anchors",partial(self.set_orientation,None))]
            choices += [(pose.label,partial(self.set_orientation,i)) for i,pose in enumerate(frame.poses)]
            self.menu_button((x+234,y+44,170,30),"All anchors" if orientation is None else frame.poses[orientation].label,choices)
        if self.layer is Layer.PATCH_VALUE:
            lx = x + w - 185
            FieldScale(self.layer,9).legend(c,(lx,y+39,150,30))
            c.label("Clear 3×3 patches through tile",lx-25,y+18,MUTED,13)
        elif frame and self.layer is not Layer.MAP:
            lx = x + w - 185
            FieldScale.from_frame(frame, self.layer,orientation).legend(c, (lx, y + 39, 150, 30))
            geometry = self.playback.geometry
            disabled = geometry and (
                (self.layer is Layer.SPATIAL and geometry.settings.condition is not Condition.SPATIAL)
                or (self.layer is Layer.AFFINITY and geometry.settings.condition is Condition.ARCHITECTURE)
                or (self.layer is Layer.CLEARANCE and not geometry.settings.clearance)
                or (self.layer is Layer.CIRCULATION and not geometry.settings.circulation)
                or (self.layer in (Layer.OPENNESS, Layer.PATCH_LOSS) and not geometry.settings.openness)
                or (self.layer is Layer.SPACE and not geometry.settings.rules.enabled)
                or (self.layer is Layer.IN_USE and not geometry.settings.use_conflicts)
            )
            legend = "Relative to this draw"
            if frame.poses and self.layer is Layer.PROBABILITY:
                legend = ("Anchor sum" if orientation is None else "Pose") + (" · given size" if frame.decision.size_choices else " · global draw")
            elif frame.poses and self.layer is Layer.WEIGHT:
                legend = "Anchor weights summed" if orientation is None else "Relative pose weight"
            c.label("Disabled in this condition" if disabled else legend, lx, y + 18, MUTED, 13)
        actual = self.playback.actual_current
        if actual and actual.decision.size_choices and self.revealed:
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
        if self.playback.geometry and self.playback.geometry.settings.mode != "legacy":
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
        if self.layer in (*FACTOR_LAYERS,Layer.PATCH_LOSS):
            return 0
        return None

    def fit(self) -> None:
        if self.view is not None:
            self.view.fit()
            geometry = self.playback.geometry
            if geometry and geometry.settings.mode != "inventory" and geometry.settings.room_id is not None and geometry.settings.scenario in (None, "B-19-room10"):
                room = geometry.floor.analysis.rooms[geometry.settings.room_id]
                x,y,w,h = self.view.rect
                (x0,y0),(x1,y1) = room.bounds
                self.view.zoom = min(12.0,min(w/(x1-x0+5),h/(y1-y0+5))/self.view.cell)
                ox,oy = self.view.origin
                self.view.pan_x = x+w/2-ox-(x0+x1+1)*self.view.cell/2
                self.view.pan_y = y+h/2-oy-(y0+y1+1)*self.view.cell/2

    def draw_log(self, rect: Rect) -> None:
        c = self.canvas
        x, y, w, h = rect
        if self.playback.geometry and self.playback.geometry.settings.mode == "inventory":
            self.draw_inventory_log(rect)
            return
        c.label("Decision log", x + 14, y + 10, TEXT, 22)
        self.button((x + w - 104, y + 9, 90, 27), "Follow" if self.log_follow else "Follow off",
                    lambda: setattr(self, "log_follow", not self.log_follow), active=self.log_follow)
        log_height = max(110, int((h - 72) * .45))
        row_height = 31
        self.log_rows = max(1, log_height // row_height)
        self.log_rect = (x + 8, y + 44, w - 16, self.log_rows * row_height)
        count = len(self.playback.history)
        if self.log_follow:
            self.log_offset = max(0, self.playback.position - self.log_rows + 2)
        self.log_offset = max(0, min(self.log_offset, max(0, count - self.log_rows)))
        for i, frame in enumerate(self.playback.history[self.log_offset:self.log_offset + self.log_rows], self.log_offset):
            row = (x + 8, y + 44 + (i - self.log_offset) * row_height, w - 16, row_height - 2)
            current = self.playback.position == i
            if current:
                c.fill(row, (31, 75, 74))
            decision = frame.decision
            kind = decision.draw.offering.kind
            outcome = f"at {decision.selected.site.position}" if decision.selected else "skipped"
            prefix = "Evaluating" if current else ""
            c.label(f"{i+1:02}", x + 17, row[1] + 5, MUTED, 14)
            w1,h1 = size_of(decision.offering)
            name = f"{kind.value.title()} {w1}×{h1}" if frame.poses else kind.value.title()
            c.label(f"{prefix} {name} {outcome}".strip(), x + 49, row[1] + 4,
                    ACCENT if current else KIND_COLORS[kind] if i < self.playback.position else MUTED,
                    15, max_width=w-60)
            self.buttons.append(Button(row, partial(self.seek, i)))
        if count > self.log_rows:
            bar_height = self.log_rows * row_height
            thumb = bar_height * self.log_rows / count
            c.fill((x+w-6, y+44, 3, bar_height), BORDER)
            c.fill((x+w-6, y+44+(bar_height-thumb)*self.log_offset/(count-self.log_rows), 3, thumb), ACCENT)
        if not count:
            c.label("Waiting for decisions…", x + 16, y + 48, MUTED, 16)
        detail_y = y + 44 + self.log_rows * row_height + 10
        c.line((x+12, detail_y), (x+w-12, detail_y), BORDER)
        self.detail_rect = (x+12, detail_y+8, w-24, y+h-detail_y-14)
        self.draw_detail(self.detail_rect)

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
            if p.geometry and p.geometry.settings.inventory_condition not in ("6A","6B"):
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
        self.log_rect = (x,y,w,0)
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
        if not self.revealed:
            if point is None:
                add("Select a furnishing to inspect its geometry.",True)
            else:
                add(f"Tile {point}",True)
                for item in p.objects:
                    if point in item.occupied:
                        add(f"{item.offering.kind.value.title()} #{item.offering.id}")
                        if item.pose:
                            add(item.pose.label)
                        add(f"{len(item.occupied)} occupied tiles")
                        add(f"{len(item.reachable)}/{len(item.interaction_positions)} reachable interaction positions")
            return lines
        if geometry and geometry.settings.mode == "inventory":
            lottery = p.inventory_current
            realized = p.realized_activities()
            add("Intended / realized activity", True)
            if realized:
                for a, intended, measured in zip(ACTIVITIES, geometry.settings.activities, realized.scores):
                    add(f"{a.title()} {intended:g} / {measured:.2f}")
                add(f"Prep stations {realized.cooking_stations} · dining seats {realized.dining_seats}")
                add(f"Reading seats {realized.reading_seats} · writing seats {realized.writing_seats}")
                add(f"Shared seats {realized.shared_seats} · usable {realized.ordinarily_usable}/{len(p.placements)}")
            if lottery:
                add(f"Occupied {lottery.occupied} · budget {lottery.budget if lottery.budget is not None else 'none'}")
                add(f"STOP weight {lottery.stop_weight:.3g} · kind q {lottery.quantile:.4f}")
                if lottery.reason:
                    add(f"Stopped: {lottery.reason}",True)
                if isinstance(lottery,OfferingDecision) and lottery.assembly:
                    info = lottery.assembly
                    add("Assembly members",True)
                    add(f"Seats requested {info.requested} · potential {info.potential} · achieved {info.achieved}")
                    add(f"Primary poses {info.primary_poses} · chair attempts {info.chair_attempts}")
                    add(f"Rejected chair candidates {info.rejected_chair_candidates}")
                    if info.shortfall:
                        add(info.shortfall)
                    for member in lottery.members:
                        add(f"{member.offering.kind.value} #{member.offering.id} at {member.site.position}")
                add("Offering demand: activity contributions C/E/R/W",True)
                for demand in sorted(lottery.demands,key=lambda d:-d.probability):
                    add(f"{demand.kind.value}  {demand.probability:.1%} · {demand.exclusion or 'feasible'}")
                    add(f"  {' / '.join(f'{v:.2g}' for v in demand.contributions)} + {demand.induced:.2g} − {demand.satisfied:.2g}")
                    repeat = demand.repetition if isinstance(demand,OfferingDemand) else 1.
                    add(f"  count {demand.count} × {repeat:g} · / {demand.divisor:g} → weight {demand.weight:.3g}")
        if geometry and geometry.settings.mode not in ("legacy","inventory") and frame is None:
            layout = Layout(p.placements,tuple(item.decision for item in p.history[:p.position]))
            summary = summarize_rectangles(geometry.floor,layout,geometry.budget,
                                           protect_lane=geometry.settings.ordinary_policy!="adaptive")
            add(f"{summary.placed} objects · {summary.occupied_area} occupied tiles ({summary.occupied_area/summary.area:.1%})",True)
            add(f"{summary.blocking_area} blocking · {summary.clear_area} clear · {summary.isolated_free} isolated")
            if geometry.budget is not None:
                add(f"Budget {geometry.budget} · offered {geometry.offered_area} · unused {geometry.budget-geometry.offered_area}")
            missed = sum(area_of(item.decision.offering) for item in p.history[:p.position] if item.decision.selected is None)
            if geometry.settings.size_policy != "original":
                add(f"Nominal offered {geometry.offered_area} tiles · selected sizes {sum(area_of(item.decision.offering) for item in p.history[:p.position])}")
            if geometry.initial:
                add(f"Frozen starting placements: {len(geometry.initial)}")
            add(f"Geometric omissions: {sum(item.decision.selected is None for item in p.history[:p.position])} objects · {missed} tiles")
            add(f"Table capacity {summary.shared_capacity} distinct seats · {summary.distinct_table_chairs} chairs")
            add(f"Aligned shelf runs: {sum(len(run.identities)>1 for run in summary.runs)}")
        elif geometry and geometry.settings.mode != "inventory" and geometry.budget is not None:
            add(f"Tile budget {geometry.budget} · offered {geometry.offered_area} · unused {geometry.budget-geometry.offered_area}")
            if geometry.budget_stop:
                add(f"Next {geometry.budget_stop.kind.value} needs {area_of(geometry.budget_stop)} tiles")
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
                    if geometry and geometry.settings.size_policy == "geometry":
                        add(f"Intrinsic size floor {geometry.settings.intrinsic_size_floor:g}")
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
            if room is not None and self.revealed:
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
                if geometry.settings.ordinary_policy=="adaptive":
                    add("Old lane is " + ("a soft reference" if geometry.settings.lane_reference else "reference only, no weighting"))
                if frame and frame.poses:
                    comparison = p.candidate_circulation(point,self.field_orientation())
                    if comparison:
                        before_net, after_net = comparison
                        if after_net.missing:
                            add(f"Candidate disconnects {', '.join(map(str, sorted(after_net.missing)))}",True)
                        elif before_net.witness != after_net.witness:
                            add(f"Candidate reroutes: {len(after_net.witness-before_net.witness)} new route tiles")
            if geometry.settings.openness or self.layer is Layer.PATCH_VALUE:
                add(f"Current clear 3×3 patches: {p.patch_values().get(point,0)}")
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
                    add(f"Spatial ×{frame.values[idx, 2]:.4g}" +
                        ("" if score.spatial_enabled else " · disabled"))
                    if pose_choice := next((s for s in frame.decision.size_choices if s.size == size_of(frame.decision.offering)),None):
                        add(f"Joint size and pose probability {pose_choice.probability * frame.values[idx,4]:.3%}")
                    if score.space:
                        space = score.space
                        add(f"Clearance ×{space.clearance:.3g} · circulation ×{space.circulation:.3g}",True)
                        add(f"Openness ×{space.openness:.3g} · combined ×{space.factor:.3g}")
                        if geometry.settings.clearance:
                            add(f"Proposed clearance quality {space.quality:.3f}")
                            for identity,old_quality,new_quality in space.quality_changes:
                                add(f"  #{identity} clearance {old_quality:.3f} → {new_quality:.3f}")
                        if geometry.settings.circulation:
                            add(f"Route conflict fraction {space.conflict:.3f} · shoulder lost {space.shoulder_loss:.3f}")
                            for identity,old_conflict,new_conflict in space.conflict_changes:
                                add(f"  #{identity} route conflict {old_conflict:.3f} → {new_conflict:.3f}")
                            if frame.decision.offering.kind is Kind.CHAIR:
                                lane = dict(score.architectural_factors)["outside through lane and approaches"]
                                add(f"Chair lane ×{lane:g} × circulation {space.circulation:.3g} = ×{lane*space.circulation:.3g}")
                        if space.use_enabled:
                            add(f"In-use ×{space.use:.3g} · total geometric ×{space.total_factor:.3g}",True)
                            add(f"{space.use_standing} standing · {space.use_seated} seated · {space.use_critical} critical")
                            for change in space.use_changes:
                                add(f"  #{change.identity} standing {change.before_standing}→{change.after_standing}, seated {change.before_seated}→{change.after_seated}, critical {change.before_critical}→{change.after_critical}")
                                if change.lost_available and change.lower_conflict:
                                    add("  Available use declined together with conflict")
                        if geometry.settings.openness:
                            add(f"Lost {space.patches_lost}/{space.patches_before} clear patches")
                            if not space.architectural_patches:
                                add("No 3×3 patches fit this room")
                            elif not space.patches_before:
                                add("All clear patches already consumed")
                    factors.append(("Architectural factors", True))
                    for name, factor in score.architectural_factors:
                        factors.append((f"  {name} ×{factor:.4g}", False))
                    factors.append(("Neighborhood influences", True))
                    for influence in score.influences:
                        source = influence.source.offering
                        factors.append((f"  {source.kind.value} #{source.id} ×{influence.factor:.4g} (p={influence.proximity:g})", False))
                        factors.append((f"  at {influence.source.site.position} · authored ×{influence.multiplier:g}", False))
                    factors.append(("Spatial influences" + ("" if score.spatial_enabled else " · hypothetical"), True))
                    for spatial in score.spatial_influences:
                        source = spatial.source.offering
                        factors.append((f"  {source.kind.value} #{source.id} ×{spatial.multiplier:g}", False))
                        factors.append((f"  {spatial.reason}", False))
        elif not frame:
            add("Hover a tile to inspect it. Click to pin.", True)
        if frame and frame.decision.opportunities:
            add("Spatial opportunities at this draw", True)
            union = frame.decision.spatial_mass
            if union and union.before is not None and union.after is not None:
                add(f"Any preferred site: {union.before:.2%} → {union.after:.2%}")
            for opportunity in frame.decision.opportunities:
                mass = opportunity.mass
                before = f"{mass.before:.2%}" if mass.before is not None else "—"
                after = f"{mass.after:.2%}" if mass.after is not None else "—"
                add(f"{opportunity.target_kind.value}: {opportunity.status}")
                add(f"  {mass.preferred_sites} preferred sites · {before} → {after}")
                if opportunity.selected_target is not None:
                    add(f"  Selected target #{opportunity.selected_target}")
                elif opportunity.possible_targets:
                    add(f"  Available targets {', '.join(map(str, opportunity.possible_targets))}")
            if geometry and geometry.settings.condition is not Condition.SPATIAL:
                add("After values are hypothetical with spatial weights.")
        return lines + factors

    def draw_detail(self, rect: Rect) -> None:
        c = self.canvas
        x, y, w, h = rect
        title = "Demand & tile inspector" if self.playback.inventory_history and self.revealed else "Tile inspector"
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
        geometry = self.playback.geometry
        total = geometry.total if geometry else 0
        if geometry and geometry.settings.mode == "inventory":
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
        self.seek(round(ratio*(len(self.playback.history) if self.playback.geometry.settings.mode == "inventory" else self.playback.geometry.total)))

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
            elif contains(self.log_rect,self.pointer):
                self.log_follow = False
                self.log_offset -= scroll*3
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
        elif self.focus == "density":
            value = "".join(ch for ch in text if ch.isascii() and (ch.isdigit() or ch == "."))
            self.density_text = (("" if self.replace_text else self.density_text) + value)[:8]
        elif self.focus in self.inventory_text:
            value = "".join(ch for ch in text if ch.isascii() and (ch.isdigit() or ch == "."))
            self.inventory_text[self.focus] = (("" if self.replace_text else self.inventory_text[self.focus]) + value)[:12]
        self.replace_text = False
        self.dirty = True

    def key(self, key: events.KeySym) -> None:
        if not self.revealed:
            if key == events.KeySym.F:
                self.fit()
            elif key == events.KeySym.ESCAPE:
                self.unpin()
            return
        if self.focus:
            if key == events.KeySym.BACKSPACE or key == events.KeySym.DELETE:
                value = self.seed_text if self.focus == "seed" else self.inventory_text.get(self.focus,self.density_text)
                value = "" if self.replace_text or key == events.KeySym.DELETE else value[:-1]
                if self.focus == "seed":
                    self.seed_text = value
                elif self.focus in self.inventory_text:
                    self.inventory_text[self.focus] = value
                else:
                    self.density_text = value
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
    parser.add_argument("--floor", type=int, choices=range(1,TOWER_STORIES), default=9)
    parser.add_argument("--condition", type=Condition, choices=list(Condition), default=Condition.SPATIAL)
    parser.add_argument("--density", type=float, help="target fraction of interior cells")
    parser.add_argument("--order", choices=("standard","reverse","shuffled","largest"), default="standard")
    parser.add_argument("--mode", choices=("legacy","unit","prescribed","variable","inventory"), default="legacy")
    parser.add_argument("--scenario", choices=SCENARIOS)
    parser.add_argument("--room", type=int, help="restrict new experiment candidates to a measured room")
    parser.add_argument("--sizes", help="prescribed sizes by identity, e.g. 3:2x8,6:1x6")
    parser.add_argument("--no-table-edges", action="store_true", help="disable table-related spatial preferences")
    parser.add_argument("--alignment", action="store_true", help="enable end-to-end bookcase alignment")
    parser.add_argument("--screenshot", type=Path, help="capture and exit after generation")
    parser.add_argument("--decision", type=int, default=8, help="one-based decision for screenshot")
    parser.add_argument("--clearance", action="store_true", help="enable functional clearance")
    parser.add_argument("--circulation", action="store_true", help="enable soft circulation weighting")
    parser.add_argument("--openness", action="store_true", help="enable clear-patch weighting")
    parser.add_argument("--table-sizes", help="restrict experiment-four table sizes, e.g. 1x6,2x3")
    parser.add_argument("--recommended", action="store_true", help="apply the reviewed local furnishing configuration")
    parser.add_argument("--size-floor", type=float, help="intrinsic size-selection floor (default .25, recommended .05)")
    parser.add_argument("--size-policy", choices=("original","independent","feasible","geometry"), default="original")
    parser.add_argument("--ordinary-policy", choices=("existing","strict","adaptive"), default="existing",
                        help="ordinary chair-free circulation legality")
    parser.add_argument("--no-lane-reference",action="store_true",help="omit original lane from soft preferences")
    parser.add_argument("--use-conflicts",action="store_true",help="enable the additional single-user conflict factor")
    parser.add_argument("--inventory-seed", type=parse_seed, default=11)
    parser.add_argument("--activities", type=float, nargs=4, metavar=("COOK","EAT","READ","WRITE"), default=(1,0,0,0))
    parser.add_argument("--inventory-condition", choices=INVENTORY_CONDITIONS, default="6A")
    parser.add_argument("--spaciousness", type=float, default=1.)
    parser.add_argument("--case", help="reproduce a recorded experiment-three, four or five case")
    args = parser.parse_args()
    if args.density is not None and not 0 <= args.density <= 1:
        parser.error("Density must be between 0 and 1.")
    if args.recommended and args.case:
        parser.error("Choose the recommended configuration or a recorded case.")
    if args.size_floor is not None and not 0 < args.size_floor <= 1:
        parser.error("Size floor must be greater than zero and at most one.")
    if args.order == "shuffled" and args.density is None and args.mode == "legacy" and not args.scenario and not args.recommended:
        parser.error("Shuffled order requires a density inventory.")
    if args.order == "largest" and args.mode == "legacy" and not args.scenario and not args.recommended:
        parser.error("Largest-first is available in rectangular modes.")
    sizes: list[tuple[int,tuple[int,int]]] = []
    if args.sizes:
        try:
            for item in args.sizes.split(","):
                identity,value = item.split(":")
                w,h = map(int,value.split("x"))
                sizes.append((int(identity), (w,h)))
        except ValueError:
            parser.error("Sizes use ID:WxH, e.g. 3:2x8,6:1x6.")
    mode = "prescribed" if args.mode != "inventory" and (args.scenario or args.sizes) else args.mode
    if mode == "legacy" and (args.clearance or args.circulation or args.openness or args.size_policy != "original" or args.ordinary_policy != "existing"):
        mode = "variable" if args.density is not None else "prescribed"
    table_sizes: tuple[tuple[int, int], ...] = ()
    if args.table_sizes:
        try:
            table_sizes = tuple((int(w),int(h)) for w,h in (value.split("x") for value in args.table_sizes.split(",")))
            if any(size not in sizes_for(Kind.WORKTABLE,extended=True) for size in table_sizes) or len(set(table_sizes)) != len(table_sizes):
                raise ValueError()
        except ValueError:
            parser.error("Table sizes must be distinct supported WxH shapes.")
    settings = Settings(args.seed,args.floor,args.condition,args.density,args.order,mode,args.scenario,args.room,tuple(sizes),not args.no_table_edges,args.alignment,
                        clearance=args.clearance,circulation=args.circulation,openness=args.openness,size_policy=args.size_policy,table_sizes=table_sizes,
                        ordinary_policy=args.ordinary_policy,lane_reference=not args.no_lane_reference,use_conflicts=args.use_conflicts,
                        activities=tuple(args.activities), inventory_seed=args.inventory_seed,
                        inventory_condition=args.inventory_condition, spaciousness=args.spaciousness)
    if args.recommended:
        settings = settings.recommended()
    if mode == "inventory":
        settings = replace(settings.recommended(), mode="inventory")
    if args.size_floor is not None:
        settings = replace(settings,intrinsic_size_floor=args.size_floor)
    if args.case:
        code = args.case.upper()
        filename = ("furnishing-experiment-7-matrix-cases.json" if code.startswith("E7-M") else
                    "furnishing-experiment-6-strength-cases.json" if code.startswith("E6-S") else
                    "furnishing-experiment-5-R-cases.json" if code.startswith("E5-R") else
                    f"furnishing-experiment-{7 if code.startswith('E7-') else 6 if code.startswith('E6-') else 5 if code.startswith('E5-') else 4 if code.startswith('E4-') else 3}-cases.json")
        path = Path(__file__).resolve().parent / "docs" / filename
        try:
            record = json.loads(path.read_text())[args.case.upper()]
            record["condition"] = Condition(record["condition"])
            record["sizes"] = tuple((identity,tuple(size)) for identity,size in record.get("sizes",[]))
            record["table_sizes"] = tuple(tuple(size) for size in record.get("table_sizes",[]))
            if "activities" in record:
                record["activities"] = tuple(record["activities"])
            settings = replace(Settings(**record),blind_label=None if code.startswith("E5-R") else code)
        except (OSError, ValueError, KeyError) as exc:
            parser.error(f"Cannot load blind case {args.case}: {exc}")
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
                app.seek(args.decision-1 if app.revealed else len(app.playback.history))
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
