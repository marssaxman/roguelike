"""SDL observation of the live household, with Tower Lab controls and game art."""

from argparse import ArgumentTypeError
from functools import cache, partial
from pathlib import Path
from time import monotonic, sleep
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from PIL import Image
import tcod.event as events
from tcod import lib
from tcod.sdl.render import BlendMode, ScaleMode, Texture, new_renderer
from tcod.sdl.video import Window, new_window

from art_ids import FloorMaterial, SpriteId
from art_pack import BUNDLED, Frame, load_atlas
from furniture_art import furniture_frames
from generation_seeds import GenerationSeeds, Stream, parse_seed
from household.decision import MOVE_TICKS, NEEDS, TRAVEL_COST, contributions
from household.discomfort import ORIGINAL, SCORING, URGENCY, Scoring
from household.environment import Scene, generate_scene
from household.habituation import ACTIVITIES, BASELINE, CONFIGURATIONS, HabituationConfig
from household.simulation import Inhabitant, Simulation, make_people
from household.poses import ResidentPose, resident_poses
from household.motivation import Variant, VARIANTS, room_novelty
from map_painter import MaterialTile, paint_terrain
from maze.basemap import Position, Tile
from maze.create import TOWER_STORIES
from procgen import style_rooms
from tower_lab_model import Viewport
from tower_lab_view import (ACCENT, BG, BORDER, GOLD, INSET, MUTED, PANEL, TEXT,
                            Canvas, Color, Point, Rect, contains)

PALETTE: tuple[Color, ...] = ((105, 221, 213), (255, 184, 82), (239, 128, 155),
                             (140, 176, 255), (181, 231, 120), (218, 160, 249))
SPEEDS = (1, 5, 20, 100, 500, 2000)


@cache
def frame_image(frame: Frame, warm: bool = False) -> Image.Image:
    sheet = frame.sheet
    px = sheet.cell_px
    row, col = divmod(frame.cell, sheet.columns)
    pixels = load_atlas(sheet)[row*px:(row+1)*px, col*px:(col+1)*px]
    if warm:
        pixels = pixels[:, :, [2, 1, 0, 3]]
    if frame.flip_x:
        pixels = pixels[:, ::-1]
    return Image.fromarray(pixels)


def resident_images() -> dict[str, Image.Image]:
    standing = frame_image(BUNDLED.sprite(SpriteId.PLAYER).frames[0])
    # Keep the head and torso intact and shorten the legs into a seated pose.
    seated = Image.new("RGBA", (16, 14))
    seated.alpha_composite(standing.crop((0, 0, 16, 12)))
    seated.alpha_composite(standing.crop((0, 12, 16, 16)).resize((16, 2), Image.Resampling.NEAREST), (0, 12))
    return {
        "standing": standing,
        "seated": seated,
        "seated east": seated.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        "sleep north": standing,
        "sleep south": standing.transpose(Image.Transpose.ROTATE_180),
        "sleep west": standing.transpose(Image.Transpose.ROTATE_90),
        "sleep east": standing.transpose(Image.Transpose.ROTATE_270),
    }


def material_image(tile: MaterialTile) -> Image.Image:
    material = BUNDLED.floor(tile.material) if isinstance(tile.material, FloorMaterial) else BUNDLED.wall(tile.material)
    return frame_image(material.frame(tile.neighbors), material.swap_red_blue)


