"""Room-scoped placement catalogues and local influence fields."""
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import exp, log, prod
from random import Random

from floor_analysis import RoomAnalysis
from furnishing.model import Kind, Placement, Site, FurnishingFloor
from furnishing.model import WALL_KINDS, _wall_faces
from furnishing.geometry import (BedPose, DIRECTIONS, Pose, RectSite, SizedOffering, RECTANGULAR_SIZES, poses_for,
                                 wall_backed, occupied_tiles, required_tiles, interaction_tiles)
from furnishing.connectivity import RoomBits
from maze.basemap import Position

def architectural_factors(floor: FurnishingFloor, kind: Kind, site: Site) -> tuple[tuple[str, float], ...]:
    """Static architectural preferences for single-tile sites."""
    room = floor.analysis.rooms[site.room_id]
    neighbors = site.perimeter
    factors = [("base", 1.0)]
    if kind in WALL_KINDS:
        length = max(len(run.tiles) for run in room.wall_runs if site.position in run.tiles)
        factors.append(("wall run length", 1 + 0.25 * min(4, length - 1)))
    if kind is not Kind.CHAIR:
        factors.append(("space around site", 1 + 0.25 * (len(neighbors & room.tiles) - 1)))
    if kind in (Kind.BOOKCASE, Kind.DESK):
        factors.append(("quiet room", 1 / (1 + 0.3 * max(0, room.degree - 1))))
        factors.append(("distance from through lane", 0.7 if neighbors.intersection(floor.lane) else 1.0))
    if kind is Kind.CHAIR:
        factors.append(("outside through lane and approaches",
                        0.25 if site.position in floor.lane or site.position in floor.approaches else 1.0))
    return tuple(factors)


def rectangular_architecture(floor: FurnishingFloor, kind: Kind, site: Site) -> tuple[tuple[str, float], ...]:
    if not isinstance(site, RectSite):
        return architectural_factors(floor, kind, site)
    room = floor.analysis.rooms[site.room_id]
    perimeter = site.perimeter
    factors = [("base", 1.0)]
    if isinstance(site.pose, BedPose):
        dx,dy = DIRECTIONS[site.pose.back]
        head = {p for p in site.occupied if (p[0]+dx,p[1]+dy) not in site.occupied}
        support = {p for run in room.wall_runs if run.side == site.pose.back for p in run.tiles}
        factors.append(("head against wall", 2.0 if head <= support else 1.0))
    elif site.pose.back:
        length = max(len(run.tiles) for run in room.wall_runs
                     if run.side == site.pose.back and site.occupied.issubset(run.tiles))
        factors.append(("wall run length", 1 + .25 * min(4, length - 1)))
    factors.append(("space around footprint", 1 + .25 * (4 * len(perimeter & room.tiles) / len(perimeter) - 1)))
    if kind is Kind.BOOKCASE:
        factors.append(("quiet room", 1 / (1 + .3 * max(0, room.degree - 1))))
        factors.append(("distance from through lane", .7 if perimeter.intersection(floor.lane) else 1.0))
    return tuple(factors)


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

# Attraction amplitudes in log-weight space. Fields decay linearly over
# four cardinal steps from the physical footprint, with a bounded sum.
AFFINITY = {
    (Kind.RANGE,Kind.WORKTABLE): .9, (Kind.WORKTABLE,Kind.RANGE): 1.1,
    (Kind.CUPBOARD,Kind.RANGE): .6, (Kind.CUPBOARD,Kind.WORKTABLE): .7,
    (Kind.BOOKCASE,Kind.BOOKCASE): .8, (Kind.BOOKCASE,Kind.DESK): .8,
    (Kind.DESK,Kind.BOOKCASE): .8, (Kind.BEDSIDE_STAND,Kind.BED): .7,
    (Kind.BED,Kind.BEDSIDE_STAND): .5, (Kind.ARMCHAIR,Kind.SETTEE): .6,
    (Kind.SETTEE,Kind.ARMCHAIR): .6, (Kind.ARMCHAIR,Kind.BOOKCASE): .4,
}
LARGE = frozenset((Kind.WORKTABLE,Kind.BED,Kind.BATHTUB,Kind.SETTEE))
SHELVING = frozenset((Kind.BOOKCASE,Kind.CUPBOARD,Kind.CHEST,Kind.BEDSIDE_STAND))

