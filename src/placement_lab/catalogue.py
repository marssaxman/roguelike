"""Room-scoped placement catalogues and local influence fields."""
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from math import exp, log, prod
from time import perf_counter
from random import Random
import sys

from floor_analysis import RoomAnalysis
from furnishing import Kind, Placement, Site, RectSite, FurnishingFloor
from furnishing.model import WALL_KINDS, _wall_faces
from furnishing.geometry import (Pose, SizedOffering, RECTANGULAR_SIZES, poses_for,
                                 wall_backed, occupied_tiles, required_tiles, interaction_tiles)
from furnishing.connectivity import RoomBits
from furnishing.placement import rectangular_architecture
from maze.basemap import Position

@dataclass
class Statistics:
    counts: Counter[str] = field(default_factory=Counter)
    seconds: dict[str,float] = field(default_factory=lambda: defaultdict(float))
    rejects: Counter[str] = field(default_factory=Counter)
    occupancy: Counter[str] = field(default_factory=Counter)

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

    def exclude(self, cells: Iterable[Position]) -> int:
        old = self.available
        mask = 0
        for point in cells:
            mask |= self.occupies.get(point,0)
        self.available &= ~mask
        return old.bit_count()-self.available.bit_count()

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
    def __init__(self, floor: FurnishingFloor, room: RoomAnalysis, stats: Statistics) -> None:
        self.floor, self.room, self.stats = floor, room, stats
        self.bits = RoomBits(room.tiles)
        self.protected = (floor.landings | floor.approaches) & room.tiles
        self.wall_faces = _wall_faces(room)
        self.support = {side:self.bits.encode(p for run in room.wall_runs if run.side==side for p in run.tiles)
                        for side in ('north','south','east','west')}
        self.partitions: dict[tuple[Kind,tuple[int,int]],Partition] = {}
        self.placed: list[Placement] = []
        self.occupied: set[Position] = set()
        self.faces: set[Position] = set()
        self.fields: dict[Kind,dict[Position,float]] = {}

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
        distance: dict[Position,int] = {}
        for x,y in cells:
            for dx in range(-4,5):
                for dy in range(-4+abs(dx),5-abs(dx)):
                    point=x+dx,y+dy
                    if point in self.room.tiles:
                        d=abs(dx)+abs(dy)
                        if d<distance.get(point,5):
                            distance[point]=d
        for point,d in distance.items():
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
            start=perf_counter()
            field: dict[Position,float] = {}
            for item in self.placed:
                self._influence(kind,field,item)
            self.fields[kind]=field
            self.stats.seconds['influence']+=perf_counter()-start
        return self.fields[kind]

    def compile(self, kind: Kind, size: tuple[int,int]) -> Partition:
        key=kind,size
        if key in self.partitions:
            return self.partitions[key]
        start=perf_counter()
        candidates: list[Candidate] = []
        occupies: dict[Position,int] = {}
        offering=SizedOffering(0,kind,size)
        for pose in poses_for(offering):
            mask=anchors_mask(self.bits,pose.offsets)
            self.stats.counts['geometric_anchors']+=mask.bit_count()
            if wall_backed(pose):
                mask &= anchors_mask(self.bits,pose.offsets,self.support[pose.back])
            for anchor in sorted(self.bits.decode(mask)):
                footprint=pose.footprint(anchor)
                if footprint & self.protected:
                    continue
                if kind is Kind.CHAIR:
                    possible=frozenset((anchor,))
                elif wall_backed(pose):
                    possible=pose.interactions(anchor)
                    if not possible <= self.room.tiles:
                        continue
                elif kind in WALL_KINDS:
                    possible=frozenset(self.wall_faces.get(anchor,()))
                else:
                    possible=pose.interactions(anchor)&self.room.tiles
                    if kind in (Kind.WORKTABLE,Kind.BED,Kind.BATHTUB,Kind.CHEST):
                        possible-=self.floor.landings
                if not possible:
                    continue
                site = (RectSite(self.room.id,anchor,min(possible),pose)
                        if kind in RECTANGULAR_SIZES else Site(self.room.id,anchor,min(possible)))
                architectural=prod(v for _,v in rectangular_architecture(self.floor,kind,site))
                openness=len(site.perimeter & self.room.tiles)/max(1,len(site.perimeter))
                route=len(footprint & frozenset(self.floor.lane))/len(footprint)
                base=log(architectural)+(.8*openness if kind in LARGE else .2*openness)-.7*route
                center=(anchor[0]+(pose.width-1)//2,anchor[1]+(pose.height-1)//2)
                bit=1<<len(candidates)
                candidates.append(Candidate(anchor,pose,footprint,center,base))
                for point in footprint:
                    occupies[point]=occupies.get(point,0)|bit
        partition=Partition(candidates,occupies,(1<<len(candidates))-1)
        self.stats.counts['compiled']+=len(candidates)
        self.stats.counts['partitions']+=1
        self.stats.counts['excluded']+=partition.exclude(self.occupied | (self.faces if kind is not Kind.CHAIR else set()))
        self.partitions[key]=partition
        self.stats.seconds['compile']+=perf_counter()-start
        self.stats.counts['max_partition']=max(self.stats.counts['max_partition'],len(candidates))
        self.stats.counts['catalogue_peak']=max(self.stats.counts['catalogue_peak'],sum(len(p.candidates) for p in self.partitions.values()))
        # Shallow Python storage estimate includes integer masks, candidate
        # records and footprint containers. Shared coordinate objects omitted.
        self.stats.counts['index_bytes']+=sys.getsizeof(occupies)+sum(sys.getsizeof(v) for v in occupies.values())
        self.stats.counts['candidate_bytes']+=sys.getsizeof(candidates)+sum(sys.getsizeof(c)+sys.getsizeof(c.footprint) for c in candidates)
        return partition

    def sample(self, kind: Kind, partition: Partition, mask: int, rng: Random) -> int:
        field=self.influence(kind)
        start=perf_counter()
        eligible=list(ids(mask))
        weights=[exp(partition.candidates[i].base+max(-8.,min(8.,field.get(partition.candidates[i].center,0.)))) for i in eligible]
        selected=eligible[lottery(weights,rng)]
        self.stats.counts['sampled_weights']+=len(weights)
        self.stats.counts['placement_draws']+=1
        self.stats.seconds['sample']+=perf_counter()-start
        return selected

    def commit(self, members: Sequence[Placement]) -> None:
        start=perf_counter()
        for item in members:
            cells=occupied_tiles(item.site)
            faces=required_tiles(item.site)
            self.placed.append(item)
            self.occupied.update(cells)
            self.faces.update(faces)
            for (kind,_),partition in self.partitions.items():
                self.stats.counts['excluded']+=partition.exclude(cells | (faces if kind is not Kind.CHAIR else frozenset()))
        self.stats.seconds['exclusion']+=perf_counter()-start
        start=perf_counter()
        for item in members:
            for kind,field in self.fields.items():
                self._influence(kind,field,item)
        self.stats.seconds['influence']+=perf_counter()-start
        self.stats.counts['field_bytes']=sum(sys.getsizeof(f)+sum(sys.getsizeof(v) for v in f.values()) for f in self.fields.values())
