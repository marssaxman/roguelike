"""Furnishing observation, compact decision fields and playback state."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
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
    Pose, PoseRejections, RectSite, RejectedPose, SizedOffering, area_of, inspect_pose,
    interaction_tiles, legal_rectangular_sites, occupied_tiles, poses_for, required_tiles,
    usable_interactions, walkable_after,
)
from furnishing_rectangles import (
    InventoryPlan, explicit_inventory, generate_rectangular_layout, prescribed_inventory,
    rectangular_matches, rectangular_score, unit_density_inventory, variable_inventory,
)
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
        poses = poses_for(decision.draw.offering)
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
        return replace(frame, poses=poses, orientation=orientation, pose_rejected=reasons)

    @property
    def bytes(self) -> int:
        return (self.sites.nbytes + self.values.nbytes + self.rejected.nbytes
                + (self.orientation.nbytes if self.orientation is not None else 0)
                + (self.pose_rejected.nbytes if self.pose_rejected is not None else 0))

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
        if self.orientation is not None and self.decision.draw.offering.kind in (Kind.WORKTABLE, Kind.BOOKCASE):
            return RectSite(room, (x,y), (fx,fy), self.poses[int(self.orientation[index])])
        return Site(room, (x, y), (fx, fy))

    def layer(self, layer: Layer) -> NDArray[np.float64]:
        if layer is Layer.ELIGIBILITY:
            return np.ones(len(self.sites), dtype=np.float64)
        return self.values[:, FIELD_LAYERS.index(layer)]

    def field_points(self, layer: Layer, orientation: int | None = None) -> dict[Position, float]:
        if self.poses and orientation is None and layer in (Layer.ARCHITECTURE, Layer.AFFINITY, Layer.SPATIAL):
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

    def seek(self, position: int) -> None:
        self.position = max(0, min(position, len(self.history)))

    def step(self, difference: int) -> None:
        self.seek(self.position + difference)

    @property
    def current(self) -> ObservedDecision | None:
        return self.history[self.position] if self.position < len(self.history) else None

    @property
    def placements(self) -> tuple[Placement, ...]:
        return tuple(Placement(item.decision.draw.offering, item.decision.selected.site)
                     for item in self.history[:self.position] if item.decision.selected is not None)

    @property
    def objects(self) -> tuple[VisibleObject, ...]:
        placed = self.placements
        if self.geometry is not None and self.geometry.settings.mode != "legacy":
            floor = self.geometry.floor
            reached = set(_walk(floor.analysis.arrival, walkable_after(floor,placed))[0])
            return tuple(VisibleObject.from_placement(p,floor,reached) for p in placed)
        return tuple(VisibleObject.from_placement(p) for p in placed)

    def inspect(self, position: Position, orientation: int | None = None) -> Site | RejectedPose | None:
        if self.geometry is None or self.current is None or not self.current.poses:
            return None
        index = self.current.pose_index_at(position, orientation)
        return inspect_pose(self.geometry.floor, self.current.decision.draw.offering, self.placements,
                            position,self.current.poses[index],self.geometry.settings.room_id)

    def explain(self, position: Position, orientation: int | None = None) -> WeightedSite | None:
        if self.geometry is None or self.current is None:
            return None
        index = self.current.index_at(position, orientation)
        if index is None:
            return None
        geometry = self.geometry
        placed = self.placements
        site = self.current.site_at(index)
        kind = self.current.decision.draw.offering.kind
        if self.current.poses:
            actual = self.inspect(position, orientation)
            if not isinstance(actual, Site):
                return None
            matches = rectangular_matches(kind,actual,placed,walkable_after(geometry.floor,placed),
                                          table_edges=geometry.settings.table_edges, alignment=geometry.settings.alignment)
            return rectangular_score(geometry.floor,kind,actual,placed,geometry.settings.condition,matches)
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
        sites = legal_rectangular_sites(self.geometry.floor,offering,self.placements,room_id=self.geometry.settings.room_id)
        counts = tuple(sum(isinstance(s,RectSite) and s.pose==pose for s in sites) for pose in poses_for(offering))
        return Feasibility(len(sites),frozenset(s.position for s in sites),counts,poses_for(offering))


def prepare_experiment(settings: Settings) -> tuple[Geometry, InventoryPlan]:
    seeds = GenerationSeeds(settings.seed)
    if settings.scenario:
        base, offerings = scenario(settings.scenario)
        exterior = None
        settings = replace(settings, mode="prescribed", room_id=settings.room_id or 1)
        plan = explicit_inventory(seeds, settings.floor, offerings, settings.order)
    else:
        base_tower = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
        base = base_tower.levels[settings.floor - 1]
        exterior = base_tower.exterior_door if settings.floor == 1 else None
    floor = prepare_floor(analyze_floor(base, exterior_door=exterior))
    if not settings.scenario:
        if settings.mode == "legacy":
            rng = seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=settings.floor)
            reverse = settings.order == "reverse"
            draws = (prepare_draws(rng, reverse=reverse) if settings.density is None else
                     prepare_density_draws(floor, settings.density, rng, reverse=reverse,
                                           shuffled=settings.order == "shuffled"))
            plan = InventoryPlan(draws)
        elif settings.mode == "variable":
            plan = variable_inventory(seeds,settings.floor,floor,settings.density,settings.order)
        elif settings.mode == "unit" and settings.density is not None:
            plan = unit_density_inventory(seeds,settings.floor,floor,settings.density,settings.order)
        else:
            if settings.density is not None:
                raise ValueError("Choose variable or unit mode for a tile-budget inventory.")
            overrides = dict(settings.sizes) if settings.sizes else PRESCRIBED if settings.mode == "prescribed" else {}
            plan = prescribed_inventory(seeds,settings.floor,overrides,settings.order)
    if settings.room_id is not None and settings.room_id not in floor.analysis.rooms:
        raise ValueError(f"Room {settings.room_id} is absent from this floor.")
    return Geometry(base, floor, exterior, settings, len(plan.draws), plan.offered_area, plan.budget,plan.budget_stop), plan


def run_generation(settings: Settings, on_geometry: Callable[[Geometry], None],
                   on_decision: Callable[[ObservedDecision], None],
                   cancelled: Callable[[], bool] = lambda: False) -> Layout | None:
    """Publish immutable fields at draw boundaries; cancellation leaves the prefix usable."""
    geometry, plan = prepare_experiment(settings)
    if cancelled():
        return None
    on_geometry(geometry)

    class Cancelled(Exception):
        pass

    def record(decision: Decision, candidates: Sequence[WeightedSite],
               rejected: Mapping[Position, Rejection]) -> None:
        if cancelled():
            raise Cancelled
        on_decision(ObservedDecision.record(geometry.base.shape, decision, candidates, rejected))

    def record_rectangular(decision: Decision, candidates: Sequence[WeightedSite],
                           rejected: PoseRejections) -> None:
        if cancelled():
            raise Cancelled
        on_decision(ObservedDecision.record_rectangular(geometry.base.shape, decision, candidates, rejected))

    try:
        if geometry.settings.mode != "legacy":
            return generate_rectangular_layout(geometry.floor, plan.draws, condition=geometry.settings.condition,
                                               room_id=geometry.settings.room_id, table_edges=geometry.settings.table_edges,
                                               alignment=geometry.settings.alignment, observer=record_rectangular)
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
