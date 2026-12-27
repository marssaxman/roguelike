"""Tower Lab's acquisition playback and explicit fresh-catalogue probes."""
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import Enum
from math import floor as floor_number, exp

from floor_analysis import analyze_floor
from furnishing import allocate_activities, room_seed
from furnishing.catalogue import RoomCatalogue, ids
from furnishing.connectivity import RoomBits
from furnishing.model import FurnishingFloor, Kind, Placement, Site, Rejection, _walk, prepare_floor
from furnishing.geometry import Pose, RectSite, RejectedPose, RoomAccess, SizedOffering, occupied_tiles, poses_for, interaction_tiles, required_tiles
from furnishing.circulation import OrdinaryNetwork, endpoints, ordinary_network
from furnishing.activities import ActivityDemand
from furnishing.assessment import OrdinaryUse, RealizedActivities, assess_activities, room_uses
from furnishing.inventory import InventoryDecision, InventorySettings, Layout, furnish_room, local_floor
from tower_lab_scenarios import scenario
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import BaseMap, Position, Tile
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower


class Layer(str, Enum):
    MAP = "Floor plan"
    WEIGHT = "Fresh catalogue weights"
    STATIC = "Static preferences"
    INFLUENCE = "Spatial influence"
    ELIGIBILITY = "Exact legality probe"


@dataclass(frozen=True)
class Settings:
    seed: int = 42
    floor: int = 9
    scenario: str | None = None
    room_id: int | None = None
    inventory_seed: int = 11
    activities: ActivityDemand = (1, 0, 0, 0)
    spaciousness: float = 1.
    planned: bool = False

    @property
    def inventory_settings(self) -> InventorySettings:
        return InventorySettings(self.activities, self.inventory_seed, self.spaciousness)


@dataclass(frozen=True)
class Geometry:
    base: BaseMap
    floor: FurnishingFloor
    exterior: Position | None
    settings: Settings
    initial: tuple[Placement, ...] = ()

    @property
    def placement_floor(self) -> FurnishingFloor:
        assert self.settings.room_id is not None
        return local_floor(self.floor, self.settings.room_id)

    @property
    def bounds(self) -> tuple[int, int, int, int]:
        xs, ys = (self.base.tiles != Tile.VOID).nonzero()
        return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


@dataclass(frozen=True)
class Feasibility:
    poses: int
    anchors: frozenset[Position]
    by_orientation: tuple[int, ...]
    orientations: tuple[Pose, ...]
    weights: dict[Position, float]
    static: dict[Position, float]
    influence: dict[Position, float]

    def field(self, layer: Layer) -> dict[Position, float]:
        if layer is Layer.ELIGIBILITY:
            return {p: 1. for p in self.anchors}
        if layer is Layer.STATIC:
            return self.static
        if layer is Layer.INFLUENCE:
            return self.influence
        return self.weights


