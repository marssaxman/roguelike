"""Activity intentions and reachable room affordances."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from floor_analysis import SIDES
from furnishing.circulation import endpoints
from furnishing.model import FurnishingFloor, Kind, Placement
from furnishing.geometry import nearby_steps, occupied_tiles
from furnishing.use import UseAvailability, ordinary_availability
from maze.basemap import Position

ACTIVITIES = ("cooking", "eating", "reading", "writing", "sleeping", "bathing", "lounging", "storage")
ActivityVector = tuple[float, float, float, float, float, float, float, float]
ActivityDemand = ActivityVector | tuple[float, float, float, float]


def activity_vector(demand: ActivityDemand) -> ActivityVector:
    if len(demand) == 4:
        return (*demand, 0., 0., 0., 0.)
    return demand


UseT = TypeVar("UseT", bound=UseAvailability)


@dataclass(frozen=True)
class Affordances(Generic[UseT]):
    uses: dict[int, UseT]
    chairs: frozenset[Position]
    preparation: dict[int, tuple[int, ...]]
    reading: dict[int, tuple[Position, ...]]
    tables: dict[int, tuple[Position, ...]]
    desks: dict[int, tuple[Position, ...]]
    reachable_clear: int


def room_affordances(floor: FurnishingFloor, room_id: int,
                     furnishings: Sequence[Placement]) -> Affordances[UseAvailability]:
    """Measure reachable furniture and activity positions in the room."""
    room = floor.analysis.rooms[room_id]
    local = tuple(p for p in furnishings if p.site.room_id == room_id)
    occupied = {tile: p for p in local for tile in occupied_tiles(p.site)}
    required = endpoints(floor, room)
    clear = room.tiles - occupied.keys()
    bits = floor.room_bits[room_id]
    mask = bits.all_mask & ~bits.encode(occupied.keys() & room.tiles)
    root = bits.bits.get(min(required), 0) if required else 0
    component = bits.component(mask, root)
    reached = clear if component == mask else bits.decode(component)
    uses = {item.offering.id: ordinary_availability(floor, item, occupied, reached) for item in local}
    return collect_affordances(local, uses, reached)


def collect_affordances(local: Sequence[Placement], uses: dict[int, UseT],
                        reached: frozenset[Position]) -> Affordances[UseT]:
    """Derive activity associations from previously evaluated interaction positions."""
    by_kind: dict[Kind, list[int]] = {kind: [] for kind in Kind}
    for item in local:
        by_kind[item.offering.kind].append(item.offering.id)
    chairs = frozenset(tile for identity in by_kind[Kind.CHAIR] for tile in uses[identity].seated)
    preparation = {}
    for identity in by_kind[Kind.RANGE]:
        distances = nearby_steps(tuple(uses[identity].standing), reached) if by_kind[Kind.WORKTABLE] else {}
        preparation[identity] = tuple(t for t in by_kind[Kind.WORKTABLE]
                                      if uses[t].standing & distances.keys())
    reading = {}
    for identity in by_kind[Kind.BOOKCASE]:
        distances = nearby_steps(tuple(uses[identity].standing), reached) if chairs else {}
        reading[identity] = tuple(sorted((x, y) for x, y in chairs
                                  if any(distances.get((x+dx,y+dy), 6) < 5 for _,dx,dy in SIDES)))
    tables = {identity: tuple(sorted(uses[identity].seated)) for identity in by_kind[Kind.WORKTABLE]}
    desks = {identity: tuple(sorted(uses[identity].seated)) for identity in by_kind[Kind.DESK]}
    return Affordances(uses, chairs, preparation, reading, tables, desks, len(reached))
