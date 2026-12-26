"""Room-local general rearrangement using the production acquisition catalogue."""
from __future__ import annotations

from dataclasses import dataclass, field
from heapq import nlargest
from time import perf_counter_ns
from typing import Any

from floor_analysis import SIDES
from furnishing import FurnishedRoom, Kind, Placement, Pose, RectSite, occupied_tiles
from furnishing.assessment import RealizedActivities, assess_activities
from furnishing.catalogue import LARGE, Candidate, RoomCatalogue, ids
from furnishing.connectivity import RoomBits
from furnishing.geometry import DIRECTIONS, RoomAccess, size_of
from layout import BALANCE, PRESSURE, RADII, SURFACES, WALL, SIDES_BY_NAME, Pressure, edge_masks, group_items, pack_items, with_groups
from furnishing.model import WALL_KINDS
from maze.basemap import Position
from selective import Group, Stats, bedside, diagnose, moved_seats, supported, trial, unrelated
from selective import POLICY as SELECTIVE


@dataclass(frozen=True)
class Policy:
    visits: int = 4
    shortlist: int = 5
    minimum: float = .25
    best: bool = True
    priority: str = "defects"
    protect: bool = True


@dataclass(frozen=True)
class Limit:
    minimum: int = 4
    ratio: float = 1.5
    absolute: int = 8

    def severe(self, old:int, new:int) -> bool:
        return new-old >= self.absolute or (new-old >= self.minimum and new >= old*self.ratio)


POLICY = Policy()
SAFEGUARD = Limit()
Pair = tuple[Position,Position]
Distances = dict[Pair,int]


def distances(bits:RoomBits, clear:int, endpoints:frozenset[Position]) -> Distances:
    """Stop each cardinal flood when its last target has been reached."""
    ordered=sorted(endpoints)
    result:Distances={}
    stride=bits.stride
    for i,p in enumerate(ordered[:-1]):
        remaining={bits.bits[q]:q for q in ordered[i+1:]}
        reached=bits.bits[p]
        depth=0
        while remaining:
            depth+=1
            nxt=reached | (((reached<<1)|(reached>>1)|(reached<<stride)|(reached>>stride)) & clear)
            assert nxt!=reached
            reached=nxt
            for target,q in list(remaining.items()):
                if reached & target:
                    result[p,q]=depth
                    del remaining[target]
    return result


@dataclass
class Work(Stats):
    considered: int = 0
    eligible: int = 0
    scanned: int = 0
    pressure_ns: int = 0
    guard_ns: int = 0
    guard_checks: int = 0
    guards: list[dict[str,Any]] = field(default_factory=list)
    alternatives: int = 0
    gains: list[float] = field(default_factory=list)
    ranks: list[int] = field(default_factory=list)


def pose_of(item:Placement) -> Pose:
    return item.site.pose if isinstance(item.site,RectSite) else Pose()


def group_area(group:Group) -> int:
    return sum(len(occupied_tiles(p.site)) for p in group)


def order(cat:RoomCatalogue, groups:list[Group], work:Work, policy:Policy) -> list[int]:
    """An optional defect priority leaves every other movable group eligible."""
    items=tuple(p for g in groups for p in g)
    frozen={i for pair in bedside(items) for i in pair} if policy.protect else set()
    choices=[i for i,g in enumerate(groups) if g[0].offering.kind!=Kind.CHAIR and g[0].offering.id not in frozen]
    work.considered=len(groups)
    work.eligible=len(choices)
    defects=diagnose(cat,groups,SELECTIVE) if policy.priority in ("defects","selective") else {}
    work.flags={i:reasons for i,(_,reasons) in defects.items()}
    if policy.priority=="potential":
        # Cheap estimate of lost headroom. The field ignores the primary's own footprint
        # when evaluating rays directed outwards from its boundary.
        pressure=Pressure(cat,items)
        return sorted(choices,key=lambda i:group_area(groups[i])**.5*(2.4-pressure.item(groups[i][0])),reverse=True)
    if policy.priority=="area":
        return sorted(choices,key=lambda i:group_area(groups[i]),reverse=True)
    if policy.priority=="selective":
        choices=[i for i in choices if groups[i][0].offering.id in defects]
    return sorted(choices,key=lambda i:(defects.get(groups[i][0].offering.id,(0.,[]))[0],
                                        group_area(groups[i])),reverse=True)


