"""Check generated tower geometry and report floor measurements."""

import argparse
from collections import Counter, deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
import multiprocessing
from statistics import mean
import sys
import traceback
from typing import TypeVar

import numpy as np

from generation_seeds import GENERATOR_REVISION, GenerationSeeds, Stream, parse_seed
from .basemap import BaseMap, Position, Tile
from .create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from .towermap import TowerMap


SEED_TIMEOUT = 10
Node = TypeVar("Node")


class AuditError(ValueError):
    """A generated floor violated an architectural invariant."""


@dataclass(frozen=True)
class FloorMeasurements:
    room_sizes: Counter[tuple[int, int]]
    route_rooms: int
    route_moves: int
    junctions: int
    loops: int
    overhang_tiles: int


def _distances(start: Node, neighbors: Callable[[Node], Iterable[Node]]) -> dict[Node, int]:
    distances = {start: 0}
    pending = deque([start])
    while pending:
        node = pending.popleft()
        for neighbor in neighbors(node):
            if neighbor not in distances:
                distances[neighbor] = distances[node] + 1
                pending.append(neighbor)
    return distances


def _tile_at(floor: BaseMap, position: Position) -> Tile:
    x, y = position
    width, height = floor.shape
    return floor.tiles[x, y] if 0 <= x < width and 0 <= y < height else Tile.VOID


def _check_entrance(floor: BaseMap, door: Position) -> Position:
    entry = floor.entry
    if _tile_at(floor, door) != Tile.WALL:
        raise AuditError(f"floor 1 door {door} must be in an exterior wall")
    x, y = door
    if entry not in ((x, y + 1), (x, y - 1)) or entry is None or _tile_at(floor, entry) != Tile.FLOOR:
        raise AuditError(f"floor 1 entry {entry} must be just inside the door {door}")
    outside = x, 2 * y - entry[1]
    if _tile_at(floor, outside) != Tile.VOID:
        raise AuditError(f"floor 1 door {door} must face the void opposite its entry {entry}")
    return entry


def _measure_floor(
    floor: BaseMap, number: int, arrival: Position, *, summit: bool, overhang_tiles: int,
) -> FloorMeasurements:
    rooms = {room.id: room for room in floor.rooms}
    room_at = {position: room.id for room in floor.rooms for position in room.tiles()}
    if arrival not in room_at:
        raise AuditError(f"floor {number} arrival {arrival} has no room")
    arrival_room = room_at[arrival]
    edges = {room_id: room.connection_ids() for room_id, room in rooms.items()}
    for room_id, neighbors in edges.items():
        for neighbor in neighbors:
            if room_id not in edges.get(neighbor, ()):
                raise AuditError(f"floor {number} room {room_id} has a one-way connection to room {neighbor}")
    room_distance = _distances(arrival_room, edges.__getitem__)
    if unreachable := rooms.keys() - room_distance.keys():
        raise AuditError(f"floor {number} rooms {sorted(unreachable)} are unreachable from room {arrival_room}")

    if summit:
        degrees = sorted(map(len, edges.values()))
        if degrees != [1, 1, 2]:
            raise AuditError(f"floor {number} lair has room degrees {degrees}, expected a three-room chain")
        if len(edges[arrival_room]) != 1:
            raise AuditError(f"floor {number} stair at {arrival} enters middle room {arrival_room} of the lair")
        destination_room = max(room_distance, key=room_distance.__getitem__)
        destinations = rooms[destination_room].tiles()
    else:
        if floor.exit not in room_at:
            raise AuditError(f"floor {number} upward stair {floor.exit} has no room")
        destination_room = room_at[floor.exit]
        destinations = frozenset((floor.exit,))

    walkable = {
        (int(x), int(y)) for x, y in np.argwhere((floor.tiles == Tile.FLOOR) | (floor.tiles == Tile.DOOR))
    }

    def moves(position: Position) -> Iterator[Position]:
        x, y = position
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                neighbor = x + dx, y + dy
                if neighbor in walkable:
                    yield neighbor

    tile_distance = _distances(arrival, moves)
    if unreachable_tiles := walkable - tile_distance.keys():
        point = min(unreachable_tiles)
        raise AuditError(f"floor {number} tile {point} is unreachable from landing {arrival}")
    if not destinations.issubset(tile_distance):
        raise AuditError(f"floor {number} room {destination_room} is unreachable on foot from {arrival}")

    sizes: Counter[tuple[int, int]] = Counter()
    for room in floor.rooms:
        xs, ys = zip(*room.tiles())
        width, height = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        sizes[min(width, height), max(width, height)] += 1
    return FloorMeasurements(
        sizes,
        room_distance[destination_room] + 1,
        min(tile_distance[point] for point in destinations),
        sum(len(neighbors) >= 3 for neighbors in edges.values()),
        sum(map(len, edges.values())) // 2 - len(rooms) + 1,
        overhang_tiles,
    )


