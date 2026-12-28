"""Physical traversal and recovery properties of the existing furnishings."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from furnishing import Kind, Placement
from maze.basemap import Position

if TYPE_CHECKING:
    from game_map import GameMap
    from entity import Actor

CAREFUL_FLOOR_TICKS = 150
LEAVE_FURNITURE_TICKS = 150
FLOOR_RECOVERY_TICKS = 4000
SETTLING_TICKS = 300
MAX_REST_TICKS = 40000


@dataclass(frozen=True)
class Traversal:
    ticks: int
    recovery_ticks: int = FLOOR_RECOVERY_TICKS
    seating: bool = False


TRAVERSAL = {
    Kind.CHAIR: Traversal(175, 2500, True),
    Kind.ARMCHAIR: Traversal(200, 1500, True),
    Kind.SETTEE: Traversal(200, 1500, True),
    Kind.BED: Traversal(200, 1000),
    Kind.WORKTABLE: Traversal(250),
    Kind.DESK: Traversal(250),
}


def profile(item: Placement | None) -> Traversal | None:
    return TRAVERSAL.get(item.offering.kind) if item is not None else None


def occupiable(game_map: GameMap, point: Position) -> bool:
    """Static physical capacity, independent of current activity or other actors."""
    return game_map.in_bounds(*point) and bool(game_map.terrain_walkable[point]) and (
        bool(game_map.walkable[point]) or profile(game_map.furniture_at.get(point)) is not None
    )


def accessible_edge(item: Placement, outside: Position) -> bool:
    # The ordinary chair's recorded working face is the seat itself. Tables
    # and desks can be climbed from any side. Other pieces use their front/
    # side access as defined by placement geometry.
    if item.offering.kind in (Kind.CHAIR, Kind.WORKTABLE, Kind.DESK):
        return outside in item.site.perimeter
    return outside in item.site.interactions


def contact(game_map: GameMap, source: Position, dest: Position) -> bool:
    """Adjacent physical reach allows diagonals between ordinary floor tiles."""
    dx, dy = abs(source[0] - dest[0]), abs(source[1] - dest[1])
    if max(dx, dy) != 1 or not game_map.in_bounds(*dest):
        return False
    first = game_map.furniture_at.get(source)
    second = game_map.furniture_at.get(dest)
    if first is None and second is None:
        return True
    # Furniture transitions are cardinal, even within a footprint. This
    # avoids cutting around walls, backs and adjoining blocked furnishings.
    if dx + dy != 1 or not occupiable(game_map, source) or not occupiable(game_map, dest):
        return False
    if first is second:
        return True
    return (first is None or accessible_edge(first, dest)) and (
        second is None or accessible_edge(second, source)
    )


def step_ticks(
    game_map: GameMap, source: Position, dest: Position, *, careful: bool, ordinary_ticks: int,
) -> int | None:
    """Cost of a legal static step. Entity collision is checked by the caller."""
    if not occupiable(game_map, source) or not occupiable(game_map, dest) or not contact(game_map, source, dest):
        return None
    destination = profile(game_map.furniture_at.get(dest))
    if destination is not None:
        return destination.ticks if careful else None
    if source in game_map.furniture_at:
        return LEAVE_FURNITURE_TICKS
    return CAREFUL_FLOOR_TICKS if careful else ordinary_ticks


def recovery_ticks(game_map: GameMap, point: Position) -> int:
    furnishing = profile(game_map.furniture_at.get(point))
    return furnishing.recovery_ticks if furnishing else FLOOR_RECOVERY_TICKS


def recover_from_wait(actor: Actor, elapsed: int) -> None:
    """Credit elapsed, uninterrupted recovery time at the occupied position."""
    fighter = actor.fighter
    if not actor.is_alive or fighter.hp == fighter.max_hp:
        actor.rest_ticks = 0
        return
    actor.rest_ticks += elapsed
    rate = recovery_ticks(actor.gamemap, (actor.x, actor.y))
    recovered = max(0, actor.rest_ticks - SETTLING_TICKS) // rate
    if recovered:
        fighter.heal(recovered)
        actor.rest_ticks -= recovered * rate
        if fighter.hp == fighter.max_hp:
            actor.rest_ticks = 0
