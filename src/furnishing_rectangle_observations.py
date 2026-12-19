"""Measurements of the third furnishing experiment, independent of its sampler."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import mean

from furnishing_experiment import AFFINITIES, ExperimentFloor, Kind, Layout, Placement, _room_relation, _walk
from furnishing_geometry import (
    aligned_ends, area_of, interaction_tiles, occupied_tiles, required_tiles, size_of,
    usable_interactions, walkable_after,
)
from furnishing_rectangles import footprint_perimeter, nearby_steps
from maze.basemap import Position


@dataclass(frozen=True)
class TableSeats:
    identity: int
    size: tuple[int,int]
    room: int
    perimeter: int
    reachable: tuple[Position,...]
    available: tuple[Position,...]
    chair_ids: tuple[int,...]


@dataclass(frozen=True)
class ShelfFront:
    identity: int
    size: tuple[int,int]
    room: int
    frontage: int
    accessible: int
    unobstructed: int


@dataclass(frozen=True)
class ShelfRun:
    room: int
    identities: tuple[int,...]
    length: int


@dataclass(frozen=True)
class RectangleSummary:
    area: int
    budget: int | None
    offered_area: int
    occupied_area: int
    blocking_area: int
    offered: int
    placed: int
    offered_sizes: dict[str,int]
    placed_sizes: dict[str,int]
    skips: dict[str,int]
    rooms: tuple[tuple[int,int,int,int], ...]  # room, objects, occupied tiles, room area
    missing_access: tuple[int,...]
    missing_routes: tuple[Position,...]
    isolated_free: int
    tables: tuple[TableSeats,...]
    shelves: tuple[ShelfFront,...]
    runs: tuple[ShelfRun,...]
    shared_capacity: int
    distinct_table_chairs: int
    unserved_chairs: int
    chairs: int
    desk_chairs: int
    ranges_near_table: int
    ranges: int

    @property
    def unused_budget(self) -> int | None:
        return None if self.budget is None else self.budget-self.offered_area

    @property
    def omitted_area(self) -> int:
        return self.offered_area-self.occupied_area

    @property
    def clear_area(self) -> int:
        return self.area-self.occupied_area


def shelf_runs(placed: tuple[Placement,...]) -> tuple[ShelfRun,...]:
    shelves = {p.offering.id:p for p in placed if p.offering.kind is Kind.BOOKCASE}
    runs = []
    unseen = set(shelves)
    while unseen:
        seed = min(unseen)
        connected = {seed}
        queue = [seed]
        unseen.remove(seed)
        while queue:
            item = shelves[queue.pop()]
            neighbors = {other for other in unseen if aligned_ends(item.site,shelves[other].site)}
            unseen.difference_update(neighbors)
            connected.update(neighbors)
            queue.extend(sorted(neighbors))
        runs.append(ShelfRun(shelves[seed].site.room_id,tuple(sorted(connected)),
                             sum(len(occupied_tiles(shelves[i].site)) for i in connected)))
    return tuple(runs)


def summarize_rectangles(floor: ExperimentFloor, layout: Layout, budget: int | None = None, *,
                         protect_lane: bool = True) -> RectangleSummary:
    placed=layout.placements
    occupied={point:item for item in placed for point in occupied_tiles(item.site)}
    walkable=walkable_after(floor,placed)
    reached=set(_walk(floor.analysis.arrival,walkable)[0])
    by_kind={kind:[p for p in placed if p.offering.kind is kind] for kind in Kind}
    chairs={p.site.position:p.offering.id for p in by_kind[Kind.CHAIR]}
    accesses={item.offering.id:usable_interactions(floor,item.site,reached) for item in placed}
    for item in by_kind[Kind.WORKTABLE]:
        accesses[item.offering.id] = (footprint_perimeter(item.site) & reached & floor.analysis.rooms[item.site.room_id].tiles) - floor.landings
    tables=[]
    shelves=[]
    for item in by_kind[Kind.WORKTABLE]:
        eligible=accesses[item.offering.id]
        seats=tuple(sorted(chairs[point] for point in eligible if point in chairs))
        tables.append(TableSeats(item.offering.id,size_of(item.offering),item.site.room_id,
                                 len(footprint_perimeter(item.site)),tuple(sorted(eligible)),
                                 tuple(sorted(eligible-occupied.keys())),seats))
    for item in by_kind[Kind.BOOKCASE]:
        access=accesses[item.offering.id]
        shelves.append(ShelfFront(item.offering.id,size_of(item.offering),item.site.room_id,
                                  len(interaction_tiles(item.site)),len(access),len(access-occupied.keys())))
    seat_ids={identity for table in tables for identity in table.chair_ids}
    desk_ids={chairs[p.site.working_face] for p in by_kind[Kind.DESK] if p.site.working_face in chairs
              and p.site.working_face in reached}
    near=0
    for item in by_kind[Kind.RANGE]:
        distances=nearby_steps(tuple(accesses[item.offering.id]),walkable)
        if any(accesses[p.offering.id].intersection(distances) for p in by_kind[Kind.WORKTABLE]):
            near+=1
    missing=tuple(sorted(item.offering.id for item in placed if not required_tiles(item.site).issubset(reached)
                         or not accesses[item.offering.id]))
    required=floor.landings|floor.approaches|(frozenset(floor.lane) if protect_lane else frozenset())
    rooms=tuple((rid,sum(p.site.room_id==rid for p in placed),
                 sum(point in occupied for point in room.tiles),len(room.tiles))
                for rid,room in sorted(floor.analysis.rooms.items()))
    def label(item: Placement) -> str:
        w,h=size_of(item.offering)
        return f"{item.offering.kind.value} {w}x{h}"
    offered=Counter(f"{d.draw.offering.kind.value} {size_of(d.offering)[0]}x{size_of(d.offering)[1]}"
                    for d in layout.decisions)
    successes=Counter(label(p) for p in placed)
    skips=Counter(f"{d.draw.offering.kind.value} {size_of(d.offering)[0]}x{size_of(d.offering)[1]}"
                  for d in layout.decisions if d.selected is None)
    return RectangleSummary(sum(r[3] for r in rooms),budget,sum(area_of(d.offering) for d in layout.decisions),
                            len(occupied),sum(len(occupied_tiles(p.site)) for p in placed if p.offering.kind is not Kind.CHAIR),
                            len(layout.decisions),len(placed),dict(offered),dict(successes),dict(skips),rooms,missing,
                            tuple(sorted(required-reached)),sum(len((room.tiles&walkable)-reached) for room in floor.analysis.rooms.values()),
                            tuple(tables),tuple(shelves),shelf_runs(placed),len({p for table in tables for p in table.reachable}),
                            len(seat_ids),len(chairs)-len(seat_ids|desk_ids),len(chairs),len(desk_ids),near,len(by_kind[Kind.RANGE]))


def relationship_summary(floor: ExperimentFloor, layout: Layout) -> dict[str,dict[str,float]]:
    """Directed nearest kind measurements, grouped by authored affinity status."""
    placed=layout.placements
    walkable=walkable_after(floor,placed)
    reached=set(_walk(floor.analysis.arrival,walkable)[0])
    access={p.offering.id:usable_interactions(floor,p.site,reached) for p in placed}
    distances: dict[str,list[int]]=defaultdict(list)
    connected: Counter[str]=Counter()
    same: Counter[str]=Counter()
    for source in placed:
        steps=nearby_steps(tuple(access[source.offering.id]),walkable,radius=len(walkable))
        nearest: dict[Kind,tuple[int,Placement]]={}
        for target in placed:
            if target.offering.id==source.offering.id:
                continue
            distance=min((steps[p] for p in access[target.offering.id] if p in steps),default=None)
            if distance is not None:
                prior=nearest.get(target.offering.kind)
                if prior is None or (distance,target.offering.id)<(prior[0],prior[1].offering.id):
                    nearest[target.offering.kind]=(distance,target)
        for kind,(distance,target) in nearest.items():
            a=AFFINITIES.get(source.offering.kind,{}).get(kind,1)
            b=AFFINITIES.get(kind,{}).get(source.offering.kind,1)
            group="unweighted" if a==b==1 else "attraction" if max(a,b)>1 else "repulsion"
            distances[group].append(distance)
            relation=_room_relation(floor.analysis,source.site,target.site)
            same[group]+=relation=="same room"
            connected[group]+=relation in ("across door","across passage")
    return {group:{"mean_steps":mean(values),"observations":len(values),"same":same[group],"connected":connected[group]}
            for group,values in distances.items()}
