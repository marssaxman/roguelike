"""Room-scoped placement catalogues and local influence fields."""
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import exp, log
from random import Random

from floor_analysis import RoomAnalysis
from furnishing.model import FurnishingFloor, Kind, Placement
from furnishing.spatial import AFFINITY, SPATIAL
from furnishing.geometry import (BedPose, DIRECTIONS, Pose, SizedOffering, poses_for,
                                 wall_backed, occupied_tiles, required_tiles, interaction_tiles)
from furnishing.connectivity import RoomBits
from maze.basemap import Position

# Offsets of the four rings around a source tile, including the source.
_NEARBY = tuple((dx, dy, abs(dx) + abs(dy))
                for dx in range(-4, 5) for dy in range(-4, 5) if abs(dx) + abs(dy) <= 4)


def ids(mask: int) -> Iterable[int]:
    while mask:
        bit = mask & -mask
        yield bit.bit_length()-1
        mask ^= bit

def anchors_mask(bits: RoomBits, offsets: Iterable[Position], allowed: int | None = None) -> int:
    """Erode the padded room mask by nonnegative rectangular offsets."""
    allowed = bits.all_mask if allowed is None else allowed
    result = bits.all_mask
    for x,y in offsets:
        result &= allowed >> (x+y*bits.stride)
    return result

def lottery(weights: Sequence[float], rng: Random) -> int:
    target = rng.random()*sum(weights)
    for i,weight in enumerate(weights):
        target -= weight
        if target < 0:
            return i
    return max(i for i,w in enumerate(weights) if w>0)

@dataclass(frozen=True, slots=True)
class Candidate:
    anchor: Position
    pose: Pose
    footprint: frozenset[Position]
    center: Position
    base: float

@dataclass
class Partition:
    candidates: list[Candidate]
    occupies: dict[Position,int]
    available: int

    def exclude(self, cells: Iterable[Position]) -> None:
        mask = 0
        for point in cells:
            mask |= self.occupies.get(point,0)
        self.available &= ~mask