def audit_tower(base_tower: TowerMap) -> list[FloorMeasurements]:
    """Check the normal game tower and measure each floor from its arrival."""
    floors = base_tower.levels
    if len(floors) != TOWER_STORIES:
        raise AuditError(f"expected {TOWER_STORIES} floors, got {len(floors)}")
    for number, floor in enumerate(floors, start=1):
        if floor.shape != TOWER_SHAPE:
            raise AuditError(f"floor {number} shape {floor.shape} differs from {TOWER_SHAPE}")

    arrivals = [_check_entrance(floors[0], base_tower.exterior_door)]
    overhangs = [0]
    for upper_number, (lower, upper) in enumerate(zip(floors, floors[1:]), start=2):
        stair = upper.entry
        if (
            stair is None or stair != lower.exit
            or _tile_at(lower, stair) != Tile.FLOOR or _tile_at(upper, stair) != Tile.FLOOR
        ):
            raise AuditError(f"floors {upper_number - 1} and {upper_number} have invalid stair landings {lower.exit} and {stair}")
        arrivals.append(stair)
        unsupported = (lower.tiles == Tile.VOID) & ((upper.tiles == Tile.FLOOR) | (upper.tiles == Tile.DOOR))
        if unsupported.any():
            x, y = map(int, np.argwhere(unsupported)[0])
            raise AuditError(f"floor {upper_number} walkable tile {(x, y)} has void on floor {upper_number - 1} below it")
        overhangs.append(int(np.count_nonzero((lower.tiles == Tile.VOID) & (upper.tiles == Tile.WALL))))

    if floors[-1].exit is not None:
        raise AuditError(f"floor {len(floors)} lair has an unexpected upward stair at {floors[-1].exit}")
    return [
        _measure_floor(floor, number, arrival, summit=number == len(floors), overhang_tiles=overhang)
        for number, (floor, arrival, overhang) in enumerate(zip(floors, arrivals, overhangs), start=1)
    ]


def audit_seed(seed: int) -> list[FloorMeasurements]:
    rng = GenerationSeeds(seed).rng(Stream.GEOMETRY)
    return audit_tower(tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, rng))


def _report(samples: Sequence[list[FloorMeasurements]]) -> None:
    print("Floor | Avg rooms | Common room sizes (count) | Route rooms | Route moves | Junctions | Loops | Overhanging walls")
    for number, floor_samples in enumerate(zip(*samples), start=1):
        sizes: Counter[tuple[int, int]] = Counter()
        for floor in floor_samples:
            sizes.update(floor.room_sizes)
        common = ", ".join(f"{w}×{h} ({count})" for (w, h), count in sizes.most_common(3))
        print(
            f"{number:>5} | {sizes.total() / len(floor_samples):>9.1f} | {common:<25} | "
            f"{mean(f.route_rooms for f in floor_samples):>11.1f} | {mean(f.route_moves for f in floor_samples):>11.1f} | "
            f"{mean(f.junctions for f in floor_samples):>9.1f} | {mean(f.loops for f in floor_samples):>5.1f} | "
            f"{sum(f.overhang_tiles for f in floor_samples):>14}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=parse_seed, help="audit one tower seed (default: seeds 1 through 100)")
    args = parser.parse_args()
    seeds = range(1, 101) if args.seed is None else (args.seed,)
    samples: list[list[FloorMeasurements]] = []
    failures = 0
    print(f"Generation {GENERATOR_REVISION}, {TOWER_SHAPE[0]}×{TOWER_SHAPE[1]}, "
          f"box size {TOWER_BOX_SIZE}, {TOWER_STORIES} floors", flush=True)
    # A worker can be terminated even if a generation attempt never returns.
    with multiprocessing.get_context("spawn").Pool(1) as pool:
        for seed in seeds:
            try:
                samples.append(pool.apply_async(audit_seed, (seed,)).get(timeout=SEED_TIMEOUT))
            except multiprocessing.TimeoutError:
                print(f"Tower seed {seed} timed out after {SEED_TIMEOUT} seconds.", file=sys.stderr)
                return 1
            except AuditError as exc:
                print(f"Tower seed {seed} failed ({exc}).", file=sys.stderr)
                failures += 1
            except Exception as exc:
                print(f"Generation or audit failed for tower seed {seed}.", file=sys.stderr)
                traceback.print_exception(exc)
                return 1
    if len(seeds) == 1 and not failures:
        print(f"Tower seed {seeds[0]} passed.")
    else:
        print(f"Seeds {seeds[0]}–{seeds[-1]}: {len(samples)} passed, {failures} failed.")
    if samples:
        _report(samples)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