@dataclass
class Playback:
    geometry: Geometry | None = None
    history: list[InventoryDecision] = field(default_factory=list)
    inventory_history: list[InventoryDecision] = field(default_factory=list)
    position: int = 0
    complete: bool = False
    playing: bool = False
    final: tuple[Placement, ...] | None = None
    _activity_cache: tuple[int, RealizedActivities] | None = None
    _network_cache: tuple[int, dict[int, OrdinaryNetwork]] | None = None
    _use_cache: tuple[int, dict[int, OrdinaryUse]] | None = None

    @property
    def inventory_current(self) -> InventoryDecision | None:
        return self.inventory_history[self.position] if self.position < len(self.inventory_history) else None

    @property
    def current(self) -> InventoryDecision | None:
        return self.history[self.position] if self.position < len(self.history) else None

    @property
    def steps(self) -> int:
        return len(self.history) + int(self.final is not None)

    @property
    def placements(self) -> tuple[Placement, ...]:
        if self.final is not None and self.position == self.steps:
            return self.final
        initial = self.geometry.initial if self.geometry else ()
        return (*initial, *(p for event in self.history[:self.position] for p in event.members))

    def finish(self, placements: tuple[Placement, ...]) -> None:
        self.final = placements
        self._activity_cache = self._network_cache = self._use_cache = None

    def seek(self, position: int) -> None:
        self.position = max(0, min(position, self.steps))

    def step(self, difference: int) -> None:
        self.seek(self.position + difference)

    def realized_activities(self) -> RealizedActivities | None:
        if self.geometry is None:
            return None
        if self._activity_cache is None or self._activity_cache[0] != self.position:
            rid = self.geometry.settings.room_id
            assert rid is not None
            self._activity_cache = self.position, assess_activities(self.geometry.floor, rid, self.placements)
        return self._activity_cache[1]

    def circulation_networks(self) -> dict[int, OrdinaryNetwork]:
        if self.geometry is None:
            return {}
        if self._network_cache and self._network_cache[0] == self.position:
            return self._network_cache[1]
        floor = self.geometry.floor
        occupied = frozenset(point for item in self.placements for point in occupied_tiles(item.site))
        networks = {rid: ordinary_network(endpoints(floor, room), room.tiles - occupied)
                    for rid, room in floor.analysis.rooms.items()}
        self._network_cache = self.position, networks
        return networks

    def circulation_uses(self) -> dict[int, OrdinaryUse]:
        if self.geometry is None:
            return {}
        if self._use_cache and self._use_cache[0] == self.position:
            return self._use_cache[1]
        floor = self.geometry.floor
        placed = self.placements
        occupied = {point: item for item in placed for point in occupied_tiles(item.site)}
        reached = frozenset(_walk(floor.analysis.arrival, floor.walkable - occupied.keys())[0])
        uses = {}
        for rid, network in self.circulation_networks().items():
            uses.update(room_uses(floor, tuple(p for p in placed if p.site.room_id == rid), occupied, network, reached))
        self._use_cache = self.position, uses
        return uses

    def circulation_bottlenecks(self) -> frozenset[Position]:
        critical = set()
        if self.geometry:
            rid = self.geometry.settings.room_id
            assert rid is not None
            network = self.circulation_networks()[rid]
            bits = RoomBits(network.clear)
            root = bits.bits.get(min(network.endpoints), 0) if network.endpoints else 0
            for point in network.clear - network.endpoints:
                remaining = bits.all_mask & ~bits.bits[point]
                if bits.component(remaining, root) != remaining:
                    critical.add(point)
        return frozenset(critical)

    def inspect(self, position: Position) -> Site | RejectedPose | None:
        if self.geometry is None or self.current is None:
            return None
        primary = self.current.members[0]
        pose = primary.site.pose if isinstance(primary.site, RectSite) else Pose()
        room = self.geometry.floor.analysis.rooms[primary.site.room_id]
        return RoomAccess(self.geometry.floor, room, self.placements).inspect(primary.offering.kind, position, pose)

    def feasibility(self, kind: Kind, size: tuple[int, int]) -> Feasibility:
        """Rebuild a fresh partition for the current prefix, without historical exclusions.

        Static and dynamic fields describe the selected engine. The exact
        probe tests surviving poses independently of the election stream.
        """
        poses = poses_for(SizedOffering(0, kind, size))
        counts = [0] * len(poses)
        legal: set[Position] = set()
        weights: dict[Position, float] = {}
        static: dict[Position, float] = {}
        influence: dict[Position, float] = {}
        if self.geometry:
            floor = self.geometry.placement_floor
            rid = self.geometry.settings.room_id
            assert rid is not None
            room = floor.analysis.rooms[rid]
            catalogue = RoomCatalogue(floor, room)
            catalogue.commit(self.placements)
            partition = catalogue.compile(kind, size)
            state = RoomAccess(floor, room, self.placements)
            for i in ids(partition.available):
                candidate = partition.candidates[i]
                point = candidate.anchor
                weight = catalogue.candidate_weight(kind, candidate)
                intrinsic = exp(candidate.base)
                weights[point] = weights.get(point, 0.) + weight
                static[point] = static.get(point, 0.) + intrinsic
                influence[point] = influence.get(point, 0.) + weight/intrinsic
                if isinstance(state.inspect(kind, point, candidate.pose), Site):
                    legal.add(point)
                    counts[poses.index(candidate.pose)] += 1
        return Feasibility(sum(counts), frozenset(legal), tuple(counts), poses, weights, static, influence)