def shifted(mask:int, offset:int) -> int:
    return mask >> offset if offset>=0 else mask << -offset


class Field(Pressure):
    """Four-layer pressure with direct population counts instead of per-ray generators."""
    def value(self,kind:Kind,pose:Pose,edges:tuple[int,...]) -> float:
        if kind==Kind.CHAIR:
            return 0.
        back=SIDES_BY_NAME.index(pose.back) if pose.back else -1
        if kind in WALL_KINDS and back<0:
            back=next((i for i,mask in enumerate(self.support) if mask & edges[i]),-1)
        front=(back+2)%4
        values=[0.,0.,0.,0.]
        contact=0.
        for i,edge in enumerate(edges):
            if i==back or (kind in WALL and back>=0 and i!=front):
                continue
            count=edge.bit_count()
            a,b,c,d=self.fields[i]
            depth=((edge&a).bit_count()*RADII[0]+(edge&b).bit_count()*RADII[1]+
                   (edge&c).bit_count()*RADII[2]+(edge&d).bit_count()*RADII[3])/count
            if kind not in SURFACES:
                depth-=.6*(edge&self.seats[i]).bit_count()/count
            values[i]=depth/sum(RADII)
            contact+=(edge&self.touch[i]).bit_count()/count
        wall=imbalance=0.
        if back<0:
            clearance=sum(values)/4
            imbalance=(abs(values[0]-values[2])+abs(values[1]-values[3]))/2
        elif kind==Kind.BED:
            left,right=values[(back+1)%4],values[(back+3)%4]
            clearance=.4*values[front]+.3*(left+right)
            imbalance=abs(left-right)
            wall=(edges[back]&self.support[back]).bit_count()/edges[back].bit_count()
        else:
            clearance=values[front]
        strength=1. if kind in (Kind.WORKTABLE,Kind.BED) else .55
        if kind in (Kind.BEDSIDE_STAND,Kind.CHEST):
            strength=.22
        return strength*(PRESSURE*clearance-BALANCE*imbalance-.85*contact+.8*wall)


def edge_neighbors(cat:RoomCatalogue, points:set[Position]) -> tuple[int,...]:
    mask=cat.bits.encode(points)
    return tuple(shifted(mask,dx+dy*cat.bits.stride) for _,dx,dy in SIDES)