def floor_image(scene: Scene) -> Image.Image:
    """Precompose the static art at native resolution using production poses."""
    size = BUNDLED.cell_px
    width, height = scene.base.shape
    image = Image.new("RGBA", (width * size, height * size), (*INSET, 255))
    styles = style_rooms(scene.base, GenerationSeeds(scene.seed).rng(Stream.DECORATION, floor=scene.floor))
    for (x, y), cell in paint_terrain(scene.base, styles).items():
        left = material_image(cell.base)
        if cell.right is not None:
            left = left.copy()
            left.paste(material_image(cell.right).crop((size//2, 0, size, size)), (size//2, 0))
        image.alpha_composite(left, (x*size, y*size))
        if cell.door is not None:
            image.alpha_composite(frame_image(BUNDLED.sprite(cell.door).frames[0]), (x*size, y*size))
    frames = furniture_frames(BUNDLED, scene.furnished.rooms,
                              {rid: room.tiles for rid, room in scene.furnished.architecture.analysis.rooms.items()})
    for (x, y), frame in frames.items():
        image.alpha_composite(frame_image(frame), (x*size, y*size))
    return image


@dataclass(frozen=True)
class Button:
    rect: Rect
    action: Callable[[], None]


class Lab:
    def __init__(self, window: Window, canvas: Canvas, seed: int, floor: int, population: int,
                 config: HabituationConfig = BASELINE, scoring: Scoring = ORIGINAL, variant: Variant | None = None) -> None:
        self.window = window
        self.canvas = canvas
        self.seed = seed
        self.floor = floor
        self.population = population
        self.config = config
        self.scoring = scoring
        self.variant = variant
        self.show_novelty = False
        self.seed_text = str(seed)
        self.focus = False
        self.replace_text = False
        self.playing = False
        self.speed_index = 2
        self.selected = 0
        self.show_path = True
        self.pan_from: Point | None = None
        self.buttons: list[Button] = []
        self.error = ""
        self.view = Viewport((0, 0, 1, 1), (0, 0, 1, 1))
        self.person_textures = {name: self.texture(image) for name, image in resident_images().items()}
        self.scene, self.simulation, self.floor_texture = self.build(seed, floor)
        self.fit()

    def texture(self, image: Image.Image) -> Texture:
        texture = self.canvas.renderer.upload_texture(np.asarray(image))
        texture.blend_mode = BlendMode.BLEND
        texture.scale_mode = ScaleMode.NEAREST
        return texture

    def build(self, seed: int, floor: int) -> tuple[Scene, Simulation, Texture]:
        scene = generate_scene(seed, floor)
        simulation = Simulation(scene.environment, make_people(scene.environment, seed, floor, self.population), self.config, self.scoring,
                                variant=self.variant, profile_seed=(seed, floor))
        return scene, simulation, self.texture(floor_image(scene))

    def fit(self) -> None:
        xs, ys = np.where(self.scene.base.tiles != Tile.VOID)
        self.view.bounds = int(xs.min()) - 1, int(ys.min()) - 1, int(xs.max()) + 2, int(ys.max()) + 2
        self.view.fit()

    @property
    def person(self) -> Inhabitant:
        return self.simulation.people[self.selected]

    def stop_focus(self) -> None:
        if self.focus:
            lib.SDL_StopTextInput(self.window.p)
        self.focus = False

    def edit_seed(self) -> None:
        self.focus = self.replace_text = True
        lib.SDL_StartTextInput(self.window.p)

    def reload(self, floor: int | None = None) -> None:
        self.stop_focus()
        self.playing = False
        try:
            seed = parse_seed(self.seed_text)
            target_floor = self.floor if floor is None else floor
            scene, simulation, texture = self.build(seed, target_floor)
        except (ValueError, ArgumentTypeError) as exc:
            self.error = str(exc)
            return
        self.seed, self.floor = seed, target_floor
        self.scene, self.simulation, self.floor_texture = scene, simulation, texture
        self.selected = 0
        self.error = ""
        self.fit()

    def change_floor(self, delta: int) -> None:
        floor = max(1, min(TOWER_STORIES, self.floor + delta))
        if floor != self.floor:
            self.reload(floor)

    def change_configuration(self) -> None:
        """Restart the paired population on the existing physical floor."""
        names = tuple(CONFIGURATIONS)
        self.config = CONFIGURATIONS[names[(names.index(self.config.name) + 1) % len(names)]]
        self.playing = False
        self.simulation = Simulation(self.scene.environment,
                                     make_people(self.scene.environment, self.seed, self.floor, self.population),
                                     self.config, self.scoring, variant=self.variant, profile_seed=(self.seed, self.floor))

    def change_variant(self) -> None:
        names = ("legacy", *VARIANTS)
        name = self.variant.name if self.variant else "legacy"
        self.variant = VARIANTS.get(names[(names.index(name)+1) % len(names)])
        self.config = CONFIGURATIONS[self.variant.habituation] if self.variant else BASELINE
        self.scoring = URGENCY if self.variant else ORIGINAL
        self.playing = False
        self.simulation = Simulation(self.scene.environment,
                                     make_people(self.scene.environment, self.seed, self.floor, self.population),
                                     self.config, self.scoring, variant=self.variant, profile_seed=(self.seed, self.floor))

    def change_scoring(self) -> None:
        names = tuple(SCORING)
        self.scoring = SCORING[names[(names.index(self.scoring.name) + 1) % len(names)]]
        self.playing = False
        self.simulation = Simulation(self.scene.environment,
                                     make_people(self.scene.environment, self.seed, self.floor, self.population),
                                     self.config, self.scoring, variant=self.variant, profile_seed=(self.seed, self.floor))

    def toggle_play(self) -> None:
        self.playing = not self.playing

    def single_step(self) -> None:
        self.playing = False
        self.simulation.step()

    def change_speed(self, delta: int) -> None:
        self.speed_index = max(0, min(len(SPEEDS) - 1, self.speed_index + delta))

    def choose_person(self, identity: int) -> None:
        self.selected = identity % len(self.simulation.people)

    def toggle_path(self) -> None:
        self.show_path = not self.show_path

    def toggle_novelty(self) -> None:
        self.show_novelty = not self.show_novelty

    def tick(self, seconds: float) -> bool:
        if not self.playing:
            return False
        advance = int(min(seconds, .15) * SPEEDS[self.speed_index] * MOVE_TICKS)
        if advance:
            self.simulation.advance_to(self.simulation.time + advance, max_events=48)
        return bool(advance)

    def color(self, identity: int) -> Color:
        return PALETTE[identity % len(PALETTE)]

    def button(self, rect: Rect, label: str, action: Callable[[], None], *, active: bool = False) -> None:
        c = self.canvas
        c.fill(rect, (43, 81, 88) if active else PANEL)
        c.outline(rect, ACCENT if active else BORDER)
        c.label(label, rect[0] + rect[2] / 2, rect[1] + 5, TEXT, 14, center=True)
        self.buttons.append(Button(rect, action))

    def center(self, point: Position) -> Point:
        x, y, w, h = self.view.tile_rect(point)
        return x + w / 2, y + h / 2

    def display_rect(self, pose: ResidentPose) -> Rect:
        x, y, w, h = pose.bounds
        ox, oy = self.view.origin
        cell = self.view.cell
        return ox + x * cell, oy + y * cell, w * cell, h * cell

    def draw_map(self) -> None:
        c = self.canvas
        c.clip(self.view.rect)
        c.fill(self.view.rect, INSET)
        ox, oy = self.view.origin
        width, height = self.scene.base.shape
        cell = self.view.cell
        c.renderer.copy(self.floor_texture, dest=(ox, oy, width * cell, height * cell))
        person = self.person
        if self.show_novelty and self.variant:
            env = self.scene.environment
            for room, data in self.scene.furnished.architecture.analysis.rooms.items():
                n = room_novelty(person, room, self.simulation.time, env)
                color = (round(45 + 200*n), round(95 + 92*n), round(190 - 125*n))
                for tile in data.tiles:
                    c.translucent(self.view.tile_rect(tile), color)
                if cell >= 13 and room in env.room_destinations:
                    x, y = self.center(env.room_destinations[room][0])
                    c.label(f"{room}: {n:.2f}", x, y, TEXT, 12, center=True)
        poses = resident_poses(self.scene.furnished.rooms, self.simulation.people)
        if self.show_path and person.plan is not None and poses[person.id].sprite == "standing":
            path = [person.position, *person.path]
            for first, second in zip(path, path[1:]):
                c.line(self.center(first), self.center(second), GOLD)
            x, y, w, h = self.view.tile_rect(person.plan.position)
            c.outline((x+1, y+1, max(1,w-2), max(1,h-2)), GOLD)
        for resident in self.simulation.people:
            pose = poses[resident.id]
            rect = self.display_rect(pose)
            tint = self.color(resident.id)
            if pose.sprite == "standing":
                c.translucent(rect, tint)
            texture = self.person_textures[pose.sprite]
            texture.color_mod = tint
            c.renderer.copy(texture, dest=rect)
            c.outline(rect, tint)
            if resident.id == self.selected:
                x, y, w, h = rect
                c.outline((x-2, y-2, w+4, h+4), GOLD)
            if cell >= 28:
                x, y, w, h = rect
                c.label(str(resident.id + 1), x+w-3, y-10, tint, 13, center=True)
                if pose.sprite.startswith("sleep"):
                    c.label("z", x+w-6, y+2, TEXT, 12, center=True)
        c.clip(None)

    def target_label(self, person: Inhabitant) -> str:
        goal = person.plan
        if goal is None:
            return "No destination"
        name = self.simulation.people[goal.companion].name if goal.companion is not None else goal.label
        if goal.activity.value == "Walk":
            name = f"room {self.scene.environment.room_at.get(goal.position,0)}"
        return f"{goal.activity.value} · {name} at {goal.position}"

    def draw_inspector(self, x: int, y: int, width: int, height: int) -> None:
        c = self.canvas
        c.fill((x, y, width, height), PANEL)
        c.clip((x, y, width, height))
        left = x+12
        c.label("Inhabitants", left, y+6, TEXT, 18)
        c.label("Click a person or map tile · Tab cycles", left, y+29, MUTED, 12)
        y += 50
        page = self.selected // 6 * 6
        for resident in self.simulation.people[page:page+6]:
            rect = (left, y, width-24, 24)
            if resident.id == self.selected:
                c.fill(rect, INSET)
                c.outline(rect, self.color(resident.id))
            c.fill((left+5, y+6, 12, 12), self.color(resident.id))
            c.label(f"{resident.id+1}  {resident.name}", left+23, y+3, TEXT, 14)
            mode = f"Travel → {resident.plan.activity.value}" if resident.mode == "Travel" and resident.plan else resident.mode
            c.label(mode, left+175, y+3, self.color(resident.id), 14)
            self.buttons.append(Button(rect, partial(self.choose_person, resident.id)))
            y += 26
        person = self.person
        y += 8
        c.label(f"{person.name}  {person.position}  room {self.scene.environment.room_at.get(person.position, 0)}", left, y, GOLD, 16)
        y += 24
        c.label(f"{person.mode} · ready in {(person.ready-self.simulation.time)/MOVE_TICKS:.1f} steps", left, y, TEXT, 13)
        y += 19
        c.label(self.target_label(person), left, y, TEXT, 13, max_width=width-24)
        y += 23
        c.label("Need                  Level     Rate/step   Wt     Pressure", left, y, MUTED, 12)
        y += 20
        for i, (name, value, rate, weight, pressure) in enumerate(zip(
                person.need_names, person.needs, person.growth, person.weights, self.simulation.scoring.pressures(person.needs, person.weights))):
            if not person.present[i]:
                continue
            c.label(name, left, y, TEXT, 13)
            c.fill((left+91, y+3, 60, 13), INSET)
            c.fill((left+91, y+3, 60*value, 13), GOLD if value >= .8 else self.color(person.id))
            c.label(f"{value:.2f}", left+157, y, TEXT, 13)
            c.label(f"{rate/10000:.4f}", left+199, y, MUTED, 12)
            c.label(f"{weight:.2f}", left+258, y, MUTED, 12)
            c.label(f"{pressure:.2f}", left+310, y, TEXT, 13)
            y += 18 if self.variant else 21
        c.label("Pressure: weighted marginal discomfort" if self.scoring != ORIGINAL else "Pressure: original weighted need", left, y, MUTED, 11)
        y += 18
        if self.variant and self.variant.specific:
            absent = [name for i, name in enumerate(person.need_names) if not person.present[i] and name != "Boredom"]
            c.label(f"Curiosity {person.curiosity_strength:.2f} · absent: {', '.join(absent) or 'none'}", left, y, MUTED, 11)
            y += 15
        c.label("Habituation by activity", left, y, TEXT, 14)
        y += 22
        for index, (activity, value) in enumerate(zip(ACTIVITIES, person.habituation.values_at(self.simulation.time, self.config))):
            column = left + index * (width-24) / len(ACTIVITIES)
            c.label(f"{activity.value}", column, y, MUTED, 12)
            c.fill((column, y+18, 57, 8), INSET)
            c.fill((column, y+18, 57*value, 8), GOLD)
            c.label(f"{value:.2f}", column, y+29, TEXT, 12)
        y += 48 if self.variant else 53
        c.label("Last decision · best available per activity", left, y, TEXT, 14)
        y += 22
        if person.decision is not None:
            c.label(f"t={person.decision_tick/MOVE_TICKS:.1f}  |  {person.decision.unavailable} unavailable, {person.decision.unreachable} unreachable", left, y, MUTED, 12, max_width=width-24)
            y += 18
            baseline = person.decision.baseline_chosen.opportunity
            baseline_label = baseline.activity.value if baseline else "Idle"
            c.label(f"Without habituation: {baseline_label} · {person.decision.baseline_chosen.baseline_utility:+.3f}", left, y, MUTED, 12)
            y += 17
            chosen = person.decision.chosen
            if chosen.opportunity is not None:
                benefits = chosen.benefits or contributions(person.decision.needs, person.weights, chosen.opportunity,
                                                           chosen.effectiveness, self.scoring)
                if self.variant:
                    c.label(f"Activity {sum(benefits):+.3f}  Exercise {chosen.exercise:+.3f}  Novelty {chosen.curiosity:+.3f}",
                            left, y, TEXT, 12)
                    if any(benefits):
                        y += 14
                        c.label(" ".join(f"{name[:3]} {value:.2f}" for name,value in zip(person.need_names,benefits) if value > 0),
                                left,y,MUTED,11,max_width=width-24)
                else:
                    c.label("Benefits H/F/B/L: " + " / ".join(f"{b:.3f}" for b in benefits), left, y, TEXT, 12)
                y += 16
                c.label(f"Travel −{chosen.steps*TRAVEL_COST:.3f}  =  {chosen.utility:+.3f}", left, y, TEXT, 12)
            else:
                c.label(f"Idle fixed utility {chosen.utility:+.3f}", left, y, TEXT, 12)
                y += 16
            y += 16
            c.label("Adjusted / baseline  ·  steps", x+width-178, y, MUTED, 11)
            y += 16
            for index, alternative in enumerate(person.decision.alternatives):
                goal = alternative.opportunity
                if goal is None:
                    label = "Idle"
                else:
                    target = self.simulation.people[goal.companion].name if goal.companion is not None else goal.label
                    if goal.activity.value == "Walk":
                        target = f"room {self.scene.environment.room_at.get(goal.position,0)}"
                    label = f"{goal.activity.value}: {target}"
                c.label(label, left, y, GOLD if index == 0 else TEXT, 12, max_width=width-180)
                c.label(f"{alternative.utility:+.3f} / {alternative.baseline_utility:+.3f}  {alternative.steps:2d}m", x+width-166, y, GOLD if index == 0 else MUTED, 12)
                y += 17
        else:
            c.label("Waiting for first decision", left, y, MUTED, 13)
        c.clip(None)

    def draw(self, *, present: bool = True) -> None:
        c = self.canvas
        width, height = c.renderer.output_size
        self.buttons.clear()
        c.fill((0, 0, width, height), BG)
        c.label("Household Lab", 12, 7, TEXT, 22)
        c.label(f"{self.simulation.time/MOVE_TICKS:,.1f} movement units   ·   {self.simulation.actions:,} events", 200, 12, MUTED, 14, max_width=width-740)
        self.button((width-535, 5, 164, 29), f"{self.variant.name if self.variant else 'legacy'} (V)", self.change_variant, active=self.variant is not None)
        self.button((width-365, 5, 140, 29), f"{self.scoring.name} (U)", self.change_scoring, active=self.scoring != ORIGINAL)
        self.button((width-219, 5, 206, 29), f"{self.config.name}  (H)", self.change_configuration, active=self.config.enabled)
        self.button((12, 38, 88, 29), "Pause" if self.playing else "Play", self.toggle_play, active=self.playing)
        self.button((106, 38, 65, 29), "Step", self.single_step)
        self.button((177, 38, 30, 29), "−", partial(self.change_speed, -1))
        c.label(f"{SPEEDS[self.speed_index]} steps/s", 216, 44, TEXT, 13)
        self.button((307, 38, 30, 29), "+", partial(self.change_speed, 1))
        self.button((344, 38, 78, 29), "Restart", self.reload)
        self.button((429, 38, 54, 29), "Fit", self.fit)
        self.button((490, 38, 72, 29), "Path", self.toggle_path, active=self.show_path)
        c.label("Seed", 580, 44, MUTED, 14)
        self.button((621, 38, 115, 29), self.seed_text or "…", self.edit_seed, active=self.focus)
        self.button((742, 38, 37, 29), "Go", self.reload)
        self.button((793, 38, 30, 29), "−", partial(self.change_floor, -1))
        c.label(f"Floor {self.floor}", 829, 44, TEXT, 14)
        self.button((902, 38, 30, 29), "+", partial(self.change_floor, 1))
        if self.variant:
            self.button((938,38,104,29), "Novelty (N)", self.toggle_novelty, active=self.show_novelty)
        if self.error:
            c.label(self.error, 12, 69, (255, 125, 132), 12, max_width=width-24)
        sidebar = 390
        top, log_height = 82, 115
        self.view.rect = (8, top, max(1, width-sidebar-24), max(1, height-top-log_height-8))
        self.draw_map()
        self.draw_inspector(width-sidebar-8, top, sidebar, height-top-8)
        y = height-log_height
        c.fill((8, y, width-sidebar-24, log_height-8), PANEL)
        c.label("Recent events", 18, y+4, TEXT, 14)
        for index, event in enumerate(list(self.simulation.events)[-4:]):
            c.label(event, 18, y+24+index*18, MUTED, 13, max_width=width-sidebar-44)
        if present:
            c.renderer.present()

    def pixels(self, x: float, y: float) -> Point:
        w, h = self.window.size
        rw, rh = self.canvas.renderer.output_size
        return x*rw/max(1, w), y*rh/max(1, h)

    def click(self, point: Point) -> None:
        self.stop_focus()
        for button in reversed(self.buttons):
            if contains(button.rect, point):
                button.action()
                return
        if not contains(self.view.rect, point):
            return
        poses = resident_poses(self.scene.furnished.rooms, self.simulation.people)
        for person in reversed(self.simulation.people):
            if contains(self.display_rect(poses[person.id]), point):
                self.selected = person.id
                return

    def key(self, key: events.KeySym) -> None:
        if self.focus:
            if key == events.KeySym.RETURN:
                self.reload()
            elif key == events.KeySym.ESCAPE:
                self.seed_text = str(self.seed)
                self.stop_focus()
            elif key in (events.KeySym.BACKSPACE, events.KeySym.DELETE):
                self.seed_text = "" if self.replace_text or key == events.KeySym.DELETE else self.seed_text[:-1]
                self.replace_text = False
            return
        if key == events.KeySym.SPACE:
            self.toggle_play()
        elif key == events.KeySym.RIGHT:
            self.single_step()
        elif key in (events.KeySym.PLUS, events.KeySym.EQUALS, events.KeySym.KP_PLUS):
            self.change_speed(1)
        elif key in (events.KeySym.MINUS, events.KeySym.KP_MINUS):
            self.change_speed(-1)
        elif key == events.KeySym.R:
            self.reload()
        elif key == events.KeySym.F:
            self.fit()
        elif key == events.KeySym.P:
            self.toggle_path()
        elif key == events.KeySym.V:
            self.change_variant()
        elif key == events.KeySym.N:
            self.toggle_novelty()
        elif key == events.KeySym.U:
            self.change_scoring()
        elif key == events.KeySym.H:
            self.change_configuration()
        elif key == events.KeySym.TAB:
            self.choose_person(self.selected+1)
        elif key == events.KeySym.PAGEUP:
            self.change_floor(1)
        elif key == events.KeySym.PAGEDOWN:
            self.change_floor(-1)

    def event(self, event: events.Event) -> bool:
        if isinstance(event, events.Quit) or (isinstance(event, events.WindowEvent) and event.type == "WindowClose"):
            return False
        if isinstance(event, events.KeyDown) and not event.repeat:
            self.key(event.sym)
        elif isinstance(event, events.TextInput) and self.focus:
            value = "".join(ch for ch in event.text if ch.isascii() and ch.isdigit())
            self.seed_text = (("" if self.replace_text else self.seed_text) + value)[:10]
            self.replace_text = False
        elif isinstance(event, events.MouseButtonDown):
            point = self.pixels(*event.position)
            if event.button == events.MouseButton.LEFT:
                self.click(point)
            elif event.button in (events.MouseButton.RIGHT, events.MouseButton.MIDDLE) and contains(self.view.rect, point):
                self.pan_from = point
        elif isinstance(event, events.MouseMotion) and self.pan_from is not None:
            point = self.pixels(*event.position)
            self.view.pan_x += point[0] - self.pan_from[0]
            self.view.pan_y += point[1] - self.pan_from[1]
            self.pan_from = point
        elif isinstance(event, events.MouseButtonUp):
            self.pan_from = None
        elif isinstance(event, events.MouseWheel):
            point = self.pixels(*event.position)
            if contains(self.view.rect, point):
                self.view.zoom_at(*point, 1.18**(-event.y if event.flipped else event.y))
        return True


def run_viewer(seed: int, floor: int, population: int, screenshot: Path | None, at: int,
               config: HabituationConfig = BASELINE, scoring: Scoring = ORIGINAL, variant: Variant | None = None) -> None:
    window = new_window(1280, 850, title="Household Lab", flags=lib.SDL_WINDOW_RESIZABLE)
    window.min_size = (1050, 780)
    renderer = new_renderer(window, vsync=True)
    lab = Lab(window, Canvas(renderer), seed, floor, population, config, scoring, variant)
    if screenshot is not None:
        lab.simulation.advance_to(at * MOVE_TICKS)
        lab.draw(present=False)
        Image.fromarray(renderer.read_pixels(format="RGB")).save(screenshot)
        return
    running, redraw = True, True
    previous = monotonic()
    try:
        while running:
            for event in events.get():
                if not lab.event(event):
                    running = False
                redraw = True
            now = monotonic()
            redraw = lab.tick(now-previous) or redraw
            previous = now
            if redraw:
                lab.draw()
                redraw = False
            sleep(.015)
    finally:
        lab.stop_focus()