class RoomCatalogue:
    def __init__(self, floor: FurnishingFloor, room: RoomAnalysis) -> None:
        self.floor, self.room = floor, room
        self.bits = RoomBits(room.tiles)
        self.lane = frozenset(floor.lane)
        self.protected = (floor.landings | floor.approaches) & room.tiles
        self.unprotected_mask = self.bits.all_mask & ~self.bits.encode(self.protected)
        self.wall_faces = _wall_faces(room)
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
            for x,y in cells:
                for dx in range(-4,5):
                    for dy in range(-4+abs(dx),5-abs(dx)):
                        point=x+dx,y+dy
                        if point in self.room.tiles:
                            d=abs(dx)+abs(dy)
                            if d<distance.get(point,5):
                                distance[point]=d
            self.distances[cells] = distance
        return self.distances[cells]

    def _influence(self, kind: Kind, field: dict[Position,float], item: Placement) -> None:
        source = item.offering.kind
        cells = occupied_tiles(item.site)
        # Distribute large objects and leave withdrawal space. Shelves
        # tolerate contact with other shelving, and chairs seek surfaces.
        repel = .9 if kind in LARGE else .35
        if source is Kind.CHAIR:
            repel *= .3
        if kind in SHELVING and source in SHELVING:
            repel *= .2
        attraction = AFFINITY.get((kind,source),0.)
        # Iterate only the union of nearby tiles, not the whole room.
        for point,d in self._distances(cells).items():
            field[point] = field.get(point,0.) + attraction*(1-d/5) - repel*max(0,1-d/4)
        if kind is Kind.CHAIR and source in (Kind.WORKTABLE,Kind.DESK):
            for p in interaction_tiles(item.site)&self.room.tiles:
                field[p]=field.get(p,0.)+2.8
        if kind is Kind.BEDSIDE_STAND and source is Kind.BED and isinstance(item.site,RectSite):
            # Head-side neighbors, excluding the occupied rectangle.
            pose=item.site.pose
            x,y=item.site.position
            for p in item.site.perimeter & self.room.tiles:
                if ((pose.back=='north' and p[1]<=y) or (pose.back=='south' and p[1]>=y+pose.height-1)
                    or (pose.back=='west' and p[0]<=x) or (pose.back=='east' and p[0]>=x+pose.width-1)):
                    field[p]=field.get(p,0.)+1.3

    def influence(self, kind: Kind) -> dict[Position,float]:
        if kind not in self.fields:
            field: dict[Position,float] = {}
            for item in self.placed:
                self._influence(kind,field,item)
            self.fields[kind]=field
        return self.fields[kind]

    def compile(self, kind: Kind, size: tuple[int,int]) -> Partition:
        key=kind,size
        if key in self.partitions:
            return self.partitions[key]
        candidates: list[Candidate] = []
        occupies: dict[Position,int] = {}
        offering=SizedOffering(0,kind,size)
        for pose in poses_for(offering):
            mask=anchors_mask(self.bits,pose.offsets,self.unprotected_mask)
            if wall_backed(pose):
                mask &= anchors_mask(self.bits,pose.offsets,self.support[pose.back])
            for anchor in sorted(self.bits.decode(mask)):
                footprint=pose.footprint(anchor)
                if kind is Kind.CHAIR:
                    possible=frozenset((anchor,))
                elif wall_backed(pose):
                    interactions=possible=pose.interactions(anchor)
                    if not possible <= self.room.tiles:
                        continue
                elif kind in WALL_KINDS:
                    possible=frozenset(self.wall_faces.get(anchor,()))
                else:
                    interactions=pose.interactions(anchor)
                    possible=interactions&self.room.tiles
                    if kind in (Kind.WORKTABLE,Kind.BED,Kind.BATHTUB,Kind.CHEST):
                        possible-=self.floor.landings
                if not possible:
                    continue
                site = (RectSite.inspected(self.room.id,anchor,min(possible),pose,footprint,interactions)
                        if kind in RECTANGULAR_SIZES else Site(self.room.id,anchor,min(possible)))
                architectural=prod(v for _,v in rectangular_architecture(self.floor,kind,site))
                openness=len(site.perimeter & self.room.tiles)/max(1,len(site.perimeter))
                route=len(footprint & self.lane)/len(footprint)
                base=log(architectural)+(.8*openness if kind in LARGE else .2*openness)-.7*route
                center=(anchor[0]+(pose.width-1)//2,anchor[1]+(pose.height-1)//2)
                bit=1<<len(candidates)
                candidates.append(Candidate(anchor,pose,footprint,center,base))
                for point in footprint:
                    occupies[point]=occupies.get(point,0)|bit
        partition=Partition(candidates,occupies,(1<<len(candidates))-1)
        partition.exclude(self.occupied | (self.faces if kind is not Kind.CHAIR else set()))
        self.partitions[key]=partition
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
                partition.exclude(cells | (faces if kind is not Kind.CHAIR else frozenset()))
        for item in members:
            for kind,field in self.fields.items():
                self._influence(kind,field,item)