class RoomCatalogue:
    def __init__(self, floor: FurnishingFloor, room: RoomAnalysis) -> None:
        self.floor, self.room = floor, room
        self.bits = floor.room_bits[room.id]
        self.lane = frozenset(floor.lane)
        self.protected = (floor.landings | floor.approaches) & room.tiles
        self.unprotected_mask = self.bits.all_mask & ~self.bits.encode(self.protected)
        self.support = {side:self.bits.encode(p for run in room.wall_runs if run.side==side for p in run.tiles)
                        for side in ('north','south','east','west')}
        self.partitions: dict[tuple[Kind,tuple[int,int]],Partition] = {}
        self.placed: list[Placement] = []
        self.occupied: set[Position] = set()
        self.faces: set[Position] = set()
        self.fields: dict[Kind,dict[Position,float]] = {}
        # Distances from an immutable committed footprint are independent
        # of the kind of furniture which will consult the influence field.
        self.distances: dict[frozenset[Position], dict[Position,int]] = {}

    def _distances(self, cells: frozenset[Position]) -> dict[Position,int]:
        if cells not in self.distances:
            distance: dict[Position,int] = {}
            for x, y in cells:
                for dx, dy, d in _NEARBY:
                    point = x + dx, y + dy
                    if point in self.room.tiles and d < distance.get(point, 5):
                        distance[point] = d
            self.distances[cells] = distance
        return self.distances[cells]

    def _influence(self, kind: Kind, field: dict[Position,float], item: Placement) -> None:
        source = item.offering.kind
        cells = occupied_tiles(item.site)
        # Distribute large objects and leave withdrawal space. Shelves
        # tolerate contact with other shelving, and chairs seek surfaces.
        target, neighbor = SPATIAL[kind], SPATIAL[source]
        repel = .9 if target.large else .35
        if neighbor.seat:
            repel *= .3
        if target.shelving and neighbor.shelving:
            repel *= .2
        attraction = AFFINITY.get((kind,source),0.)
        # Iterate only the union of nearby tiles, not the whole room.
        for point,d in self._distances(cells).items():
            field[point] = field.get(point,0.) + attraction*(1-d/5) - repel*(1-d/4)
        if target.seat and neighbor.surface:
            for p in interaction_tiles(item.site)&self.room.tiles:
                field[p]=field.get(p,0.)+2.8

    def influence(self, kind: Kind) -> dict[Position,float]:
        if kind not in self.fields:
            field: dict[Position,float] = {}
            for item in self.placed:
                self._influence(kind,field,item)
            self.fields[kind]=field
        return self.fields[kind]

    def _candidates(self, kind: Kind, pose: Pose) -> Iterable[Candidate]:
        """Score the geometry directly. Only elected candidates need a full Site."""
        preference = SPATIAL[kind]
        mask = anchors_mask(self.bits, pose.offsets, self.unprotected_mask)
        backed = wall_backed(pose)
        supported_heads = 0
        if backed:
            mask &= anchors_mask(self.bits, pose.offsets, self.support[pose.back])
        elif preference.requires_wall:
            mask &= self.bits.encode(self.floor.wall_faces[self.room.id])
        elif isinstance(pose, BedPose):
            dx, dy = DIRECTIONS[pose.back]
            head = ((x, y) for x, y in pose.offsets if (x+dx, y+dy) not in pose.offsets)
            supported_heads = anchors_mask(self.bits, head, self.support[pose.back])

        quiet = 1 / (1 + .3 * max(0, self.room.degree - 1)) if preference.quiet else 1.
        for anchor in sorted(self.bits.decode(mask)):
            x, y = anchor
            perimeter = {(x+dx, y+dy) for dx, dy in pose.perimeter_offsets}
            inside = perimeter & self.room.tiles
            if backed:
                if not pose.interactions(anchor) <= self.room.tiles:
                    continue
            elif not preference.requires_wall and not preference.seat:
                possible = pose.interactions(anchor) & self.room.tiles if pose.back else inside
                if preference.avoid_landings:
                    possible = possible - self.floor.landings
                if not possible:
                    continue

            footprint = pose.footprint(anchor)
            openness = len(inside) / len(perimeter)
            route = len(footprint & self.lane) / len(footprint)
            weight = 1.
            if preference.requires_wall:
                length = max(len(run.tiles) for run in self.room.wall_runs
                             if (not backed or run.side == pose.back) and footprint.issubset(run.tiles))
                weight *= 1 + .25 * min(4, length - 1)
            elif supported_heads & self.bits.bits[anchor]:
                weight *= 2.
            if preference.seat:
                if anchor in self.lane or anchor in self.floor.approaches:
                    weight *= .25
            else:
                weight *= 1 + .25 * (4 * openness - 1)
            if preference.quiet:
                weight *= quiet
                if not perimeter.isdisjoint(self.lane):
                    weight *= .7
            base = log(weight) + (.8 if preference.large else .2) * openness - .7 * route
            center = x + (pose.width-1)//2, y + (pose.height-1)//2
            yield Candidate(anchor, pose, footprint, center, base)

    def compile(self, kind: Kind, size: tuple[int, int]) -> Partition:
        key = kind, size
        if key in self.partitions:
            return self.partitions[key]
        candidates = [candidate for pose in poses_for(SizedOffering(0, kind, size))
                      for candidate in self._candidates(kind, pose)]
        occupies: dict[Position, int] = {}
        for index, candidate in enumerate(candidates):
            bit = 1 << index
            for point in candidate.footprint:
                occupies[point] = occupies.get(point, 0) | bit
        partition = Partition(candidates, occupies, (1 << len(candidates)) - 1)
        partition.exclude(self.occupied | (self.faces if not SPATIAL[kind].seat else set()))
        self.partitions[key] = partition
        return partition

    def candidate_weight(self, kind: Kind, candidate: Candidate) -> float:
        return exp(candidate.base + max(-8., min(8., self.influence(kind).get(candidate.center, 0.))))

    def sample(self, kind: Kind, partition: Partition, mask: int, rng: Random) -> int:
        field=self.influence(kind)
        eligible=list(ids(mask))
        weights=[exp(partition.candidates[i].base+max(-8.,min(8.,field.get(partition.candidates[i].center,0.)))) for i in eligible]
        selected=eligible[lottery(weights,rng)]
        return selected

    def commit(self, members: Sequence[Placement]) -> None:
        for item in members:
            cells=occupied_tiles(item.site)
            faces=required_tiles(item.site)
            self.placed.append(item)
            self.occupied.update(cells)
            self.faces.update(faces)
            for (kind,_),partition in self.partitions.items():
                partition.exclude(cells | (faces if not SPATIAL[kind].seat else frozenset()))
        for item in members:
            for kind,field in self.fields.items():
                self._influence(kind,field,item)
