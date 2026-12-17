"""Assemble console fonts and draw combat effects."""

from dataclasses import dataclass

import numpy as np
import tcod
from numpy.typing import NDArray

from art_pack import COOZ, FRAME_OVERRIDES, ODDBALL, Sprite, load_font
from components.appearance import Appearance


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
