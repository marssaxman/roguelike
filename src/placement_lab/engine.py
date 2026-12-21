"""Stochastic lazy-catalogue furnishing with exact elected-site validation."""
from collections import Counter
from random import Random
from time import perf_counter
from collections.abc import Sequence

from furnishing import FurnishingFloor, Kind, Placement, Site
from furnishing.activities import ActivityVector
from furnishing.assemblies import ASSEMBLY_PRIMARY, AssemblyKind, OfferingKind, requested_seats
from furnishing.floor import FurnishedRoom, FurnitureAssembly, physical_placement
from furnishing.geometry import Pose, RoomAccess, SizedOffering, sizes_for, interaction_tiles
from furnishing.inventory import InventorySettings, SAFETY_DRAWS, local_floor
from furnishing.use import chair_approachable
from placement_lab.catalogue import RoomCatalogue, Statistics, lottery
from placement_lab.demand import demand_weights

def validate(catalogue: RoomCatalogue, state: RoomAccess, kind: Kind, point: tuple[int,int], pose: Pose) -> Site | None:
    now=perf_counter()
    stats=catalogue.stats
    result=state.inspect(kind,point,pose)
    stats.seconds['validation']+=perf_counter()-now
    stats.counts['validations']+=1
    band=str(min(9,int(10*len(state.occupied)/len(state.room.tiles)))) 
    stats.occupancy['attempt_'+band]+=1
    if not isinstance(result,Site):
        stats.rejects[result.reason.name]+=1
        stats.occupancy['reject_'+band]+=1
        return None
    return result

def grow_assembly(catalogue: RoomCatalogue, surface: Placement, eating: float, rng: Random) -> list[Placement]:
    """Grow a provisional assembly. A zero-seat primary leaves no state changes."""
    stats=catalogue.stats
    members=[surface]
    requested=requested_seats(surface.site,eating,rng.random())
    for _ in range(requested):
        state=RoomAccess(catalogue.floor,catalogue.room,[*catalogue.placed,*members])
        stats.counts['access_contexts']+=1
        network=state.ordinary.network
        options=sorted(interaction_tiles(surface.site)&network.reached-network.endpoints)
        rng.shuffle(options)
        for point in options:
            site=validate(catalogue,state,Kind.CHAIR,point,Pose())
            if site is None:
                continue
            stats.counts['seat_tests']+=1
            reached=network.reached_after({point})
            if not all(chair_approachable(p,reached) for p in [*(m.site.position for m in members[1:]),point]):
                continue
            members.append(Placement(SizedOffering(surface.offering.id+len(members),Kind.CHAIR),site))
            break
        else:
            break
    return members if len(members)>1 else []

def acquire(catalogue: RoomCatalogue, offering: OfferingKind, identity: int, demand: float,
            eating: float, rng: Random) -> list[Placement]:
    stats=catalogue.stats
    primary=ASSEMBLY_PRIMARY[offering] if isinstance(offering,AssemblyKind) else offering
    free=len(catalogue.room.tiles)-len(catalogue.occupied)
    # A size has one vote independently of its number of possible anchors.
    # Favor a broad range around an area target bounded by available space.
    target=max(1.,min(free*.22,1.5+1.2*demand))
    sizes=list(sizes_for(primary))
    weights=[1/(1+abs(w*h-target)/target)**2 for w,h in sizes]
    state: RoomAccess | None = None
    while sizes:
        index=lottery(weights,rng)
        size=sizes.pop(index)
        weights.pop(index)
        partition=catalogue.compile(primary,size)
        mask=partition.available
        while mask:
            selected=catalogue.sample(primary,partition,mask,rng)
            candidate=partition.candidates[selected]
            if state is None:
                state=RoomAccess(catalogue.floor,catalogue.room,catalogue.placed)
                stats.counts['access_contexts']+=1
            site=validate(catalogue,state,primary,candidate.anchor,candidate.pose)
            if site is not None:
                item=Placement(SizedOffering(identity,primary,size),site)
                if not isinstance(offering,AssemblyKind):
                    return [item]
                begin=perf_counter()
                members=grow_assembly(catalogue,item,eating,rng)
                stats.seconds['assembly_inclusive']+=perf_counter()-begin
                if members:
                    return members
                stats.counts['failed_assemblies']+=1
                # Only this assembly attempt is excluded. The primary can
                # still be elected by an independent table acquisition.
            else:
                partition.available &= ~(1<<selected)
                stats.counts['monotonic_rejects']+=1
            mask &= ~(1<<selected)
            stats.counts['placement_retries']+=1
        stats.counts['exhausted_sizes']+=1
        if sizes:
            stats.counts['size_retries']+=1
    return []

def furnish(floor: FurnishingFloor, room_id: int, intended: ActivityVector, seed: int,
            stats: Statistics | None = None, initial: Sequence[Placement] = ()) -> FurnishedRoom:
    stats=stats if stats is not None else Statistics()
    settings=InventorySettings(intended,seed)
    floor=local_floor(floor,room_id)
    start=perf_counter()
    catalogue=RoomCatalogue(floor,floor.analysis.rooms[room_id],stats)
    if initial:
        catalogue.commit(tuple(p for p in initial if p.site.room_id==room_id))
    stats.seconds['initialize']+=perf_counter()-start
    counts: Counter[OfferingKind]=Counter(p.offering.kind for p in catalogue.placed)
    assemblies: list[FurnitureAssembly]=[]
    dining: set[int]=set()
    reason='safety bound'
    # Independent stable room stream. No dependency on catalogue order of other rooms.
    rng=Random((seed<<32)|0x504C4142)
    for _ in range(SAFETY_DRAWS):
        start=perf_counter()
        demands,stop=demand_weights(floor,room_id,catalogue.placed,settings,counts,frozenset(dining))
        options=[d for d in demands if d.weight>0]
        stats.seconds['inventory']+=perf_counter()-start
        while options:
            chosen=lottery([d.weight for d in options]+[stop],rng)
            if chosen==len(options):
                reason='STOP drawn'
                break
            demand=options.pop(chosen)
            identity=max((p.offering.id for p in catalogue.placed),default=0)+1
            members=acquire(catalogue,demand.kind,identity,sum(demand.contributions)+demand.induced,intended[1],rng)
            if members:
                catalogue.commit(members)
                counts[demand.kind]+=1
                stats.counts['acquisitions']+=1
                if isinstance(demand.kind,AssemblyKind):
                    assemblies.append(FurnitureAssembly(demand.kind,tuple(p.offering.id for p in members)))
                    if demand.kind is AssemblyKind.DINING_SET:
                        dining.add(identity)
                break
            stats.counts['inventory_retries']+=1
        else:
            reason='no feasible demand'
            break
        if reason=='STOP drawn':
            break
    now=perf_counter()
    result=FurnishedRoom(room_id,intended,seed,tuple(map(physical_placement,catalogue.placed)),tuple(assemblies),reason)
    stats.seconds['record']+=perf_counter()-now
    stats.counts['objects']=len(result.placements)
    stats.counts['compiled_kinds']=len({kind for kind,_ in catalogue.partitions})
    return result
