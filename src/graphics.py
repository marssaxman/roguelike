"""Assemble console fonts and draw transient map effects."""

from dataclasses import dataclass
from enum import Enum

import numpy as np
import tcod
from numpy.typing import NDArray

from art_pack import COOZ, FRAME_OVERRIDES, ODDBALL, Frame, Sprite, load_atlas, load_font
from components.appearance import Appearance


class AlarmEffect(Enum):
    """Wall-clock lifetimes in seconds."""
    REACTION = 0.36
    WARNING = 0.52


ALARM_GOLD = (255, 218, 62)
WAVE_EDGE = (91, 53, 15, 200)
REACTION_HOLD = 0.08
WAVE_DELAY = 0.16
WAVE_RADIUS = (0.56, 1.375)  # Displayed tile widths.


def alarm_outline(frame: Frame) -> NDArray[np.uint8]:
    """Trace the transparent pixels just outside one source sprite."""
    size = frame.sheet.cell_px
    row, column = divmod(frame.cell, frame.sheet.columns)
    atlas = load_atlas(frame.sheet)
    alpha = atlas[row * size:(row + 1) * size, column * size:(column + 1) * size, 3]
    body = np.pad(alpha > 0, 1)
    neighbors = np.zeros_like(body)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            neighbors |= np.roll(body, (dy, dx), axis=(0, 1))
    pixels = np.zeros((*body.shape, 4), dtype=np.uint8)
    pixels[neighbors & ~body] = (*ALARM_GOLD, 255)
    return pixels


def warning_arcs(radius: int, thickness: int) -> NDArray[np.uint8]:
    """Two short, opposing arcs in a transparent square."""
    y, x = np.ogrid[-radius - 1:radius + 2, -radius - 1:radius + 2]
    distance = x * x + y * y
    sides = np.abs(y) <= radius * 0.65
    arc = sides & ((radius - thickness) ** 2 < distance) & (distance <= radius ** 2)
    edge = sides & ((radius - thickness - 1) ** 2 < distance) & (distance <= (radius + 1) ** 2)
    pixels = np.zeros((*arc.shape, 4), dtype=np.uint8)
    pixels[edge] = WAVE_EDGE
    pixels[arc] = (*ALARM_GOLD, 255)
    return pixels


def animate(appearance: Appearance, sprite: Sprite, elapsed_ms: float) -> None:
    if len(sprite.frames) > 1:
        appearance.frame_elapsed_ms += elapsed_ms
        if appearance.frame_elapsed_ms >= sprite.frame_ms:
            appearance.frame_elapsed_ms = 0.0
            appearance.frame = (appearance.frame + 1) % len(sprite.frames)


def build_ui_tileset() -> tcod.tileset.Tileset:
    """Assemble the font and border glyphs used by the interface."""
    tileset = load_font(COOZ)
    oddball = load_font(ODDBALL)
    tileset += {
        ord(target): oddball[ord(source)]
        for target, source in FRAME_OVERRIDES
        if ord(source) in oddball
    }

    return tileset


@dataclass(frozen=True)
class CombatMarker:
    dx: int
    dy: int
    hit: bool
    frame: int


def combat_tint(markers: list[CombatMarker]) -> tuple[tuple[int, int, int], float]:
    hit_frames = [marker.frame for marker in markers if marker.hit]
    if hit_frames:
        tint = (255, 73, 27)
        strength = 0.4 if min(hit_frames) == 0 else 0.15
    else:
        tint = (56, 119, 255)
        strength = 0.28 if any(marker.frame == 0 for marker in markers) else 0.12
    return tint, strength


def paint_combat_marker(pixels: NDArray[np.uint8], marker: CombatMarker) -> None:
    height, width = pixels.shape[:2]
    distance = 4 + marker.frame
    x = width // 2 + distance * marker.dx
    y = height // 2 + distance * marker.dy
    if marker.hit:
        radius = 2 - marker.frame
        spark = (255, 245, 184, 255) if marker.frame == 0 else (255, 167, 82, 255)
        pixels[y, x - radius:x + radius + 1] = spark
        pixels[y - radius:y + radius + 1, x] = spark
    else:
        offsets = np.arange(-3 + marker.frame, 4 - marker.frame)
        streak_x = x - marker.dy * offsets
        streak_y = y + marker.dx * offsets
        streak = (212, 251, 255, 255) if marker.frame == 0 else (153, 220, 255, 255)
        backing = (57, 129, 255, 255) if marker.frame == 0 else (49, 95, 184, 255)
        pixels[streak_y - 2 * marker.dy, streak_x - 2 * marker.dx] = (24, 36, 79, 255)
        pixels[streak_y - marker.dy, streak_x - marker.dx] = backing
        pixels[streak_y - marker.dy, streak_x] = backing
        pixels[streak_y, streak_x - marker.dx] = backing
        pixels[streak_y, streak_x] = streak
