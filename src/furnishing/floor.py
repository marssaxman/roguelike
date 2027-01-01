"""Plan a floor and furnish it using independent room-local random streams."""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from floor_analysis import FloorAnalysis
from furnishing.activities import ActivityVector
from furnishing.assemblies import FurnitureAssembly
from furnishing.geometry import RectSite, SizedOffering, size_of
from furnishing.inventory import InventorySettings, furnish_room
from furnishing.model import FurnishingFloor, Placement, Site, prepare_floor
from furnishing.planning import RoomGraph, allocate_activities, analyze_exposure
from furnishing.prestige import plan_prestige
from generation_seeds import GenerationSeeds, Stream


@dataclass(frozen=True)
class FurnishedRoom:
    room_id: int
    intended: ActivityVector
    prestige: float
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
                          prestige: float) -> FurnishedRoom:
    layout, terminal = furnish_room(floor, room_id, InventorySettings(intended, seed), retain_decisions=False)
    return FurnishedRoom(room_id, intended, prestige, seed, tuple(map(physical_placement, layout.placements)),
                         layout.assemblies, terminal.reason)


def furnish_floor(analysis: FloorAnalysis | FurnishingFloor, seeds: GenerationSeeds, floor: int, *,
                  allocation_seed: int | None = None, furnishing_variant: int = 0,
                  assignments: Mapping[int,ActivityVector] | None = None,
                  room_order: Sequence[int] | None = None) -> FurnishedFloor:
    """Furnish a measured floor without evaluating its final affordances or initializing UI.

    Each room has its own stable seed and physical identities local to the room.
    Supply assignments to reuse activity intentions when planning prestige. The allocation seed
    and furnishing variant independently vary the plan and room-local draws.
    """
    architecture = prepare_floor(analysis) if isinstance(analysis,FloorAnalysis) else analysis
    exposure = analyze_exposure(RoomGraph.from_floor(architecture.analysis))
    if assignments is None:
        assignments = allocate_activities(exposure, seeds, floor, allocation_seed=allocation_seed)
    if set(assignments)!=set(architecture.analysis.rooms):
        raise ValueError("Activity assignments must cover every room")
    order = tuple(sorted(assignments)) if room_order is None else tuple(room_order)
    if len(order)!=len(assignments) or set(order)!=set(assignments):
        raise ValueError("Room order must contain every room exactly once")
    prestige = plan_prestige(architecture.analysis, exposure, assignments, seeds, floor)
    rooms = {}
    for r in order:
        seed = room_seed(seeds, floor, r, variant=furnishing_variant)
        rooms[r] = furnish_assigned_room(architecture, r, assignments[r], seed, prestige=prestige[r])
    return FurnishedFloor(architecture,dict(sorted(rooms.items())))