def prepare_geometry(settings: Settings) -> Geometry:
    settings.inventory_settings
    if settings.scenario:
        base = scenario(settings.scenario)
        exterior = None
    else:
        seeds = GenerationSeeds(settings.seed)
        base_tower = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
        base = base_tower.levels[settings.floor - 1]
        exterior = base_tower.exterior_door if settings.floor == 1 else None
    floor = prepare_floor(analyze_floor(base, exterior_door=exterior))
    if settings.scenario in ("narrow", "narrow-alternate"):
        x = 1 if settings.scenario == "narrow" else 3
        lane = ((2, 1), (2, 2), (2, 3), *((x, y) for y in range(3, 14)), (2, 13), (2, 14), (2, 15))
        floor = replace(floor, lane=lane)
    rid = settings.room_id if settings.room_id is not None else min(floor.analysis.rooms)
    if rid not in floor.analysis.rooms:
        raise ValueError(f"Room {rid} is absent from this floor.")
    if settings.planned and not settings.scenario:
        seeds = GenerationSeeds(settings.seed)
        activities = allocate_activities(floor.analysis,seeds,settings.floor)[rid]
        settings = replace(settings, activities=activities, inventory_seed=room_seed(seeds,settings.floor,rid), spaciousness=1.)
    return Geometry(base, floor, exterior, replace(settings, room_id=rid))


def run_generation(settings: Settings, on_geometry: Callable[[Geometry], None],
                   on_inventory: Callable[[InventoryDecision], None],
                   cancelled: Callable[[], bool] = lambda: False) -> Layout | None:
    geometry = prepare_geometry(settings)
    if cancelled():
        return None
    on_geometry(geometry)

    class Cancelled(Exception):
        pass

    def checkpoint() -> None:
        if cancelled():
            raise Cancelled

    try:
        assert geometry.settings.room_id is not None
        layout, _ = furnish_room(geometry.floor, geometry.settings.room_id,
                                 geometry.settings.inventory_settings, observer=on_inventory,
                                 checkpoint=checkpoint, initial=geometry.initial)
        return layout
    except Cancelled:
        return None


@dataclass
class Viewport:
    """The transform used for drawing and picking, in output pixels."""

    rect: tuple[int, int, int, int]
    bounds: tuple[int, int, int, int]
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0

    @property
    def cell(self) -> float:
        _, _, w, h = self.rect
        x0, y0, x1, y1 = self.bounds
        return max(1.0, min(w / (x1 - x0), h / (y1 - y0)) * self.zoom)

    @property
    def origin(self) -> tuple[float, float]:
        x, y, w, h = self.rect
        x0, y0, x1, y1 = self.bounds
        return (x + w / 2 - (x0 + x1) * self.cell / 2 + self.pan_x,
                y + h / 2 - (y0 + y1) * self.cell / 2 + self.pan_y)

    def tile_rect(self, point: Position) -> tuple[float, float, float, float]:
        x, y = self.origin
        return x + point[0] * self.cell, y + point[1] * self.cell, self.cell, self.cell

    def pick(self, x: float, y: float) -> Position | None:
        left, top, w, h = self.rect
        if not (left <= x < left + w and top <= y < top + h):
            return None
        ox, oy = self.origin
        point = floor_number((x - ox) / self.cell), floor_number((y - oy) / self.cell)
        x0, y0, x1, y1 = self.bounds
        return point if x0 <= point[0] < x1 and y0 <= point[1] < y1 else None

    def zoom_at(self, x: float, y: float, multiplier: float) -> None:
        ox, oy = self.origin
        tile_x, tile_y = (x - ox) / self.cell, (y - oy) / self.cell
        self.zoom = min(12.0, max(0.3, self.zoom * multiplier))
        ox, oy = self.origin
        self.pan_x += x - (ox + tile_x * self.cell)
        self.pan_y += y - (oy + tile_y * self.cell)

    def fit(self) -> None:
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0.0


@dataclass(frozen=True)
class GenerationFinished:
    seconds: float
    cancelled: bool
    error: str | None = None
    placements: tuple[Placement, ...] | None = None
