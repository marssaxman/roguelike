"""Immediate danger and local escape choices on the ordinary household route field."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterator

import numpy as np
from numpy.typing import NDArray

from actions import ORDINARY_ACTION_TICKS
from household.environment import Routes
from maze.basemap import Position
from perception import can_see, sight_field

if TYPE_CHECKING:
    from entity import Actor


SAFE_DISTANCE = 8
ESCAPE_STEPS = 10
FEAR_WEIGHT = 10.
APPROACH_PENALTY = 3.
ADJACENT_PENALTY = 1.
RETURN_RADIUS = 3
MEMORY_TICKS = 600


def distance(a: Position, b: Position) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


@dataclass(frozen=True)
class Threat:
    name: str
    position: Position
    visible: NDArray[np.bool_]

    def danger(self, point: Position) -> float:
        if not self.visible[point]:
            return 0.
        return max(0., (SAFE_DISTANCE - distance(self.position, point)) / (SAFE_DISTANCE - 1))

    def safety(self, origin: Position, path: list[Position]) -> float:
        """Credit cover or separation once, and discount routes that approach the threat."""
        start = distance(self.position, origin)
        distances = [distance(self.position, p) for p in path]
        closest = min(distances, default=start)
        destination = path[-1] if path else origin
        return (FEAR_WEIGHT * (self.danger(origin) - self.danger(destination))
                - APPROACH_PENALTY * max(0, start - closest)
                - ADJACENT_PENALTY * distances.count(1))


def return_risk(position: Position, path: list[Position]) -> float:
    """Avoid immediately doubling back past a recently seen aggressor."""
    nearest = min((distance(position, p) for p in path), default=SAFE_DISTANCE)
    return APPROACH_PENALTY * max(0, RETURN_RADIUS + 1 - nearest)


def perceive(actor: Actor) -> Threat | None:
    """Use personal enmities, excluding a cat's general interest in prey."""
    floor = actor.gamemap
    player = floor.engine.player
    origin = actor.x, actor.y
    enemies = (*actor.hostile_actors, player) if actor.hostile_to_player else actor.hostile_actors
    if not enemies:
        return None
    nearby = (other for other in enemies if can_see(actor, other)
              and distance(origin, (other.x, other.y)) < SAFE_DISTANCE)
    enemy = min(nearby, key=lambda other: (distance(origin, (other.x, other.y)), other.schedule_id), default=None)
    if enemy is None:
        return None
    visible = floor.visible if enemy is player else sight_field(enemy)
    return Threat(enemy.name, (enemy.x, enemy.y), visible)


def refuges(routes: Routes, reserved: set[Position]) -> Iterator[tuple[Position, int]]:
    """Consider only reachable, unreserved floor within a short journey."""
    limit = ESCAPE_STEPS * routes.actor.action_duration(ORDINARY_ACTION_TICKS)
    distances = routes.distances
    for x, y in np.argwhere((distances > 0) & (distances <= limit)):
        point = int(x), int(y)
        if point not in reserved and point not in routes.floor.door_at:
            yield point, int(distances[point])
