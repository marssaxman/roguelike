"""Furnishing observation, compact decision fields and playback state."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from math import floor as floor_number, prod

import numpy as np
from numpy.typing import NDArray

from floor_analysis import analyze_floor
from furnishing_experiment import (
    AFFINITIES, Condition, Decision, ExperimentFloor, Kind, Layout, Offering, Placement, Rejection,
    Site, WeightedSite, generate_layout, prepare_density_draws, prepare_draws,
    prepare_floor, score_site, spatial_matches,
)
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


@dataclass(frozen=True)
class Geometry:
    base: BaseMap
    floor: ExperimentFloor
    exterior: Position | None
    settings: Settings
    total: int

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

    @property
    def bytes(self) -> int:
        return self.sites.nbytes + self.values.nbytes + self.rejected.nbytes

    def index_at(self, position: Position) -> int | None:
        matches = np.flatnonzero((self.sites[:, 1] == position[0]) & (self.sites[:, 2] == position[1]))
        return int(matches[0]) if len(matches) else None

    def site_at(self, index: int) -> Site:
        room, x, y, fx, fy = map(int, self.sites[index])
        return Site(room, (x, y), (fx, fy))

    def layer(self, layer: Layer) -> NDArray[np.float64]:
        if layer is Layer.ELIGIBILITY:
            return np.ones(len(self.sites), dtype=np.float64)
        return self.values[:, FIELD_LAYERS.index(layer)]


@dataclass(frozen=True)
class VisibleObject:
    """The presentation of one furnishing, independent of its footprint size."""

    offering: Offering
    anchor: Position
    occupied: tuple[Position, ...]
    interaction_positions: tuple[Position, ...]

    @classmethod
    def from_placement(cls, placement: Placement) -> "VisibleObject":
        site = placement.site
        return cls(placement.offering, site.position, (site.position,), (site.working_face,))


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
        return tuple(VisibleObject.from_placement(p) for p in self.placements)

    def explain(self, position: Position) -> WeightedSite | None:
        if self.geometry is None or self.current is None:
            return None
        index = self.current.index_at(position)
        if index is None:
            return None
        geometry = self.geometry
        placed = self.placements
        site = self.current.site_at(index)
        kind = self.current.decision.draw.offering.kind
        walkable = geometry.floor.walkable - {p.site.position for p in placed if p.offering.kind is not Kind.CHAIR}
        matches = spatial_matches(kind, site, placed, walkable)
        condition = geometry.settings.condition
        return score_site(geometry.floor, kind, site, placed,
                          {} if condition is Condition.ARCHITECTURE else AFFINITIES,
                          matches, condition is Condition.SPATIAL)


def run_generation(settings: Settings, on_geometry: Callable[[Geometry], None],
                   on_decision: Callable[[ObservedDecision], None],
                   cancelled: Callable[[], bool] = lambda: False) -> Layout | None:
    """Publish immutable fields at draw boundaries; cancellation leaves the prefix usable."""
    seeds = GenerationSeeds(settings.seed)
    base_tower = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    if cancelled():
        return None
    base = base_tower.levels[settings.floor - 1]
    exterior = base_tower.exterior_door if settings.floor == 1 else None
    floor = prepare_floor(analyze_floor(base, exterior_door=exterior))
    rng = seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=settings.floor)
    reverse = settings.order == "reverse"
    draws = (prepare_draws(rng, reverse=reverse) if settings.density is None else
             prepare_density_draws(floor, settings.density, rng, reverse=reverse,
                                   shuffled=settings.order == "shuffled"))
    on_geometry(Geometry(base, floor, exterior, settings, len(draws)))

    class Cancelled(Exception):
        pass

    def record(decision: Decision, candidates: Sequence[WeightedSite],
               rejected: Mapping[Position, Rejection]) -> None:
        if cancelled():
            raise Cancelled
        on_decision(ObservedDecision.record(base.shape, decision, candidates, rejected))

    try:
        return generate_layout(floor, draws, affinities={} if settings.condition is Condition.ARCHITECTURE else AFFINITIES,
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