def rank(cat:RoomCatalogue, state:RoomAccess, group:Group, others:list[Placement],
         work:Work, policy:Policy) -> tuple[float,list[tuple[float,Candidate]]]:
    primary=group[0]
    kind=primary.offering.kind
    key=kind,size_of(primary.offering)
    if key in cat.partitions:
        work.hits+=1
    else:
        start=perf_counter_ns()
        cat.compile(*key)
        work.compile_ns+=perf_counter_ns()-start
        work.builds+=1
    part=cat.partitions[key]
    # Restore all geometric candidates, then subtract only the current obstacles.
    mask=(1<<len(part.candidates))-1
    work.scanned+=len(part.candidates)
    for q in state.occupied.keys() | state.faces.keys():
        mask &= ~part.occupies.get(q,0)
    work.candidates+=mask.bit_count()
    field:dict[Position,float]={}
    for item in others:
        cat._influence(kind,field,item)
    pressure=Field(cat,others)
    contact={q for p in others if unrelated(kind,p.offering.kind) for q in occupied_tiles(p.site)}
    heavy={q for p in others if kind in LARGE and p.offering.kind in LARGE for q in occupied_tiles(p.site)}
    bad_edges,heavy_edges=edge_neighbors(cat,contact),edge_neighbors(cat,heavy)
    old=primary.site
    old_pose=pose_of(primary)
    keep_head=policy.protect and kind==Kind.BED and supported(cat,primary)
    forbid_contact=policy.protect and not old.perimeter & contact
    open_seats=state.ordinary_mask & ~cat.bits.encode(state.endpoints)
    seat_masks:dict[Pose,int]={}
    exits=[p.site.perimeter & state.ordinary_clear for p in others if p.offering.kind==Kind.CHAIR]
    exits=[s for s in exits if s]
    current=float("-inf")
    options=[]
    # The top-k list is ranked on the primary alone. Neighbors are scored only
    # for this list, so the best result is local to the shortlist.
    for i in ids(mask):
        c=part.candidates[i]
        same=c.anchor==old.position and c.pose==old_pose
        if len(group)>1 and not same:
            if c.pose not in seat_masks:
                anchors=open_seats
                for x,y in moved_seats(group,c):
                    anchors &= shifted(open_seats,x-c.anchor[0]+(y-c.anchor[1])*cat.bits.stride)
                seat_masks[c.pose]=anchors
            if not cat.bits.bits[c.anchor] & seat_masks[c.pose]:
                work.veto["seat mask"]+=1
                continue
        edges=edge_masks(cat,c.anchor,c.pose)
        if keep_head:
            side=list(DIRECTIONS).index(c.pose.back)
            if edges[side] & cat.support[c.pose.back]!=edges[side]:
                work.veto["head support"]+=1
                continue
        if policy.protect and not same:
            if (heavy and any(a&b for a,b in zip(edges,heavy_edges))) or (
                    forbid_contact and contact and any(a&b for a,b in zip(edges,bad_edges))):
                work.veto["contact"]+=1
                continue
        start=perf_counter_ns()
        score=c.base+max(-8.,min(8.,field.get(c.center,0.)))+pressure.value(kind,c.pose,edges)
        work.pressure_ns+=perf_counter_ns()-start
        if any(s<=c.footprint for s in exits):
            score-=2.2
        work.scored+=1
        if same:
            current=score
        else:
            options.append((score,c))
    return current,nlargest(policy.shortlist,options,key=lambda x:x[0])


def neighbor_scores(cat:RoomCatalogue, group:Group, others:list[Placement],
                    options:list[tuple[float,Candidate]], current:float, policy:Policy,
                    work:Work) -> list[tuple[float,int,Candidate,tuple[Position,...]]]:
    """Compute the D neighbor term before physical tests, retaining the original shortlist."""
    if not options:
        return []
    neighbors=[(p.offering.kind,pose_of(p),edge_masks(cat,p.site.position,pose_of(p)))
               for p in others if p.offering.kind!=Kind.CHAIR]
    start=perf_counter_ns()
    before=Field(cat,[*others,*group])
    baseline=sum(before.value(*args) for args in neighbors)
    work.pressure_ns+=perf_counter_ns()-start
    ranked=[]
    state_clear=cat.room.tiles.difference(q for p in others for q in occupied_tiles(p.site))
    for position,(score,c) in enumerate(options,1):
        seats=moved_seats(group,c)
        if seats:
            clear=state_clear-c.footprint-set(seats)
            if any(not (clear & {(x-1,y),(x+1,y),(x,y-1),(x,y+1)}) for x,y in seats):
                work.veto["seat exit"]+=1
                continue
        if neighbors:
            start=perf_counter_ns()
            # Only physical cells affect this field. Working faces are resolved by trial().
            primary=Placement(group[0].offering,RectSite(group[0].site.room_id,c.anchor,c.anchor,c.pose))
            moved=[primary]+[Placement(p.offering,RectSite(p.site.room_id,s,s,Pose()))
                             for p,s in zip(group[1:],seats)]
            after=Field(cat,[*others,*moved])
            score+=.7*(sum(after.value(*args) for args in neighbors)-baseline)
            work.pressure_ns+=perf_counter_ns()-start
        gain=score-current
        if gain>=policy.minimum:
            ranked.append((gain,position,c,seats))
        else:
            work.veto["gain"]+=1
    if policy.best:
        ranked.sort(key=lambda x:x[0],reverse=True)
    return ranked


