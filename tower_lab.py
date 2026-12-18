#!/usr/bin/env python3
"""Interactive desktop debugger for the furnishing experiments."""

import argparse
from collections.abc import Callable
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

from furnishing_experiment import Condition, Rejection, SYMBOLS
from generation_seeds import choose_seed, parse_seed
from maze.basemap import Position
from maze.create import TOWER_STORIES
from tower_lab_model import GenerationFinished, Layer, Playback, Settings, Viewport
from tower_lab_view import (
    ACCENT, BG, BORDER, GOLD, ILLEGAL, INSET, KIND_COLORS, MUTED, PANEL, TEXT, ZERO,
    Canvas, FieldScale, Point, Rect, contains, draw_floor,
)
from tower_lab_worker import GenerationJob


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
}


class Lab:
    def __init__(self, window: Window, canvas: Canvas, settings: Settings) -> None:
        self.window = window
        self.canvas = canvas
        self.settings = settings
        self.seed_text = str(settings.seed)
        self.density_text = f"{100 * (settings.density if settings.density is not None else .10):g}"
        self.use_density = settings.density is not None
        self.playback = Playback()
        self.job: GenerationJob | None = None
        self.finished: GenerationFinished | None = None
        self.layer = Layer.PROBABILITY
        self.overlays = {"Selected"}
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
        self.menu: tuple[Rect, list[tuple[str, Callable[[], None]]]] | None = None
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
        if not density and self.settings.order == "shuffled":
            self.settings = replace(self.settings, order="standard")
        self.dirty = True

    def regenerate(self) -> None:
        self.stop_focus()
        try:
            seed = parse_seed(self.seed_text)
            density = float(self.density_text) / 100 if self.use_density else None
            if density is not None and not 0 <= density <= 1:
                raise ValueError("Density must be between 0 and 100%.")
        except (ValueError, argparse.ArgumentTypeError) as exc:
            self.error = str(exc)
            return
        if self.job is not None:
            self.job.dispose()
        self.settings = replace(self.settings, seed=seed, density=density)
        self.playback = Playback()
        self.job = GenerationJob(self.settings)
        self.finished = None
        self.view = None
        self.selected = self.hovered = None
        self.log_offset = self.detail_offset = 0
        self.log_follow = True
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
        previous = (id(self.playback.geometry), len(self.playback.history), self.playback.position,
                    self.playback.playing, self.finished)
        if self.job is not None and self.finished is None:
            result = self.job.poll(self.playback)
            if result is not None:
                self.finished = result
                if result.error:
                    self.error = result.error
        if self.playback.playing and monotonic() - self.last_step >= .65 / self.speed:
            if self.playback.position < len(self.playback.history):
                self.playback.step(1)
                self.last_step = monotonic()
                self.detail_offset = 0
            elif self.finished is not None:
                self.playback.playing = False
        current = (id(self.playback.geometry), len(self.playback.history), self.playback.position,
                   self.playback.playing, self.finished)
        return current != previous

    def seek(self, index: int) -> None:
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

    def menu_button(self, rect: Rect, label: str, choices: list[tuple[str, Callable[[], None]]]) -> None:
        self.button(rect, label + "  ▾", lambda: self.open_menu(rect, choices))

    def open_menu(self, rect: Rect, choices: list[tuple[str, Callable[[], None]]]) -> None:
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
        cancelling = self.job is not None and self.job.cancelled.is_set() and self.finished is None
        status = (f"Cancelling {count}/{total}" if cancelling else
                  f"Generating {count}/{total}" if self.finished is None else
                  "Generation failed" if self.finished.error else
                  f"Cancelled · {count}/{total}" if self.finished.cancelled else
                  f"Generated {count}/{total} · {self.finished.seconds:.2f}s")
        c.label(status, width - c.text_width(status, 16) - 20, 20, GOLD if self.finished is None else MUTED, 16)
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
        self.menu_button(field("Inventory", 119), "Density" if self.use_density else "Fixed · 11",
                         [("Fixed · 11", lambda: self.set_inventory(False)), ("Density", lambda: self.set_inventory(True))])
        self.entry(field("Density %", 74), self.density_text, "density", enabled=self.use_density)
        orders = ("standard", "reverse", "shuffled") if self.use_density else ("standard", "reverse")
        self.menu_button(field("Offering order", 112), self.settings.order.title(),
                         [(order.title(), partial(self.update_setting, order=order)) for order in orders])
        self.button((x, y, 110, h), "Regenerate", self.regenerate, active=self.dirty)
        x += 119
        self.button((x, y, 79, h), "Cancel", self.cancel, enabled=self.finished is None and not cancelling)
        c.label(self.error or ("Settings changed · click Regenerate" if self.dirty else
                  "Space · play/pause    ← → · step    Wheel · zoom    Right drag · pan"),
                20, 103, GOLD if self.error or self.dirty else MUTED, 14, max_width=width - 40)

    def draw(self, *, present: bool = True) -> None:
        c = self.canvas
        width, height = c.renderer.output_size
        self.buttons.clear()
        c.fill((0, 0, width, height), BG)
        self.controls(width)
        top, bottom = 128, height - 78
        right_width = max(340, min(440, width // 3))
        map_rect = (16, top, width - right_width - 40, bottom - top)
        side = (width - right_width - 16, top, right_width, bottom - top)
        c.fill(map_rect, PANEL)
        c.fill(side, PANEL)
        self.draw_map_panel(map_rect)
        self.draw_log(side)
        self.draw_playback(width, height)
        self.draw_menu(width, height)
        if present:
            c.renderer.present()

    def draw_map_panel(self, rect: Rect) -> None:
        c = self.canvas
        x, y, w, h = rect
        frame = self.playback.current
        title = (f"{frame.decision.draw.offering.kind.value.title()} · decision {self.playback.position + 1}"
                 if frame else f"Floor plan · {len(self.playback.placements)} placed")
        c.label(title, x + 14, y + 10, TEXT, 22)
        layer_rect = (x + 14, y + 44, 211, 30)
        self.menu_button(layer_rect, self.layer.value, [(layer.value, partial(self.set_layer, layer)) for layer in Layer])
        if frame and self.layer is not Layer.MAP:
            lx = x + w - 185
            FieldScale.from_frame(frame, self.layer).legend(c, (lx, y + 39, 150, 30))
            geometry = self.playback.geometry
            disabled = geometry and (
                (self.layer is Layer.SPATIAL and geometry.settings.condition is not Condition.SPATIAL)
                or (self.layer is Layer.AFFINITY and geometry.settings.condition is Condition.ARCHITECTURE)
            )
            c.label("Disabled in this condition" if disabled else "Relative to this draw", lx, y + 18, MUTED, 13)
        overlay_x = x + 14
        for name, length in (("Lane", 62), ("Faces", 66), ("IDs", 51), ("Legal", 65), ("Selected", 83)):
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
            else:
                self.view.rect = map_area
            draw_floor(c, self.playback, self.view, self.layer, self.overlays, self.selected, self.hovered)
        else:
            message = "Generating tower geometry…" if self.finished is None else "Generation stopped"
            c.label(message, x + w / 2, y + h / 2, MUTED, 20, center=True)
        legend_x = x + 14
        for kind, symbol in SYMBOLS.items():
            text = f"{symbol} {kind.value}"
            c.label(text, legend_x, y + h - 44, KIND_COLORS[kind], 14)
            legend_x += c.text_width(text, 14) + 12
        if frame:
            c.label(f"{frame.decision.candidate_count} legal sites  ·  outlined candidate = selected",
                    x + 14, y + 113, MUTED, 13, max_width=w-28)
            if self.layer is not Layer.MAP:
                for offset, color, label in ((0, ILLEGAL, "Rejected"), (100, ZERO, "Zero weight")):
                    c.fill((x+14+offset, y+h-22, 12, 12), color)
                    c.label(label, x+32+offset, y+h-25, MUTED, 13)
        c.label("A arrival   U up   + door   · passage", x+240, y+h-25, MUTED, 13, max_width=w-255)

    def set_layer(self, layer: Layer) -> None:
        self.layer = layer

    def fit(self) -> None:
        if self.view is not None:
            self.view.fit()

    def draw_log(self, rect: Rect) -> None:
        c = self.canvas
        x, y, w, h = rect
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
            c.label(f"{prefix} {kind.value.title()} {outcome}".strip(), x + 49, row[1] + 4,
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
        if frame:
            d = frame.decision
            add(f"Draw {p.position+1} · {d.draw.offering.kind.value} #{d.draw.offering.id}", True)
            add(f"{d.candidate_count} legal · total weight {d.total_weight:.5g} · q {d.draw.quantile:.4f}")
            if d.skip_reason:
                add(d.skip_reason)
        if point is not None and geometry:
            room = next((r.id for r in geometry.floor.analysis.rooms.values() if point in r.tiles), None)
            add(f"Tile {point}   ·   Room {room if room is not None else '—'}", True)
            for item in p.objects:
                if point in item.occupied:
                    add(f"Occupied: {item.offering.kind.value} #{item.offering.id}")
                    add(f"Working faces {', '.join(map(str, item.interaction_positions))}")
                elif point in item.interaction_positions:
                    add(f"Working face of {item.offering.kind.value} #{item.offering.id}")
            if frame:
                idx = frame.index_at(point)
                if idx is None:
                    reason = Rejection(int(frame.rejected[point]))
                    add(REJECTION_TEXT[reason])
                else:
                    score = p.explain(point)
                    assert score is not None
                    add(f"Legal · working face {score.site.working_face}")
                    add(f"Weight {frame.values[idx, 3]:.6g}    ·    Probability {frame.values[idx, 4]:.3%}", True)
                    add(f"Architecture ×{score.architectural_weight:.4g} · Coarse ×{frame.values[idx, 1]:.4g}")
                    add(f"Spatial ×{frame.values[idx, 2]:.4g}" +
                        ("" if score.spatial_enabled else " · disabled"))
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
        c.label("Tile inspector" + (" · pinned" if self.selected is not None else ""), x+2, y, TEXT, 18)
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
        self.seek(round(ratio*self.playback.geometry.total))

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
        self.replace_text = False
        self.dirty = True

    def key(self, key: events.KeySym) -> None:
        if self.focus:
            if key == events.KeySym.BACKSPACE or key == events.KeySym.DELETE:
                value = self.seed_text if self.focus == "seed" else self.density_text
                value = "" if self.replace_text or key == events.KeySym.DELETE else value[:-1]
                if self.focus == "seed":
                    self.seed_text = value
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
    parser.add_argument("--order", choices=("standard","reverse","shuffled"), default="standard")
    parser.add_argument("--screenshot", type=Path, help="capture and exit after generation")
    parser.add_argument("--decision", type=int, default=8, help="one-based decision for screenshot")
    args = parser.parse_args()
    if args.density is not None and not 0 <= args.density <= 1:
        parser.error("Density must be between 0 and 1.")
    if args.order == "shuffled" and args.density is None:
        parser.error("Shuffled order requires a density inventory.")
    settings = Settings(args.seed,args.floor,args.condition,args.density,args.order)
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
