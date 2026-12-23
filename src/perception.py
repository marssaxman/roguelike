"""Terrain-based sight between actors, independent of hostile disposition."""
from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray
from tcod import libtcodpy
from tcod.map import compute_fov

if TYPE_CHECKING:
    from entity import Actor


def sight_field(observer: Actor) -> NDArray[np.bool_]:
    """Actual terrain visibility from this actor, including non-player witnesses."""
    return compute_fov(observer.gamemap.transparent, (observer.x, observer.y), radius=0,
                       algorithm=libtcodpy.FOV_SYMMETRIC_SHADOWCAST)


def can_see(observer: Actor, subject: Actor) -> bool:
    if not observer.is_alive or not subject.is_alive or not hasattr(observer, "parent"):
        return False
    floor = observer.gamemap
    if observer not in floor.entities or subject not in floor.entities:
        return False
    # The production symmetric-shadowcast player field is already available.
    # Reuse the historical reciprocal test for player encounters.
    player = floor.engine.player
    if floor is getattr(floor.engine, "game_map", None):
        if subject is player:
            return bool(floor.visible[observer.x, observer.y])
        if observer is player:
            return bool(floor.visible[subject.x, subject.y])
    visible = sight_field(observer)
    return bool(visible[subject.x, subject.y])
