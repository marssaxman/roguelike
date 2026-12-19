"""Furnishing observation, compact decision fields and playback state."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
import json
from pathlib import Path
from enum import Enum
from math import floor as floor_number, prod

import numpy as np
from numpy.typing import NDArray

from floor_analysis import analyze_floor
from furnishing_experiment import (
    AFFINITIES, Condition, Decision, ExperimentFloor, Kind, Layout, Offering, Placement, Rejection,
    Site, WeightedSite, _walk, generate_layout, prepare_density_draws, prepare_draws,
    prepare_floor, score_site, spatial_matches,
)
from furnishing_geometry import (
    Pose, PoseRejections, RectSite, RejectedPose, RoomAccess, SizedOffering, area_of, inspect_pose,
    interaction_tiles, legal_rectangular_sites, occupied_tiles, poses_for, required_tiles,
    usable_interactions, walkable_after,
)
from furnishing_rectangles import (
    DEFAULT_INTRINSIC_SIZE_FLOOR, InventoryPlan, choose_size, evaluate_poses, explicit_inventory,
    generate_rectangular_layout, prescribed_inventory,
    rectangular_matches, rectangular_score, unit_density_inventory, variable_inventory,
)
from furnishing_space import RoomSpace, SpaceRules, patch_field
from furnishing_circulation import CirculationRules, OrdinaryNetwork, endpoints, ordinary_network
from furnishing_use import OrdinaryUse, ordinary_use, room_uses
from furnishing_activities import ActivityVector, RealizedActivities, assess_activities
from furnishing_inventory import InventoryDecision, InventorySettings, OfferingDecision, generate_inventory, local_floor, nominal_budget
from furnishing_assemblies import assembly_site, evaluate_assembly_poses, potential_seats, requested_seats
from furnishing_scenarios import PRESCRIBED, scenario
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
    OPENNESS = "Openness factor"
    SPACE = "Combined empty space"
    PATCH_LOSS = "Clear patches lost"
    PATCH_VALUE = "Current clear patch value"
    IN_USE = "Interference during use"


SPACE_LAYERS = (Layer.CLEARANCE, Layer.CIRCULATION, Layer.OPENNESS, Layer.SPACE, Layer.PATCH_LOSS)
FACTOR_LAYERS = (Layer.ARCHITECTURE, Layer.AFFINITY, Layer.SPATIAL, *SPACE_LAYERS[:4], Layer.IN_USE)

FIELD_LAYERS = (Layer.ARCHITECTURE, Layer.AFFINITY, Layer.SPATIAL, Layer.WEIGHT, Layer.PROBABILITY)


@dataclass(frozen=True)
class Settings:
    seed: int = 42
    floor: int = 9
    condition: Condition = Condition.SPATIAL
    density: float | None = None
    order: str = "standard"
    mode: str = "legacy"
    scenario: str | None = None
    room_id: int | None = None
    sizes: tuple[tuple[int, tuple[int, int]], ...] = ()
    table_edges: bool = True
    alignment: bool = False
    blind_label: str | None = None
    clearance: bool = False
    circulation: bool = False
    openness: bool = False
    size_policy: str = "original"
    table_sizes: tuple[tuple[int, int], ...] = ()
    ordinary_policy: str = "existing"
    lane_reference: bool = True
    use_conflicts: bool = False
    intrinsic_size_floor: float = DEFAULT_INTRINSIC_SIZE_FLOOR

    inventory_seed: int = 11
    activities: ActivityVector = (1, 0, 0, 0)
    inventory_condition: str = "6A"
    spaciousness: float = 1.

    @property
    def inventory_settings(self) -> InventorySettings:
        return InventorySettings(self.activities, self.inventory_seed, self.inventory_condition,
                                 .15 if self.density is None else self.density, self.spaciousness)

    def recommended(self) -> "Settings":
        """Apply the reviewed local furnishing configuration to this environment."""
        return replace(self, mode="prescribed" if self.scenario else "variable",
                       condition=Condition.SPATIAL, table_edges=True, alignment=True,
                       size_policy="geometry", sizes=(), table_sizes=(),
                       intrinsic_size_floor=.05, clearance=True, circulation=True,
                       ordinary_policy="adaptive", lane_reference=True,
                       use_conflicts=False, openness=False)

    @property
    def circulation_rules(self) -> CirculationRules:
        return CirculationRules(self.ordinary_policy, self.lane_reference, self.use_conflicts)

    @property
    def rules(self) -> SpaceRules:
        return SpaceRules(self.clearance, self.circulation, self.openness)


@dataclass(frozen=True)
class Geometry:
    base: BaseMap
    floor: ExperimentFloor
    exterior: Position | None
    settings: Settings
    total: int
    offered_area: int = 0
    budget: int | None = None
    budget_stop: Offering | None = None
    initial: tuple[Placement, ...] = ()

    @property
    def placement_floor(self) -> ExperimentFloor:
        if self.settings.mode == "inventory":
            assert self.settings.room_id is not None
            return local_floor(self.floor, self.settings.room_id)
        return self.floor

    @property
    def bounds(self) -> tuple[int, int, int, int]:
        if self.settings.mode == "inventory":
            assert self.settings.room_id is not None
            (left, top), (right, bottom) = self.floor.analysis.rooms[self.settings.room_id].bounds
            return left-1, top-1, right+2, bottom+2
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
    use_values: NDArray[np.float64] | None = None
    assembly: OfferingDecision | None = None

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
                prod(influence.multiplier for influence in candidate.spatial_influences)
                if candidate.spatial_enabled else 1.0,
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
            space_values = np.asarray([(c.space.clearance, c.space.circulation, c.space.openness,
                                        c.space.factor, c.space.patches_lost)
                                       if c.space else (1., 1., 1., 1., 0.)
                                       for c in candidates], dtype=np.float64)
            space_values.flags.writeable = False
        use_values = None
        if any(c.space is not None and c.space.use_enabled for c in candidates):
            use_values = np.asarray([
                (c.space.use, c.space.use_standing, c.space.use_seated, c.space.use_critical,
                 sum(change.lost_available for change in c.space.use_changes),
                 sum(change.lost_available and change.lower_conflict for change in c.space.use_changes),
                 sum(change.lost_available and change.after_standing + change.after_seated == 0
                     for change in c.space.use_changes)) if c.space else (1.,0.,0.,0.,0.,0.,0.)
                for c in candidates], dtype=np.float64)
            use_values.flags.writeable = False
        return replace(frame, poses=poses, orientation=orientation, pose_rejected=reasons,
                       space_values=space_values, use_values=use_values)

    @property
    def bytes(self) -> int:
        return (self.sites.nbytes + self.values.nbytes + self.rejected.nbytes
                + (self.orientation.nbytes if self.orientation is not None else 0)
                + (self.pose_rejected.nbytes if self.pose_rejected is not None else 0)
                + (self.space_values.nbytes if self.space_values is not None else 0)
                + (self.use_values.nbytes if self.use_values is not None else 0))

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
        if self.orientation is not None and self.decision.offering.kind in (Kind.WORKTABLE, Kind.BOOKCASE):
            return RectSite(room, (x,y), (fx,fy), self.poses[int(self.orientation[index])])
        return Site(room, (x, y), (fx, fy))

    def layer(self, layer: Layer) -> NDArray[np.float64]:
        if layer is Layer.ELIGIBILITY:
            return np.ones(len(self.sites), dtype=np.float64)
        if layer is Layer.IN_USE:
            return self.use_values[:,0] if self.use_values is not None else np.ones(len(self.sites))
        if layer in SPACE_LAYERS:
            if self.space_values is None:
                return np.full(len(self.sites), 0.0 if layer is Layer.PATCH_LOSS else 1.0)
            return self.space_values[:, SPACE_LAYERS.index(layer)]
        return self.values[:, FIELD_LAYERS.index(layer)]

    def field_points(self, layer: Layer, orientation: int | None = None) -> dict[Position, float]:
        if self.poses and orientation is None and layer in (*FACTOR_LAYERS, Layer.PATCH_LOSS):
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
    def from_placement(cls, placement: Placement, floor: ExperimentFloor | None = None,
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
    _patch_cache: tuple[int, dict[Position, int]] | None = None
    _network_cache: tuple[int, dict[int, OrdinaryNetwork]] | None = None
    _use_cache: tuple[int, dict[int, OrdinaryUse]] | None = None
    _critical_cache: tuple[int, frozenset[Position]] | None = None

    @property
    def inventory_current(self) -> InventoryDecision | None:
        return self.inventory_history[self.position] if self.position < len(self.inventory_history) else None

    def realized_activities(self) -> RealizedActivities | None:
        if self.geometry is None or self.geometry.settings.mode != "inventory":
            return None
        if self._activity_cache is None or self._activity_cache[0] != self.position:
            room_id = self.geometry.settings.room_id
            assert room_id is not None
            self._activity_cache = self.position, assess_activities(self.geometry.floor, room_id, self.placements)
        return self._activity_cache[1]

    def patch_values(self) -> dict[Position, int]:
        if self.geometry is None:
            return {}
        if self._patch_cache is None or self._patch_cache[0] != self.position:
            self._patch_cache = self.position, patch_field(self.geometry.floor, self.placements)
        return self._patch_cache[1]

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
        if self.geometry is not None and self.geometry.settings.mode != "legacy":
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
                state = RoomAccess(geometry.floor, room, self.placements, geometry.settings.circulation_rules)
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
        site = self.current.site_at(index)
        kind = self.current.decision.offering.kind
        if self.current.poses:
            actual = self.inspect(position, orientation)
            if not isinstance(actual, Site):
                return None
            matches = rectangular_matches(kind,actual,placed,walkable_after(geometry.placement_floor,placed),
                                          table_edges=geometry.settings.table_edges, alignment=geometry.settings.alignment)
            score = rectangular_score(geometry.floor,kind,actual,placed,geometry.settings.condition,matches,geometry.settings.lane_reference)
            if geometry.settings.rules.enabled or geometry.settings.use_conflicts:
                state = RoomAccess(geometry.floor, geometry.floor.analysis.rooms[actual.room_id], placed, geometry.settings.circulation_rules)
                pose = actual.pose if isinstance(actual, RectSite) else Pose()
                checked = state.inspect(kind, position, pose)
                assert isinstance(checked, Site)
                space = RoomSpace(state, placed, geometry.settings.rules).score(
                    Placement(self.current.decision.offering, checked), state.candidate_reached)
                score = replace(score, space=space)
            assembly = self.current.assembly
            if assembly and assembly.assembly:
                occupied = frozenset(p for item in placed for p in occupied_tiles(item.site))
                capacity = len(potential_seats(geometry.floor,actual.room_id,actual,occupied))
                score = assembly_site(score,capacity,requested_seats(actual,geometry.settings.activities[1],
                                                                     assembly.assembly.seat_quantile))
            return score
        walkable = geometry.floor.walkable - {p.site.position for p in placed if p.offering.kind is not Kind.CHAIR}
        matches = spatial_matches(kind, site, placed, walkable)
        condition = geometry.settings.condition
        return score_site(geometry.floor, kind, site, placed,
                          {} if condition is Condition.ARCHITECTURE else AFFINITIES,
                          matches, condition is Condition.SPATIAL)

    def feasibility(self, kind: Kind, size: tuple[int,int]) -> Feasibility:
        if self.geometry is None:
            return Feasibility(0,frozenset(),())
        offering = SizedOffering(0,kind,size)
        sites = legal_rectangular_sites(self.geometry.floor,offering,self.placements,room_id=self.geometry.settings.room_id,
                                       circulation=self.geometry.settings.circulation_rules)
        counts = tuple(sum(isinstance(s,RectSite) and s.pose==pose for s in sites) for pose in poses_for(offering))
        return Feasibility(len(sites),frozenset(s.position for s in sites),counts,poses_for(offering))


def prepare_experiment(settings: Settings) -> tuple[Geometry, InventoryPlan]:
    if settings.mode == "inventory":
        settings.inventory_settings
        if settings.scenario == "B-19-room10":
            raise ValueError("Choose an empty room fixture for inventory generation.")
        settings = replace(settings.recommended(), mode="inventory")
    if not 0 < settings.intrinsic_size_floor <= 1:
        raise ValueError("Intrinsic size floor must be greater than zero and at most one.")
    if settings.size_policy not in ("original", "independent", "feasible", "geometry"):
        raise ValueError("Unknown size policy.")
    if settings.mode == "legacy" and (settings.rules.enabled or settings.size_policy != "original" or settings.ordinary_policy != "existing"):
        settings = replace(settings, mode="variable" if settings.density is not None else "prescribed")
    recorded = settings.scenario == "B-19-room10"
    if recorded:
        settings = replace(settings, seed=42, floor=1, room_id=10, mode="prescribed", density=None)
    seeds = GenerationSeeds(settings.seed)
    extended = settings.size_policy != "original"
    if settings.scenario and not recorded:
        base, offerings = scenario(settings.scenario)
        exterior = None
        settings = replace(settings, mode="inventory" if settings.mode == "inventory" else "prescribed", room_id=settings.room_id or 1)
        if settings.mode != "inventory":
            if extended:
                offerings = tuple(choose_size(seeds, settings.floor, item, extended=True,
                                              table_sizes=settings.table_sizes) for item in offerings)
            if settings.sizes:
                overrides = dict(settings.sizes)
                offerings = tuple(SizedOffering(item.id, item.kind, overrides[item.id]) if item.id in overrides else item
                                  for item in offerings)
            plan = explicit_inventory(seeds, settings.floor, offerings, settings.order)
    else:
        base_tower = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
        base = base_tower.levels[settings.floor - 1]
        exterior = base_tower.exterior_door if settings.floor == 1 else None
    floor = prepare_floor(analyze_floor(base, exterior_door=exterior))
    initial: tuple[Placement, ...] = ()
    if settings.scenario in ("narrow", "narrow-alternate"):
        x = 1 if settings.scenario == "narrow" else 3
        lane = ((2, 1), (2, 2), (2, 3), *((x, y) for y in range(3, 14)), (2, 13), (2, 14), (2, 15))
        floor = replace(floor, lane=lane)
    if settings.mode == "inventory":
        rid = settings.room_id if settings.room_id is not None else min(floor.analysis.rooms)
        if rid not in floor.analysis.rooms:
            raise ValueError(f"Room {rid} is absent from this floor.")
        settings = replace(settings, room_id=rid)
        budget = None if settings.inventory_condition not in ("6A","6B") else nominal_budget(
            len(floor.analysis.rooms[rid].tiles), settings.inventory_settings.density)
        return Geometry(base, floor, exterior, settings, 0, budget=budget), InventoryPlan((), budget)
    if recorded:
        # Reconstruct the saved pre-decision state using the exact existing geometry checks.
        path = Path(__file__).resolve().parent.parent / "docs" / "furnishing-experiment-3-evidence.jsonl"
        row = next(row for line in path.read_text().splitlines()
                   if (row := json.loads(line))["blind_id"] == "B-19")
        previous: list[Placement] = []
        for identity, kind, size, rid, anchor, label in row["placements"]:
            if identity == 59:
                break
            item = SizedOffering(identity, Kind(kind), tuple(size))
            pose = Pose() if label == "1x1" else next(p for p in poses_for(item) if p.label == label)
            site = inspect_pose(floor, item, previous, tuple(anchor), pose)
            if not isinstance(site, Site) or site.room_id != rid:
                raise ValueError(f"Frozen B-19 prefix cannot reproduce furnishing {identity}.")
            previous.append(Placement(item, site))
        initial = tuple(previous)
        original = variable_inventory(seeds, 1, floor, .1)
        draw = next(d for d in original.draws if d.offering.id == 59)
        if extended:
            draw = replace(draw, offering=choose_size(seeds, 1, draw.offering, extended=True,
                                                      table_sizes=settings.table_sizes))
        if settings.sizes:
            draw = replace(draw, offering=SizedOffering(59, Kind.WORKTABLE, dict(settings.sizes)[59]))
        plan = InventoryPlan((draw,))
    elif not settings.scenario:
        if settings.mode == "legacy":
            rng = seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=settings.floor)
            reverse = settings.order == "reverse"
            draws = (prepare_draws(rng, reverse=reverse) if settings.density is None else
                     prepare_density_draws(floor, settings.density, rng, reverse=reverse,
                                           shuffled=settings.order == "shuffled"))
            plan = InventoryPlan(draws)
        elif extended or settings.mode == "variable":
            plan = variable_inventory(seeds, settings.floor, floor, settings.density, settings.order,
                                      extended=extended, table_sizes=settings.table_sizes)
        elif settings.mode == "unit" and settings.density is not None:
            plan = unit_density_inventory(seeds,settings.floor,floor,settings.density,settings.order)
        else:
            if settings.density is not None:
                raise ValueError("Choose variable or unit mode for a tile-budget inventory.")
            overrides = dict(settings.sizes) if settings.sizes else PRESCRIBED if settings.mode == "prescribed" else {}
            plan = prescribed_inventory(seeds,settings.floor,overrides,settings.order)
    if settings.room_id is not None and settings.room_id not in floor.analysis.rooms:
        raise ValueError(f"Room {settings.room_id} is absent from this floor.")
    return Geometry(base, floor, exterior, settings, len(plan.draws), plan.offered_area, plan.budget,
                    plan.budget_stop, initial), plan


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
        candidates, _ = evaluate_poses(geometry.placement_floor, item, placed, condition=settings.condition,
                                   room_id=settings.room_id, table_edges=settings.table_edges,
                                   alignment=settings.alignment, rules=settings.rules,
                                   rejected=rejected, checkpoint=checkpoint, circulation=settings.circulation_rules)
    decision = replace(original.decision, resolved_offering=item, selected=None, alternative=None,
                       candidate_count=len(candidates), total_weight=sum(c.weight for c in candidates),
                       opportunities=(), spatial_mass=None, skip_reason=None)
    return replace(ObservedDecision.record_rectangular(geometry.base.shape, decision, candidates, rejected),
                   assembly=original.assembly)


def run_generation(settings: Settings, on_geometry: Callable[[Geometry], None],
                   on_decision: Callable[[ObservedDecision], None],
                   cancelled: Callable[[], bool] = lambda: False,
                   on_inventory: Callable[[InventoryDecision], None] | None = None) -> Layout | None:
    """Publish immutable fields at draw boundaries; cancellation leaves the prefix usable."""
    geometry, plan = prepare_experiment(settings)
    if cancelled():
        return None
    on_geometry(geometry)

    class Cancelled(Exception):
        pass

    def checkpoint() -> None:
        if cancelled():
            raise Cancelled

    def record(decision: Decision, candidates: Sequence[WeightedSite],
               rejected: Mapping[Position, Rejection]) -> None:
        if cancelled():
            raise Cancelled
        on_decision(ObservedDecision.record(geometry.base.shape, decision, candidates, rejected))

    current_assembly: OfferingDecision | None = None

    def record_inventory(choice: InventoryDecision) -> None:
        nonlocal current_assembly
        current_assembly = choice if isinstance(choice,OfferingDecision) and choice.assembly else None
        if on_inventory:
            on_inventory(choice)

    def record_rectangular(decision: Decision, candidates: Sequence[WeightedSite],
                           rejected: PoseRejections) -> None:
        if cancelled():
            raise Cancelled
        on_decision(replace(ObservedDecision.record_rectangular(geometry.base.shape, decision, candidates, rejected),
                            assembly=current_assembly))

    try:
        if geometry.settings.mode == "inventory":
            assert geometry.settings.room_id is not None
            layout, _ = generate_inventory(geometry.floor, geometry.settings.room_id,
                                           geometry.settings.inventory_settings, observer=record_inventory,
                                           placement_observer=record_rectangular, checkpoint=checkpoint)
            return layout
        if geometry.settings.mode != "legacy":
            return generate_rectangular_layout(geometry.floor, plan.draws, condition=geometry.settings.condition,
                                               room_id=geometry.settings.room_id, table_edges=geometry.settings.table_edges,
                                               alignment=geometry.settings.alignment, observer=record_rectangular,
                                               rules=geometry.settings.rules, size_policy=geometry.settings.size_policy,
                                               table_sizes=geometry.settings.table_sizes, initial=geometry.initial,
                                               checkpoint=checkpoint, circulation=geometry.settings.circulation_rules,
                                               intrinsic_size_floor=geometry.settings.intrinsic_size_floor)
        return generate_layout(geometry.floor, plan.draws,
                               affinities={} if settings.condition is Condition.ARCHITECTURE else AFFINITIES,
                               spatial=settings.condition is Condition.SPATIAL,
                               inspect_spatial=True, observer=record)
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
