"""Transactional dining and writing acquisitions."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from enum import Enum
from math import ceil
from numpy.random import default_rng

from furnishing.circulation import endpoints
from furnishing.connectivity import RoomBits
from furnishing.model import (
    Decision, Draw, FurnishingFloor, Kind, Layout, Placement,
    Rejection, Site, WeightedSite,
)
from furnishing.geometry import (
    Pose, PoseRejections, RectSite, RoomAccess, SizedOffering, interaction_tiles,
    occupied_tiles, poses_for, sizes_for, walkable_after,
)
from furnishing.placement import (
    evaluate_poses, rectangular_matches, rectangular_score, size_summary, size_weights, _select,
)
from furnishing.space import RoomSpace
from furnishing.use import chair_approachable
from maze.basemap import Position


class AssemblyKind(str, Enum):
    DINING_SET = "dining set"
    WRITING_STATION = "writing station"


OfferingKind = Kind | AssemblyKind
ASSEMBLY_PRIMARY = {AssemblyKind.DINING_SET: Kind.WORKTABLE, AssemblyKind.WRITING_STATION: Kind.DESK}


@dataclass(frozen=True)
class AssemblySite(WeightedSite):
    potential: int = 0
    requested: int = 1
    seating_factor: float = 1.

    @property
    def weight(self) -> float:
        return super().weight * self.seating_factor


@dataclass(frozen=True)
class AssemblyConstruction:
    requested: int
    potential: int
    achieved: int
    primary_poses: int
    chair_attempts: int
    rejected_chair_candidates: int
    shortfall: str | None
    seat_quantile: float


def requested_seats(site: Site, eating: float, quantile: float) -> int:
    if not isinstance(site, RectSite):
        return 1
    perimeter = len(site.interactions)
    return min(10, max(1, ceil(perimeter*(.35+.2*eating/(.5+eating)+.2*quantile))))


class SeatAccess:
    """Ordinary prefix masks shared across hypothetical assembly surfaces.

    Potential seating needs a reachable component and endpoint survival,
    rather than shortest distances or a particular circulation witness.
    Chairs are excluded from the ordinary clear mask.
    """

    def __init__(self, floor: FurnishingFloor, room_id: int, occupied: frozenset[Position]) -> None:
        room = floor.analysis.rooms[room_id]
        self.tiles = room.tiles
        self.bits = RoomBits(room.tiles)
        self.required = endpoints(floor,room)
        self.root_bit = self.bits.bits[min(self.required)] if self.required else 0
        self.required_mask = self.bits.encode(self.required)
        self.clear_mask = self.bits.encode(room.tiles - occupied)

    def potential(self, site: Site) -> frozenset[Position]:
        remaining = self.clear_mask & ~self.bits.encode(occupied_tiles(site) & self.tiles)
        reached = self.bits.component(remaining,self.root_bit)
        seats = frozenset(p for p in interaction_tiles(site)-self.required
                          if self.bits.bits.get(p,0) & reached)
        if len(self.required)<2 or reached & self.required_mask != self.required_mask:
            # Match OrdinaryNetwork.critical for disconnected prefixes.
            return seats
        return frozenset(p for p in seats
                         if self.bits.component(remaining & ~self.bits.bits[p],self.root_bit,
                                                targets=self.required_mask) & self.required_mask
                         == self.required_mask)


def potential_seats(floor: FurnishingFloor, room_id: int, site: Site,
                    occupied: frozenset[Position], access: SeatAccess | None = None) -> frozenset[Position]:
    # A non-endpoint seat in the reached component has an ordinary approach
    # (its predecessor). Its removal must also preserve required connections.
    return (access or SeatAccess(floor,room_id,occupied)).potential(site)


def feasible_assembly(state: RoomAccess, kind: AssemblyKind, checkpoint: Callable[[], None]) -> bool:
    primary = ASSEMBLY_PRIMARY[kind]
    occupied = frozenset(state.occupied)
    access = SeatAccess(state.floor,state.room.id,occupied)
    for size in sizes_for(primary):
        checkpoint()
        for pose in poses_for(SizedOffering(0,primary,size)):
            for anchor in sorted(state.room.tiles - state.occupied.keys()):
                site = state.inspect(primary,anchor,pose)
                if isinstance(site,Site) and potential_seats(state.floor,state.room.id,site,occupied,access):
                    return True
    return False


def assembly_site(score: WeightedSite, potential: int, requested: int) -> AssemblySite:
    return AssemblySite(score.site, score.architectural_factors, score.influences,
                        score.spatial_influences, score.space,
                        potential, requested, min(1.,potential/requested)**2)


def evaluate_assembly_poses(floor: FurnishingFloor, room_id: int, item: SizedOffering,
                            placed: Sequence[Placement], eating: float, seat_quantile: float,
                            rejected: PoseRejections | None = None,
                            checkpoint: Callable[[], None] = lambda: None, *,
                            contexts: dict[int, RoomSpace] | None = None,
                            access_contexts: dict[int, RoomAccess] | None = None,
                            seat_access: SeatAccess | None = None) -> list[AssemblySite]:
    candidates = evaluate_poses(floor,item,placed,room_id=room_id,
                                 rejected=rejected,checkpoint=checkpoint,contexts=contexts,
                                 access_contexts=access_contexts)
    occupied = frozenset(p for member in placed for p in occupied_tiles(member.site))
    access = seat_access or SeatAccess(floor,room_id,occupied)
    result = []
    for index, candidate in enumerate(candidates):
        if index % 100 == 0:
            checkpoint()
        site = candidate.site
        seats = potential_seats(floor,room_id,site,occupied,access)
        if seats:
            result.append(assembly_site(candidate,len(seats),requested_seats(site,eating,seat_quantile)))
        elif rejected is not None:
            rejected[site.position,site.pose if isinstance(site,RectSite) else Pose()] = Rejection.NO_ASSEMBLY_SEAT
    return result


def assembly_quality(site: WeightedSite) -> float:
    assert isinstance(site, AssemblySite)
    return site.seating_factor


def build_assembly(floor: FurnishingFloor, room_id: int, kind: AssemblyKind,
                   placed: Sequence[Placement], identity: int, seed: int, index: int,
                   eating: float, checkpoint: Callable[[], None], observed: bool
                   ) -> tuple[Layout, AssemblyConstruction, list[AssemblySite], PoseRejections]:
    primary = ASSEMBLY_PRIMARY[kind]
    catalog = sizes_for(primary)
    size_q = float(default_rng([seed,index,2]).random())
    pose_q = float(default_rng([seed,index,3]).random())
    seat_q = float(default_rng([seed,index,4]).random())
    nominal = SizedOffering(identity,primary,catalog[int(size_q*len(catalog))],size_q)
    evaluated: list[tuple[SizedOffering,list[AssemblySite],PoseRejections]] = []
    summaries = []
    contexts: dict[int,RoomSpace] = {}
    access_contexts: dict[int,RoomAccess] = {}
    occupied = frozenset(p for member in placed for p in occupied_tiles(member.site))
    access = SeatAccess(floor,room_id,occupied)
    for size in catalog:
        item = SizedOffering(identity,primary,size,size_q)
        rejected: PoseRejections = {}
        candidates = evaluate_assembly_poses(floor,room_id,item,placed,eating,seat_q,
                                             rejected if observed else None,checkpoint,
                                             contexts=contexts,access_contexts=access_contexts,
                                             seat_access=access)
        evaluated.append((item,candidates,rejected))
        summaries.append(size_summary(size,1/len(catalog),candidates,assembly_quality))
    weights = size_weights(summaries)
    total = sum(weights)
    if not total:
        raise RuntimeError("Assembly feasibility disagreed with primary pose enumeration.")
    target = size_q*total
    chosen = max(i for i,w in enumerate(weights) if w)
    for i,w in enumerate(weights):
        target -= w
        if target < 0:
            chosen = i
            break
    item,candidates,rejected = evaluated[chosen]
    choices = tuple(replace(summary,probability=weight/total) for summary,weight in zip(summaries,weights))
    decision = replace(_select(candidates,Draw(nominal,pose_q)),resolved_offering=item,size_choices=choices)
    selected = decision.selected
    assert isinstance(selected,AssemblySite)
    surface = Placement(item,selected.site)
    provisional = [*placed,surface]
    decisions = [decision]
    members: list[Position] = []
    attempts = rejected_count = 0
    room = floor.analysis.rooms[room_id]
    requested = selected.requested
    # Each added chair leaves the earlier member chairs ordinarily approachable.
    for member_index in range(requested):
        checkpoint()
        state = RoomAccess(floor,room,provisional)
        assert state.ordinary is not None
        network = state.ordinary.network
        space = RoomSpace(state,provisional)
        chair = SizedOffering(identity+member_index+1,Kind.CHAIR)
        seats = []
        attempts += 1
        for point in sorted(interaction_tiles(surface.site) & network.reached - network.endpoints):
            result = state.inspect(Kind.CHAIR,point,Pose())
            if not isinstance(result,Site):
                rejected_count += 1
                continue
            reached = network.reached_after({point})
            if not all(chair_approachable(p,reached) for p in (*members,point)):
                rejected_count += 1
                continue
            matches = rectangular_matches(Kind.CHAIR,result,provisional,walkable_after(floor,provisional))
            factors = space.score(Placement(chair,result),state.candidate_reached)
            seats.append(rectangular_score(floor,Kind.CHAIR,result,provisional,matches,factors))
        if not seats:
            break
        quantile = float(default_rng([seed,index,5,member_index]).random())
        selected_chair = _select(seats,Draw(chair,quantile))
        assert selected_chair.selected is not None
        provisional.append(Placement(chair,selected_chair.selected.site))
        decisions.append(selected_chair)
        members.append(selected_chair.selected.site.position)
    if not members:
        raise RuntimeError("Assembly first-seat proof disagreed with construction; nothing committed.")
    info = AssemblyConstruction(requested,selected.potential,len(members),sum(s.poses for s in choices),
                                attempts,rejected_count,
                                "No further eligible seat" if len(members)<requested else None,seat_q)
    return Layout(tuple(provisional),tuple(decisions)),info,candidates,rejected
