"""Furnishing observation, compact decision fields and playback state."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from enum import Enum
from math import floor as floor_number, prod

import numpy as np
from numpy.typing import NDArray

from floor_analysis import analyze_floor
from furnishing.model import (
    Decision, FurnishingFloor, Kind, Layout, Offering, Placement, Rejection,
    Site, WeightedSite, _walk, prepare_floor,
)
from furnishing.geometry import (
    Pose, PoseRejections, RectSite, RejectedPose, RoomAccess, SizedOffering,
    interaction_tiles, legal_rectangular_sites, occupied_tiles, poses_for, required_tiles,
    usable_interactions, walkable_after,
)
from furnishing.placement import evaluate_poses, rectangular_matches, rectangular_score
from furnishing.space import RoomSpace
from furnishing.circulation import OrdinaryNetwork, endpoints, ordinary_network
from furnishing.use import OrdinaryUse, ordinary_use, room_uses
from furnishing.activities import ActivityDemand, RealizedActivities, assess_activities
from furnishing import allocate_activities, room_seed
from furnishing.inventory import InventoryDecision, InventorySettings, furnish_room, local_floor
from furnishing.assemblies import assembly_site, evaluate_assembly_poses, potential_seats, requested_seats
from tower_lab_scenarios import scenario
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import BaseMap, Position, Tile
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower


class Layer(str, Enum):
    MAP = "Floor plan"
    ARCHITECTURE = "Architectural suitability"
    AFFINITY = "Neighborhood affinity"
    SPATIAL = "Spatial affinity"
    WEIGHT = "Combined weight"
    PROBABILITY = "Selection probability"
    ELIGIBILITY = "Geometric eligibility"
    CLEARANCE = "Functional clearance"
    CIRCULATION = "Circulation conflict"
    SPACE = "Combined empty space"


SPACE_LAYERS = (Layer.CLEARANCE, Layer.CIRCULATION, Layer.SPACE)
FACTOR_LAYERS = (Layer.ARCHITECTURE, Layer.AFFINITY, Layer.SPATIAL, *SPACE_LAYERS)

FIELD_LAYERS = (Layer.ARCHITECTURE, Layer.AFFINITY, Layer.SPATIAL, Layer.WEIGHT, Layer.PROBABILITY)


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
class ObservedDecision:
    decision: Decision
    # Each candidate has one anchor and one canonical interaction position today.
    # Preserve both, independently of its identity and the numerical fields.
    sites: NDArray[np.int16]  # room, anchor x/y, working face x/y
    values: NDArray[np.float64]  # architecture, coarse factor, spatial factor, weight, probability
    rejected: NDArray[np.uint8]  # zero means legal
    poses: tuple[Pose, ...] = ()
    orientation: NDArray[np.uint8] | None = None
    pose_rejected: NDArray[np.uint8] | None = None
    space_values: NDArray[np.float64] | None = None
    assembly: InventoryDecision | None = None

    @classmethod
    def record(cls, shape: tuple[int, int], decision: Decision, candidates: Sequence[WeightedSite],
               rejected: Mapping[Position, Rejection]) -> "ObservedDecision":
        sites = np.empty((len(candidates), 5), dtype=np.int16)
        values = np.empty((len(candidates), len(FIELD_LAYERS)), dtype=np.float64)
        reasons = np.full(shape, Rejection.OUTSIDE_ROOM, dtype=np.uint8)
        for point, reason in rejected.items():
            reasons[point] = reason
        for index, candidate in enumerate(candidates):
            site = candidate.site
            sites[index] = (site.room_id, *site.position, *site.working_face)
            weight = candidate.weight
            values[index] = (
                candidate.architectural_weight,
                prod(influence.factor for influence in candidate.influences),
                prod(influence.multiplier for influence in candidate.spatial_influences),
                weight, weight / decision.total_weight if decision.total_weight else 0.0,
            )
            reasons[site.position] = 0
        for array in (sites, values, reasons):
            array.flags.writeable = False
        return cls(decision, sites, values, reasons)

    @classmethod
    def record_rectangular(cls, shape: tuple[int, int], decision: Decision,
                           candidates: Sequence[WeightedSite], rejected: PoseRejections) -> "ObservedDecision":
        poses = poses_for(decision.offering)
        indices = {pose: index for index, pose in enumerate(poses)}
        frame = cls.record(shape, decision, candidates, {point: reason for (point, _), reason in rejected.items()})
        orientation = np.empty(len(candidates), dtype=np.uint8)
        reasons = np.full((len(poses), *shape), Rejection.OUTSIDE_ROOM, dtype=np.uint8)
        for (point, pose), reason in rejected.items():
            reasons[(indices[pose], *point)] = reason
        for index, candidate in enumerate(candidates):
            site = candidate.site
            pose = site.pose if isinstance(site, RectSite) else Pose()
            orientation[index] = indices[pose]
            reasons[(indices[pose], *site.position)] = 0
        orientation.flags.writeable = reasons.flags.writeable = False
        space_values = None
        if any(candidate.space is not None for candidate in candidates):
            space_values = np.asarray([(c.space.clearance, c.space.circulation, c.space.total_factor)
                                       if c.space else (1., 1., 1.)
                                       for c in candidates], dtype=np.float64)
            space_values.flags.writeable = False
        return replace(frame, poses=poses, orientation=orientation, pose_rejected=reasons,
                       space_values=space_values)

    @property
    def bytes(self) -> int:
        return (self.sites.nbytes + self.values.nbytes + self.rejected.nbytes
                + (self.orientation.nbytes if self.orientation is not None else 0)
                + (self.pose_rejected.nbytes if self.pose_rejected is not None else 0)
                + (self.space_values.nbytes if self.space_values is not None else 0))

    def indices_at(self, position: Position, pose_index: int | None = None) -> NDArray[np.intp]:
        matches = (self.sites[:, 1] == position[0]) & (self.sites[:, 2] == position[1])
        if pose_index is not None and self.orientation is not None:
            matches &= self.orientation == pose_index
        return np.flatnonzero(matches)

    def index_at(self, position: Position, pose_index: int | None = None) -> int | None:
        matches = self.indices_at(position, pose_index)
        return int(matches[np.argmax(self.values[matches, 4])]) if len(matches) else None

    def anchor_probability(self, position: Position) -> float:
        return float(self.values[self.indices_at(position), 4].sum())

    @cached_property
    def anchor_count(self) -> int:
        return len(np.unique(self.sites[:, 1:3], axis=0))

    @cached_property
    def orientation_counts(self) -> tuple[int, ...]:
        return tuple(int(np.count_nonzero(self.orientation == i)) for i in range(len(self.poses)))

    def pose_index_at(self, position: Position, orientation: int | None) -> int:
        if orientation is not None:
            return orientation
        index = self.index_at(position)
        return int(self.orientation[index]) if index is not None and self.orientation is not None else 0

    def rejection_at(self, position: Position, orientation: int | None) -> Rejection | None:
        reason = int(self.pose_rejected[(orientation, *position)]) if orientation is not None and self.pose_rejected is not None else int(self.rejected[position])
        return Rejection(reason) if reason else None

    def site_at(self, index: int) -> Site:
        room, x, y, fx, fy = map(int, self.sites[index])
        if self.orientation is not None and self.decision.offering.kind in (Kind.WORKTABLE, Kind.BOOKCASE, Kind.BED, Kind.BATHTUB, Kind.SETTEE, Kind.CHEST):
            return RectSite(room, (x,y), (fx,fy), self.poses[int(self.orientation[index])])
        return Site(room, (x, y), (fx, fy))

    def layer(self, layer: Layer) -> NDArray[np.float64]:
        if layer is Layer.ELIGIBILITY:
            return np.ones(len(self.sites), dtype=np.float64)
        if layer in SPACE_LAYERS:
            if self.space_values is None:
                return np.ones(len(self.sites))
            return self.space_values[:, SPACE_LAYERS.index(layer)]
        return self.values[:, FIELD_LAYERS.index(layer)]

    def field_points(self, layer: Layer, orientation: int | None = None) -> dict[Position, float]:
        if self.poses and orientation is None and layer in FACTOR_LAYERS:
            orientation = 0
        points: dict[Position, float] = {}
        for i, (site, value) in enumerate(zip(self.sites, self.layer(layer))):
            if orientation is not None and self.orientation is not None and self.orientation[i] != orientation:
                continue
            point = int(site[1]), int(site[2])
            points[point] = 1.0 if layer is Layer.ELIGIBILITY else points.get(point,0.0) + float(value)
        return points


@dataclass(frozen=True)
class VisibleObject:
    """The presentation of one furnishing, independent of its footprint size."""

    offering: Offering
    anchor: Position
    occupied: tuple[Position, ...]
    interaction_positions: tuple[Position, ...]
    pose: Pose | None = None
    required: tuple[Position, ...] = ()
    reachable: tuple[Position, ...] = ()

    @classmethod
    def from_placement(cls, placement: Placement, floor: FurnishingFloor | None = None,
                       reached: set[Position] | None = None) -> "VisibleObject":
        site = placement.site
        accessible = usable_interactions(floor,site,reached) if floor is not None and reached is not None else interaction_tiles(site)
        return cls(placement.offering, site.position, tuple(sorted(occupied_tiles(site))),
                   tuple(sorted(interaction_tiles(site))), site.pose if isinstance(site,RectSite) else None,
                   tuple(sorted(required_tiles(site))), tuple(sorted(accessible)))


@dataclass(frozen=True)
class Feasibility:
    poses: int
    anchors: frozenset[Position]
    by_orientation: tuple[int, ...]
    orientations: tuple[Pose,...] = ()


@dataclass
class Playback:
    """Position is the count of committed decisions; the next draw is pre-placement."""

    geometry: Geometry | None = None
    history: list[ObservedDecision] = field(default_factory=list)
    position: int = 0
    complete: bool = False
    playing: bool = False
    alternative: tuple[int, ObservedDecision] | None = None
    inventory_history: list[InventoryDecision] = field(default_factory=list)
    _activity_cache: tuple[int, RealizedActivities] | None = None
    _network_cache: tuple[int, dict[int, OrdinaryNetwork]] | None = None
    _use_cache: tuple[int, dict[int, OrdinaryUse]] | None = None
    _critical_cache: tuple[int, frozenset[Position]] | None = None

    @property
    def inventory_current(self) -> InventoryDecision | None:
        return self.inventory_history[self.position] if self.position < len(self.inventory_history) else None

    def realized_activities(self) -> RealizedActivities | None:
        if self.geometry is None:
            return None
        if self._activity_cache is None or self._activity_cache[0] != self.position:
            room_id = self.geometry.settings.room_id
            assert room_id is not None
            self._activity_cache = self.position, assess_activities(self.geometry.floor, room_id, self.placements)
        return self._activity_cache[1]

    def seek(self, position: int) -> None:
        new_position = max(0, min(position, len(self.history)))
        if new_position != self.position:
            self.alternative = None
        self.position = new_position

    def step(self, difference: int) -> None:
        self.seek(self.position + difference)

    @property
    def actual_current(self) -> ObservedDecision | None:
        return self.history[self.position] if self.position < len(self.history) else None

    @property
    def current(self) -> ObservedDecision | None:
        if self.alternative and self.alternative[0] == self.position:
            return self.alternative[1]
        return self.actual_current

    @property
    def placements(self) -> tuple[Placement, ...]:
        initial = self.geometry.initial if self.geometry is not None else ()
        placed = list(initial)
        for item in self.history[:self.position]:
            if item.assembly is not None:
                placed.extend(item.assembly.members)
            elif item.decision.selected is not None:
                placed.append(Placement(item.decision.offering,item.decision.selected.site))
        return tuple(placed)

    @property
    def objects(self) -> tuple[VisibleObject, ...]:
        placed = self.placements
        if self.geometry is not None:
            floor = self.geometry.floor
            reached = set(_walk(floor.analysis.arrival, walkable_after(floor,placed))[0])
            return tuple(VisibleObject.from_placement(p,floor,reached) for p in placed)
        return tuple(VisibleObject.from_placement(p) for p in placed)

    def circulation_networks(self, footprint: frozenset[Position] = frozenset(),
                             room_id: int | None = None) -> dict[int, OrdinaryNetwork]:
        if self.geometry is None:
            return {}
        if not footprint and self._network_cache and self._network_cache[0] == self.position:
            networks = self._network_cache[1]
            return networks if room_id is None else {room_id: networks[room_id]}
        floor = self.geometry.floor
        occupied = frozenset(point for item in self.placements for point in occupied_tiles(item.site))
        networks = {rid: ordinary_network(endpoints(floor, room), room.tiles - occupied - footprint)
                    for rid, room in floor.analysis.rooms.items() if room_id is None or rid == room_id}
        if not footprint and room_id is None:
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
        global_reached = frozenset(_walk(floor.analysis.arrival, floor.walkable - occupied.keys())[0])
        uses = {}
        for rid, network in self.circulation_networks().items():
            local = tuple(p for p in placed if p.site.room_id == rid)
            uses.update(room_uses(floor, local, occupied, network, global_reached))
        self._use_cache = self.position, uses
        return uses

    def circulation_bottlenecks(self) -> frozenset[Position]:
        if self._critical_cache is None or self._critical_cache[0] != self.position:
            self._critical_cache = self.position, frozenset(
                point for network in self.circulation_networks().values()
                for point in network.witness - network.endpoints if network.critical(point))
        return self._critical_cache[1]

    def candidate_circulation(self, anchor: Position, orientation: int | None = None
                              ) -> tuple[OrdinaryNetwork, OrdinaryNetwork] | None:
        if self.geometry is None or self.current is None or not self.current.poses:
            return None
        pose = self.current.poses[self.current.pose_index_at(anchor,orientation)]
        footprint = pose.footprint(anchor)
        for rid, room in self.geometry.floor.analysis.rooms.items():
            if footprint <= room.tiles and (self.geometry.settings.room_id is None or rid == self.geometry.settings.room_id):
                before = self.circulation_networks(room_id=rid)[rid]
                after = self.circulation_networks(footprint,rid)[rid]
                return before,after
        return None

    def candidate_use(self, site: Site, network: OrdinaryNetwork) -> OrdinaryUse | None:
        if self.geometry is None or self.current is None:
            return None
        candidate = Placement(self.current.decision.offering, site)
        occupied = {point: item for item in (*self.placements, candidate) for point in occupied_tiles(item.site)}
        return ordinary_use(self.geometry.floor, candidate, occupied, network.reached, network, {})

    def inspect_context(self, position: Position, orientation: int | None = None
                        ) -> tuple[Site | RejectedPose | None, frozenset[Position]]:
        if self.geometry is None or self.current is None or not self.current.poses:
            return None, frozenset()
        geometry = self.geometry
        index = self.current.pose_index_at(position, orientation)
        for rid, room in geometry.floor.analysis.rooms.items():
            if position in room.tiles and (geometry.settings.room_id is None or rid == geometry.settings.room_id):
                state = RoomAccess(geometry.floor, room, self.placements)
                result = state.inspect(self.current.decision.offering.kind, position, self.current.poses[index])
                if isinstance(result,Site) and self.current.assembly is not None:
                    if not potential_seats(geometry.floor,rid,result,frozenset(state.occupied)):
                        return RejectedPose(Rejection.NO_ASSEMBLY_SEAT,position),frozenset()
                return result, frozenset(state.candidate_reached) if isinstance(result, Site) else frozenset()
        return RejectedPose(Rejection.OUTSIDE_ROOM, position), frozenset()

    def inspect(self, position: Position, orientation: int | None = None) -> Site | RejectedPose | None:
        return self.inspect_context(position, orientation)[0]

    def explain(self, position: Position, orientation: int | None = None) -> WeightedSite | None:
        if self.geometry is None or self.current is None:
            return None
        index = self.current.index_at(position, orientation)
        if index is None:
            return None
        geometry = self.geometry
        placed = self.placements
        kind = self.current.decision.offering.kind
        actual = self.inspect(position, orientation)
        if not isinstance(actual, Site):
            return None
        matches = rectangular_matches(kind, actual, placed, walkable_after(geometry.placement_floor, placed))
        score = rectangular_score(geometry.floor, kind, actual, placed, matches)
        state = RoomAccess(geometry.floor, geometry.floor.analysis.rooms[actual.room_id], placed)
        pose = actual.pose if isinstance(actual, RectSite) else Pose()
        checked = state.inspect(kind, position, pose)
        assert isinstance(checked, Site)
        space = RoomSpace(state, placed).score(Placement(self.current.decision.offering, checked), state.candidate_reached)
        score = replace(score, space=space)
        assembly = self.current.assembly
        if assembly and assembly.assembly:
            occupied = frozenset(p for item in placed for p in occupied_tiles(item.site))
            capacity = len(potential_seats(geometry.floor, actual.room_id, actual, occupied))
            score = assembly_site(score, capacity, requested_seats(actual, geometry.settings.activities[1],
                                                                   assembly.assembly.seat_quantile))
        return score

    def feasibility(self, kind: Kind, size: tuple[int,int]) -> Feasibility:
        if self.geometry is None:
            return Feasibility(0,frozenset(),())
        offering = SizedOffering(0,kind,size)
        sites = legal_rectangular_sites(self.geometry.floor,offering,self.placements,room_id=self.geometry.settings.room_id)
        counts = tuple(sum((s.pose if isinstance(s, RectSite) else Pose()) == pose for s in sites) for pose in poses_for(offering))
        return Feasibility(len(sites),frozenset(s.position for s in sites),counts,poses_for(offering))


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


def alternative_frame(geometry: Geometry, placed: tuple[Placement, ...], original: ObservedDecision,
                      size: tuple[int, int], checkpoint: Callable[[], None] | None = None) -> ObservedDecision:
    settings = geometry.settings
    item = SizedOffering(original.decision.offering.id, original.decision.offering.kind, size)
    rejected: PoseRejections = {}
    candidates: Sequence[WeightedSite]
    if original.assembly and original.assembly.assembly:
        assert settings.room_id is not None
        candidates = evaluate_assembly_poses(geometry.placement_floor,settings.room_id,item,placed,
                                             settings.activities[1],original.assembly.assembly.seat_quantile,
                                             rejected,checkpoint or (lambda:None))
    else:
        assert settings.room_id is not None
        candidates = evaluate_poses(geometry.placement_floor, item, placed, room_id=settings.room_id,
                                       rejected=rejected, checkpoint=checkpoint)
    decision = replace(original.decision, resolved_offering=item, selected=None, alternative=None,
                       candidate_count=len(candidates), total_weight=sum(c.weight for c in candidates),
                       skip_reason=None)
    return replace(ObservedDecision.record_rectangular(geometry.base.shape, decision, candidates, rejected),
                   assembly=original.assembly)


def run_generation(settings: Settings, on_geometry: Callable[[Geometry], None],
                   on_decision: Callable[[ObservedDecision], None],
                   cancelled: Callable[[], bool] = lambda: False,
                   on_inventory: Callable[[InventoryDecision], None] | None = None) -> Layout | None:
    """Publish immutable fields at draw boundaries; cancellation leaves the prefix usable."""
    geometry = prepare_geometry(settings)
    if cancelled():
        return None
    on_geometry(geometry)

    class Cancelled(Exception):
        pass

    def checkpoint() -> None:
        if cancelled():
            raise Cancelled

    current_assembly: InventoryDecision | None = None

    def record_inventory(choice: InventoryDecision) -> None:
        nonlocal current_assembly
        current_assembly = choice if choice.assembly else None
        if on_inventory:
            on_inventory(choice)

    def record_rectangular(decision: Decision, candidates: Sequence[WeightedSite],
                           rejected: PoseRejections) -> None:
        if cancelled():
            raise Cancelled
        on_decision(replace(ObservedDecision.record_rectangular(geometry.base.shape, decision, candidates, rejected),
                            assembly=current_assembly))

    try:
        assert geometry.settings.room_id is not None
        layout, _ = furnish_room(geometry.floor, geometry.settings.room_id,
                                       geometry.settings.inventory_settings, observer=record_inventory,
                                       placement_observer=record_rectangular, checkpoint=checkpoint)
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
