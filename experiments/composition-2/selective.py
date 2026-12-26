"""A single selective pass over a finished production room."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from heapq import nlargest
from time import perf_counter_ns
from typing import Any
from unittest.mock import patch

from floor_analysis import RoomAnalysis, SIDES
from furnishing import (
    ActivityVector, FurnishedRoom, FurnishingFloor, Kind, Placement, Pose, RectSite, Site,
    furnish_assigned_room, interaction_tiles, occupied_tiles,
)
from furnishing import inventory as acquisition
from furnishing.assessment import assess_activities
from furnishing.catalogue import AFFINITY, LARGE, SHELVING, Candidate, RoomCatalogue, ids
from furnishing.geometry import DIRECTIONS, RoomAccess, size_of
from furnishing.model import WALL_KINDS
from layout import Pressure, edge_masks, group_items, pack_items, with_groups
from maze.basemap import Position

Group = tuple[Placement, ...]
SENSITIVE = LARGE | {Kind.DESK}
FIXED = WALL_KINDS | {Kind.SETTEE}
SURFACE = {Kind.WORKTABLE, Kind.DESK}


@dataclass(frozen=True)
class Policy:
    visits: int = 3
    shortlist: int = 6
    threshold: float = .9
    min_gain: float = .65


POLICY = Policy()


@dataclass
class Stats:
    diagnosis_ns: int = 0
    score_ns: int = 0
    legality_ns: int = 0
    assess_ns: int = 0
    compile_ns: int = 0
    builds: int = 0
    hits: int = 0
    candidates: int = 0
    scored: int = 0
    checks: int = 0
    assessments: int = 0
    accepted: int = 0
    flags: dict[int, list[str]] = field(default_factory=dict)
    visited: list[int] = field(default_factory=list)
    veto: Counter[str] = field(default_factory=Counter)
    moves: list[dict[str, Any]] = field(default_factory=list)


def acquire(floor: FurnishingFloor, rid: int, intent: ActivityVector,
            seed: int) -> tuple[FurnishedRoom, RoomCatalogue]:
    """Observe the real catalogue in the isolated experiment worker only.

    The factory returns the unmodified production class. No placement or
    random draw is intercepted. The room-local catalogue dies after reflow.
    """
    captured: list[RoomCatalogue] = []

    def factory(local: FurnishingFloor, room: RoomAnalysis) -> RoomCatalogue:
        cat = RoomCatalogue(local, room)
        captured.append(cat)
        return cat

    with patch.object(acquisition, "RoomCatalogue", factory):
        original = furnish_assigned_room(floor, rid, intent, seed)
    cat, = captured
    return original, cat


def supported(cat: RoomCatalogue, item: Placement) -> bool:
    site = item.site
    if not isinstance(site, RectSite) or not site.pose.back:
        return False
    dx, dy = DIRECTIONS[site.pose.back]
    head = {p for p in site.occupied if (p[0]+dx, p[1]+dy) not in site.occupied}
    mask = cat.bits.encode(head)
    return mask & cat.support[site.pose.back] == mask


def bedside(items: tuple[Placement, ...]) -> set[tuple[int, int]]:
    """A stand next to the head end of exactly one bed. This is a veto, not an assembly."""
    beds = [p for p in items if p.offering.kind == Kind.BED]
    stands = {p.site.position:p.offering.id for p in items if p.offering.kind == Kind.BEDSIDE_STAND}
    pairs: dict[int, list[int]] = {}
    for bed in beds:
        site = bed.site
        assert isinstance(site, RectSite)
        dx, dy = DIRECTIONS[site.pose.back]
        edge = max(x*dx+y*dy for x,y in site.occupied)
        for x,y in site.perimeter & stands.keys():
            if x*dx+y*dy == edge:
                pairs.setdefault(stands[x,y], []).append(bed.offering.id)
    return {(ids[0], stand) for stand, ids in pairs.items() if len(ids) == 1}


def unrelated(a: Kind, b: Kind) -> bool:
    return (a != Kind.CHAIR and b != Kind.CHAIR and not (a in SHELVING and b in SHELVING)
            and (a,b) not in AFFINITY and (b,a) not in AFFINITY)


def diagnose(cat: RoomCatalogue, groups: list[Group], policy: Policy) -> dict[int, tuple[float, list[str]]]:
    """Inspect local edges and seat exits. No candidate geometry is compiled."""
    items = tuple(p for group in groups for p in group)
    occupied = {q:p for p in items for q in occupied_tiles(p.site)}
    bare = cat.room.tiles - occupied.keys()
    frozen = {i for pair in bedside(items) for i in pair}
    defects = {}
    for group in groups:
        p = group[0]
        kind = p.offering.kind
        site = p.site
        if kind in FIXED or kind == Kind.CHAIR or p.offering.id in frozen:
            continue
        reasons = []
        severity = 0.
        neighbors = {occupied[q] for q in site.perimeter & occupied.keys()}
        for n in neighbors:
            if unrelated(kind, n.offering.kind):
                if kind in LARGE and n.offering.kind in LARGE:
                    severity += 4.
                    reasons.append("large contact")
                else:
                    severity += 1.65 if kind in SENSITIVE or n.offering.kind in SENSITIVE else .85
                    reasons.append("unrelated contact")
        if kind in SENSITIVE:
            edge = interaction_tiles(site) - cat.floor.landings
            used = len(edge & bare)
            if kind in SURFACE:
                used += sum(occupied[q].offering.kind == Kind.CHAIR and bool(occupied[q].site.perimeter & bare)
                            for q in edge & occupied.keys())
            loss = 1 - used / max(1,len(interaction_tiles(site)))
            if loss >= .25:
                severity += 4*loss
                reasons.append("frontage")
            if isinstance(site, RectSite) and len(site.occupied) >= 3:
                # Compare opposing strips two tiles deep. The bed head is exempt.
                for dx,dy in ((1,0),(0,1)):
                    if site.pose.back and abs(DIRECTIONS[site.pose.back][0]) == dx:
                        continue
                    reach = []
                    for sign in (-1,1):
                        u,v = dx*sign,dy*sign
                        strip = [(x+u,y+v) for x,y in site.occupied if (x+u,y+v) not in site.occupied]
                        depth = sum(1+((x+u,y+v) in bare) for x,y in strip if (x,y) in bare)
                        reach.append(depth/len(strip))
                    if abs(reach[0]-reach[1]) >= 1.75:
                        severity += .95
                        reasons.append("imbalance")
        for chair in group[1:]:
            exits = len(chair.site.perimeter & bare)
            if exits < 2:
                severity += 2.5 if not exits else .55
                reasons.append("seat access")
        if severity >= policy.threshold:
            defects[p.offering.id] = (severity, sorted(set(reasons)))
    return defects


def moved_seats(group: Group, candidate: Candidate) -> tuple[Position, ...]:
    primary = group[0].site
    x,y = primary.position
    a,b = candidate.anchor
    result = []
    for chair in group[1:]:
        dx,dy = chair.site.position[0]-x, chair.site.position[1]-y
        if isinstance(primary, RectSite) and primary.pose.width != candidate.pose.width:
            dx,dy = primary.pose.height-1-dy,dx
        result.append((a+dx,b+dy))
    return tuple(result)


def trial(state: RoomAccess, group: Group, c: Candidate, seats: tuple[Position, ...],
          stats: Stats) -> Group | None:
    """Use production inspection for the primary. Chair prefixes only remove bare cells."""
    first = group[0]
    site = state.inspect(first.offering.kind,c.anchor,c.pose)
    if not isinstance(site,Site):
        stats.veto[site.reason.name] += 1
        return None
    if not seats:
        return (Placement(first.offering,site),)
    clear = state.ordinary_clear - c.footprint
    result = [Placement(first.offering,site)]
    for chair, point in zip(group[1:],seats):
        if point not in interaction_tiles(site) or point not in clear or point in state.endpoints:
            stats.veto["chair geometry"] += 1
            return None
        clear -= {point}
        mask = state.bits.encode(clear)
        if state.bits.component(mask,state.ordinary_root) != mask:
            stats.veto["chair circulation"] += 1
            return None
        place = Site(site.room_id,point,point)
        result.append(Placement(chair.offering,place))
        if not all(p.site.perimeter & clear for p in result[1:]):
            stats.veto["chair approach"] += 1
            return None
    return tuple(result)


def rank(cat: RoomCatalogue, state: RoomAccess, group: Group, others: list[Placement],
         stats: Stats, policy: Policy) -> tuple[float, list[tuple[float, Candidate, tuple[Position,...]]]]:
    p = group[0]
    kind = p.offering.kind
    key = kind,size_of(p.offering)
    if key in cat.partitions:
        stats.hits += 1
    else:
        start = perf_counter_ns()
        cat.compile(*key)
        stats.compile_ns += perf_counter_ns()-start
        stats.builds += 1
    part = cat.partitions[key]
    # Acquisition removed old footprints and rejected poses permanently.
    # Rebuild only the mutable exclusion mask from the other groups.
    mask = (1 << len(part.candidates))-1
    for q in state.occupied.keys() | state.faces.keys():
        mask &= ~part.occupies.get(q,0)
    stats.candidates += mask.bit_count()
    pressure = Pressure(cat,others)
    field: dict[Position,float] = {}
    for item in others:
        cat._influence(kind,field,item)
    bad = {q for item in others if unrelated(kind,item.offering.kind) for q in occupied_tiles(item.site)}
    heavy = {q for item in others if kind in LARGE and item.offering.kind in LARGE for q in occupied_tiles(item.site)}
    # A source on the perimeter touches a neighbor iff it intersects
    # the corresponding shifted neighbor mask.
    def contacts(points: set[Position]) -> tuple[int, ...]:
        bits = cat.bits.encode(points)
        shifts = [dx+dy*cat.bits.stride for _,dx,dy in SIDES]
        return tuple(bits >> offset if offset>0 else bits << -offset for offset in shifts)
    bad_edges, heavy_edges = contacts(bad), contacts(heavy)
    forbidden = state.occupied.keys() | state.endpoints
    open_seats = cat.bits.all_mask & ~cat.bits.encode(forbidden)
    seat_masks: dict[Pose,int] = {}
    loss = [p.site.perimeter & state.ordinary_clear for p in others if p.offering.kind == Kind.CHAIR]
    exits = [s for s in loss if s]
    old = p.site
    pose = old.pose if isinstance(old,RectSite) else Pose()
    keep_head = kind == Kind.BED and supported(cat,p)
    current = float("-inf")
    options = []
    for i in ids(mask):
        c = part.candidates[i]
        same = c.anchor == old.position and c.pose == pose
        if group[1:] and not same:
            if c.pose not in seat_masks:
                anchors = open_seats
                for x,y in moved_seats(group,c):
                    shift = x-c.anchor[0]+(y-c.anchor[1])*cat.bits.stride
                    anchors &= open_seats >> shift if shift>=0 else open_seats << -shift
                seat_masks[c.pose] = anchors
            if not cat.bits.bits[c.anchor] & seat_masks[c.pose]:
                stats.veto["seat mask"] += 1
                continue
        edges = edge_masks(cat,c.anchor,c.pose)
        if keep_head:
            side = list(DIRECTIONS).index(c.pose.back)
            if edges[side] & cat.support[c.pose.back] != edges[side]:
                continue
        touch = bool(bad and any(a & b for a,b in zip(edges,bad_edges)))
        large = bool(heavy and any(a & b for a,b in zip(edges,heavy_edges)))
        penalty = .85*touch + 1.6*large
        if not same and (large or (touch and not old.perimeter & bad)):
            stats.veto["new contact"] += 1
            continue
        if any(s <= c.footprint for s in exits):
            penalty += 2.2
        seats = moved_seats(group,c)
        if seats:
            clear = state.ordinary_clear - c.footprint - set(seats)
            if not same and any(not (clear & {(x-1,y),(x+1,y),(x,y-1),(x,y+1)})
                                for x,y in seats):
                stats.veto["seat exit"] += 1
                continue
        score = c.base + max(-8.,min(8.,field.get(c.center,0.))) + pressure.value(kind,c.pose,edges) - penalty
        stats.scored += 1
        if same:
            current = score
        else:
            options.append((score,c,seats))
    return current, nlargest(policy.shortlist,options,key=lambda row:row[0])


def reflow(original: FurnishedRoom, cat: RoomCatalogue, policy: Policy = POLICY,
           *, observe: bool = False) -> tuple[FurnishedRoom, Stats]:
    stats = Stats()
    if not original.placements:
        return original,stats
    start = perf_counter_ns()
    groups = group_items(original.placements, original.assemblies)
    defects = diagnose(cat,groups,policy)
    stats.diagnosis_ns += perf_counter_ns()-start
    stats.flags = {i:reasons for i,(_,reasons) in defects.items()}
    if not defects:
        return original,stats
    floor, rid = cat.floor, original.room_id
    minimum = None
    seats = {i for a in original.assemblies for i in a.members[1:]}
    for _ in range(policy.visits):
        if not defects:
            break
        ident = max(defects,key=lambda i: defects[i][0])
        stats.visited.append(ident)
        del defects[ident]
        g = next(i for i,group in enumerate(groups) if group[0].offering.id == ident)
        group = groups[g]
        others = [p for i,other in enumerate(groups) if i!=g for p in other]
        start = perf_counter_ns()
        state = RoomAccess(floor,cat.room,others)
        if state.invalid_ordinary or not state.valid_mechanical:
            stats.veto["removal disconnects"] += 1
            stats.legality_ns += perf_counter_ns()-start
            continue
        stats.legality_ns += perf_counter_ns()-start
        start = perf_counter_ns()
        current, proposals = rank(cat,state,group,others,stats,policy)
        if current == float("-inf"):
            stats.veto["missing current pose"] += 1
            continue
        before = Pressure(cat,[*others,*group])
        prior = sum(before.item(p) for p in others)
        stats.score_ns += perf_counter_ns()-start
        for score, candidate, chairs in proposals:
            start = perf_counter_ns()
            stats.checks += 1
            moved = trial(state,group,candidate,chairs,stats)
            stats.legality_ns += perf_counter_ns()-start
            if moved is None:
                continue
            start = perf_counter_ns()
            after = Pressure(cat,[*others,*moved])
            gain = score-current + .7*(sum(after.item(p) for p in others)-prior)
            stats.score_ns += perf_counter_ns()-start
            if gain < policy.min_gain:
                stats.veto["gain"] += 1
                continue
            start = perf_counter_ns()
            if minimum is None:
                minimum = assess_activities(floor,rid,original.placements)
                stats.assessments += 1
            realized = assess_activities(floor,rid,[*others,*moved])
            stats.assessments += 1
            stats.assess_ns += perf_counter_ns()-start
            if any(minimum.affordances.uses[i].seated and not realized.affordances.uses[i].seated for i in seats):
                stats.veto["lost seat"] += 1
                continue
            if any(a>b for a,b in zip(minimum.capacities,realized.capacities)):
                stats.veto["capacity"] += 1
                continue
            groups[g] = moved
            minimum = realized
            stats.accepted += 1
            if observe:
                stats.moves.append({"id":ident,"gain":gain,"items":pack_items(with_groups(original,groups).placements)})
            start = perf_counter_ns()
            defects = {i:d for i,d in diagnose(cat,groups,policy).items() if i not in stats.visited}
            stats.diagnosis_ns += perf_counter_ns()-start
            break
    return (with_groups(original,groups) if stats.accepted else original),stats