def reflow(original:FurnishedRoom, cat:RoomCatalogue, policy:Policy=POLICY,
           safeguard:Limit|None=None, *, observe:bool=False) -> tuple[FurnishedRoom,Work]:
    work=Work()
    if not original.placements:
        return original,work
    start=perf_counter_ns()
    groups=group_items(original.placements,original.assemblies)
    visits=order(cat,groups,work,policy)
    protected_pairs=bedside(original.placements) if policy.protect else set()
    work.diagnosis_ns=perf_counter_ns()-start
    floor,rid=cat.floor,original.room_id
    minimum:RealizedActivities|None=None
    seats={i for a in original.assemblies for i in a.members[1:]}
    endpoints=cat.protected
    paths:Distances|None=None
    initial:Distances|None=None
    for i in visits[:policy.visits]:
        group=groups[i]
        ident=group[0].offering.id
        work.visited.append(ident)
        others=[p for j,g in enumerate(groups) if j!=i for p in g]
        start=perf_counter_ns()
        state=RoomAccess(floor,cat.room,others)
        work.legality_ns+=perf_counter_ns()-start
        if state.invalid_ordinary or not state.valid_mechanical:
            work.veto["removal disconnects"]+=1
            continue
        start=perf_counter_ns()
        current,options=rank(cat,state,group,others,work,policy)
        assert current!=float("-inf")
        proposals=neighbor_scores(cat,group,others,options,current,policy,work)
        work.score_ns+=perf_counter_ns()-start
        blocked=False
        for gain,position,c,chairs in proposals:
            start=perf_counter_ns()
            work.checks+=1
            moved=trial(state,group,c,chairs,work)
            work.legality_ns+=perf_counter_ns()-start
            if moved is None:
                continue
            if protected_pairs and not protected_pairs <= bedside(tuple(others)+moved):
                work.veto["bedside"]+=1
                continue
            start=perf_counter_ns()
            if minimum is None:
                minimum=assess_activities(floor,rid,original.placements)
                work.assessments+=1
            result=assess_activities(floor,rid,[*others,*moved])
            work.assessments+=1
            work.assess_ns+=perf_counter_ns()-start
            if any(minimum.affordances.uses[j].seated and not result.affordances.uses[j].seated for j in seats):
                work.veto["lost seat"]+=1
                continue
            if any(a>b for a,b in zip(minimum.capacities,result.capacities)):
                work.veto["capacity"]+=1
                continue
            if safeguard and len(endpoints)>=2:
                start=perf_counter_ns()
                work.guard_checks+=1
                if paths is None:
                    clear=cat.bits.all_mask & ~cat.bits.encode(q for p in original.placements for q in occupied_tiles(p.site))
                    initial=paths=distances(cat.bits,clear,endpoints)
                assert initial is not None
                clear=state.ordinary_mask & ~cat.bits.encode(c.footprint | set(chairs))
                proposed=distances(cat.bits,clear,endpoints)
                bad=[(pair,initial[pair],paths[pair],new) for pair,new in proposed.items()
                     if safeguard.severe(initial[pair],new) or safeguard.severe(paths[pair],new)]
                work.guard_ns+=perf_counter_ns()-start
                if bad:
                    work.guards.append({"id":ident,"gain":gain,"pairs":bad,"capacity":result.capacities,
                                        "previous":minimum.capacities,"items":pack_items(moved)})
                    work.veto["safeguard"]+=1
                    blocked=True
                    continue
                paths=proposed
            if blocked:
                work.alternatives+=1
            groups[i]=moved
            minimum=result
            work.accepted+=1
            work.gains.append(gain)
            work.ranks.append(position)
            if observe:
                work.moves.append({"id":ident,"gain":gain,"items":pack_items(with_groups(original,groups).placements)})
            break
    return (with_groups(original,groups) if work.accepted else original),work
