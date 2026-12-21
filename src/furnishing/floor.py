"""Physical floor generation using independent room-local random streams."""
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from time import perf_counter

from floor_analysis import FloorAnalysis
from furnishing.activities import ActivityVector, RealizedActivities, assess_activities
from furnishing.assemblies import AssemblyKind
from furnishing.geometry import RectSite, SizedOffering, size_of
from furnishing.inventory import InventoryDecision, InventorySettings, furnish_room
from furnishing.model import FurnishingFloor, Placement, Site, prepare_floor
from furnishing.planning import allocate_activities
from generation_seeds import GenerationSeeds, Stream


@dataclass(frozen=True)
class FurnitureAssembly:
    kind: AssemblyKind
    members: tuple[int, ...]


@dataclass(frozen=True)
class FurnishedRoom:
    room_id: int
    intended: ActivityVector
    seed: int
    placements: tuple[Placement, ...]
    assemblies: tuple[FurnitureAssembly, ...]
    stop_reason: str | None


@dataclass(frozen=True)
class FurnishedFloor:
    architecture: FurnishingFloor
    rooms: dict[int,FurnishedRoom]

    @property
    def placements(self) -> tuple[Placement, ...]:
        return tuple(item for room in self.rooms.values() for item in room.placements)

    def assess_room(self, room_id: int) -> RealizedActivities:
        return assess_activities(self.architecture,room_id,self.rooms[room_id].placements)


def room_seed(seeds: GenerationSeeds, floor: int, room_id: int, *, variant: int = 0) -> int:
    key = (room_id,variant) if variant else (room_id,)
    return int(seeds.rng(Stream.ROOM_FURNISHING,floor=floor,key=key).integers(0,2**32,dtype="uint64"))


def physical_placement(item: Placement) -> Placement:
    """Retain identity and final geometry without candidate-time reachability or draws."""
    site = item.site
    physical: Site
    if isinstance(site,RectSite):
        pose = type(site.pose)(site.pose.width,site.pose.height,site.pose.back)
        physical = RectSite(site.room_id,site.position,site.working_face,pose)
    else:
        physical = Site(site.room_id,site.position,site.working_face)
    return Placement(SizedOffering(item.offering.id,item.offering.kind,size_of(item.offering)),physical)


def furnish_assigned_room(floor: FurnishingFloor, room_id: int, intended: ActivityVector, seed: int, *,
                          timing: Callable[[float,float],None] | None = None) -> FurnishedRoom:
    assemblies: list[FurnitureAssembly] = []
    def record_assembly(decision: InventoryDecision) -> None:
        if isinstance(decision.selected,AssemblyKind):
            assemblies.append(FurnitureAssembly(decision.selected,tuple(p.offering.id for p in decision.members)))
    start = perf_counter() if timing else 0.
    layout,terminal = furnish_room(floor,room_id,InventorySettings(intended,seed),observer=record_assembly,
                                   retain_decisions=False)
    generated = perf_counter() if timing else 0.
    room = FurnishedRoom(room_id,intended,seed,tuple(map(physical_placement,layout.placements)),
                         tuple(assemblies),terminal.reason)
    if timing:
        timing(generated-start,perf_counter()-generated)
    return room


def furnish_floor(analysis: FloorAnalysis | FurnishingFloor, seeds: GenerationSeeds, floor: int, *,
                  allocation_seed: int | None = None, furnishing_variant: int = 0,
                  assignments: Mapping[int,ActivityVector] | None = None,
                  room_order: Sequence[int] | None = None) -> FurnishedFloor:
    """Furnish a measured floor without evaluating its final affordances or initializing UI.

    Each room has its own stable seed and physical identities local to the room.
    Supply assignments to reuse an already computed plan. Optional historical
    seed overrides are for reproducibility and remain independent of geometry.
    """
    architecture = prepare_floor(analysis) if isinstance(analysis,FloorAnalysis) else analysis
    if assignments is None:
        assignments = allocate_activities(architecture.analysis,seeds,floor,allocation_seed=allocation_seed)
    if set(assignments)!=set(architecture.analysis.rooms):
        raise ValueError("Activity assignments must cover every room")
    order = tuple(sorted(assignments)) if room_order is None else tuple(room_order)
    if len(order)!=len(assignments) or set(order)!=set(assignments):
        raise ValueError("Room order must contain every room exactly once")
    rooms = {r:furnish_assigned_room(architecture,r,assignments[r],room_seed(seeds,floor,r,variant=furnishing_variant)) for r in order}
    return FurnishedFloor(architecture,dict(sorted(rooms.items())))
