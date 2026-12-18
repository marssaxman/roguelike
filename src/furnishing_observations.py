"""Measurements of experimental layouts, independent of placement weights."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from furnishing_experiment import ExperimentFloor, Kind, Layout, _room_relation, _walk
from maze.basemap import Position


@dataclass(frozen=True)
class LayoutSummary:
    area: int
    offered: Counter[Kind]
    placed: Counter[Kind]
    skips: Counter[tuple[Kind, str]]
    blockers: int
    rooms: tuple[tuple[int, int, int], ...]  # ID, occupied cells, interior area.
    missing_required: tuple[Position, ...]
    isolated_free: int

    @property
    def occupancy(self) -> float:
        return sum(self.placed.values()) / self.area


def walkable_after(floor: ExperimentFloor, layout: Layout) -> frozenset[Position]:
    return floor.walkable - {item.site.position for item in layout.placements if item.offering.kind is not Kind.CHAIR}


def summarize(floor: ExperimentFloor, layout: Layout) -> LayoutSummary:
    walkable = walkable_after(floor, layout)
    reached, _ = _walk(floor.analysis.arrival, walkable)
    required = floor.landings | floor.approaches | frozenset(floor.lane) | frozenset(
        item.site.working_face for item in layout.placements
    )
    occupied_by_room = Counter(item.site.room_id for item in layout.placements)
    rooms = tuple((room_id, occupied_by_room[room_id], len(room.tiles))
                  for room_id, room in sorted(floor.analysis.rooms.items()))
    isolated = sum(len((room.tiles & walkable) - reached.keys()) for room in floor.analysis.rooms.values())
    return LayoutSummary(
        sum(area for _, _, area in rooms),
        Counter(decision.draw.offering.kind for decision in layout.decisions),
        Counter(item.offering.kind for item in layout.placements),
        Counter((decision.draw.offering.kind, decision.skip_reason or "Unknown reason")
                for decision in layout.decisions if decision.selected is None),
        sum(item.offering.kind is not Kind.CHAIR for item in layout.placements),
        rooms, tuple(sorted(required - reached.keys())), isolated,
    )


@dataclass(frozen=True)
class NearestCell:
    sources: int
    targets: int
    distances: tuple[int, ...]
    same_room: int
    connected_room: int


def nearest_matrix(floor: ExperimentFloor, layout: Layout) -> dict[tuple[Kind, Kind], NearestCell]:
    """Directional nearest working-face distances. Stream one flood fill per source."""
    by_kind = {kind: [item for item in layout.placements if item.offering.kind is kind] for kind in Kind}
    walkable = walkable_after(floor, layout)
    distances: dict[tuple[Kind, Kind], list[int]] = defaultdict(list)
    same_room: Counter[tuple[Kind, Kind]] = Counter()
    connected: Counter[tuple[Kind, Kind]] = Counter()
    for source in layout.placements:
        reached, _ = _walk(source.site.working_face, walkable)
        for target_kind, targets in by_kind.items():
            candidates = [
                target for target in targets
                if target.offering.id != source.offering.id and target.site.working_face in reached
            ]
            if not candidates:
                continue
            target = min(candidates, key=lambda item: (reached[item.site.working_face], item.offering.id))
            key = source.offering.kind, target_kind
            distances[key].append(reached[target.site.working_face])
            relation = _room_relation(floor.analysis, source.site, target.site)
            if relation == "same room":
                same_room[key] += 1
            elif relation in ("across door", "across passage"):
                connected[key] += 1
    return {
        (source, target): NearestCell(
            len(by_kind[source]), len(by_kind[target]), tuple(distances[source, target]),
            same_room[source, target], connected[source, target],
        )
        for source in Kind for target in Kind
    }


@dataclass(frozen=True)
class Arrangements:
    desk_chairs: dict[int, tuple[int, ...]]
    table_chairs: dict[int, tuple[int, ...]]
    range_steps: dict[int, int | None]
    chair_count: int
    unserved_chairs: tuple[int, ...]

    @property
    def counts(self) -> dict[str, tuple[int, int]]:
        return {
            "Desks with a chair at the working face": (sum(bool(seats) for seats in self.desk_chairs.values()), len(self.desk_chairs)),
            "Worktables with usable adjacent seating": (sum(bool(seats) for seats in self.table_chairs.values()), len(self.table_chairs)),
            "Ranges with a worktable within five steps": (sum(steps is not None and steps <= 5 for steps in self.range_steps.values()), len(self.range_steps)),
            "Chairs serving neither": (len(self.unserved_chairs), self.chair_count),
        }


def measure_arrangements(floor: ExperimentFloor, layout: Layout) -> Arrangements:
    """Count useful seats and preparation positions in the final walkable layout."""
    walkable = walkable_after(floor, layout)
    reached, _ = _walk(floor.analysis.arrival, walkable)
    by_kind = {kind: [item for item in layout.placements if item.offering.kind is kind] for kind in Kind}
    chairs = by_kind[Kind.CHAIR]
    served: set[int] = set()
    desk_chairs: dict[int, tuple[int, ...]] = {}
    table_chairs: dict[int, tuple[int, ...]] = {}
    range_steps: dict[int, int | None] = {}
    for desk in by_kind[Kind.DESK]:
        seats = [chair.offering.id for chair in chairs
                 if chair.site.position == desk.site.working_face and chair.site.position in reached]
        desk_chairs[desk.offering.id] = tuple(seats)
        served.update(seats)
    for table in by_kind[Kind.WORKTABLE]:
        x, y = table.site.position
        seats = [chair.offering.id for chair in chairs
                 if chair.site.room_id == table.site.room_id and chair.site.position in reached
                 and abs(chair.site.position[0] - x) + abs(chair.site.position[1] - y) == 1]
        table_chairs[table.offering.id] = tuple(seats) if table.site.working_face in reached else ()
        served.update(table_chairs[table.offering.id])
    for item in by_kind[Kind.RANGE]:
        range_steps[item.offering.id] = None
        if item.site.working_face not in reached:
            continue
        distances, _ = _walk(item.site.working_face, walkable)
        range_steps[item.offering.id] = min(
            (distances[table.site.working_face] for table in by_kind[Kind.WORKTABLE]
             if table.site.working_face in distances), default=None,
        )
    return Arrangements(desk_chairs, table_chairs, range_steps, len(chairs),
                        tuple(chair.offering.id for chair in chairs if chair.offering.id not in served))


def functional_arrangements(floor: ExperimentFloor, layout: Layout) -> dict[str, tuple[int, int]]:
    return measure_arrangements(floor, layout).counts
