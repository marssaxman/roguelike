"""Architecture, provenance and room-local furnishing for the matched experiment."""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from enum import Enum, IntEnum
from hashlib import sha256
from math import exp, fsum, log, sqrt
from pathlib import Path
import sys
import json
from time import perf_counter
from typing import Any, cast

import numpy as np
from numpy.random import Generator, default_rng

from activity_lab.allocation import Allocation, Condition, Parameters, allocate
from floor_analysis import FloorAnalysis, analyze_floor
from furnishing import ActivityVector, FurnishingFloor, InventorySettings, Kind, Placement, Pose, RectSite, Site, SizedOffering, assess_activities, furnish_room, prepare_floor
from furnishing.geometry import occupied_tiles
from generation_seeds import GENERATOR_REVISION, GenerationSeeds, Stream
from maze.basemap import BaseMap, Position
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower

ACTIVITIES = ("cooking", "eating", "reading", "writing")
DENSITY = .03
MIX = (.30, .30, .20, .20)
PRIMARY = ((42, 8), (42, 7))
ROOM_SAMPLE = ((42, 8, 2), (42, 8, 5), (42, 8, 6), (42, 7, 4), (42, 7, 12))
ALLOCATION_SEED = 20261220
PRESENTATION_SEED = 916307
ENGINE_REVISION = "7b0d745cf81475c475d2692e61cf1c18c107ced1"
PARAMETERS = Parameters()


class ExperimentStream(IntEnum):
    # Independent IDs following the five existing production streams.
    ALLOCATION = 6
    STICK_BREAKING = 7
    ROOM_FURNISHING = 8
    PRESENTATION = 9


@dataclass(frozen=True)
class Case:
    tower_seed: int
    floor: int
    condition: Condition
    allocation_seed: int = ALLOCATION_SEED

    @property
    def key(self) -> str:
        return f"{self.tower_seed}-{self.floor}-{self.allocation_seed}-{self.condition.value}"


@dataclass(frozen=True)
class Architecture:
    base: BaseMap
    floor: FurnishingFloor


def architecture(seed: int, level: int) -> Architecture:
    if not 1 <= level < TOWER_STORIES:
        raise ValueError("Choose an ordinary floor below the summit.")
    geometry = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, GenerationSeeds(seed).rng(Stream.GEOMETRY))
    base = geometry.levels[level - 1]
    return Architecture(base, prepare_floor(analyze_floor(base, exterior_door=geometry.exterior_door if level == 1 else None)))


def allocation_rng(case: Case) -> Generator:
    stream = ExperimentStream.STICK_BREAKING if case.condition is Condition.F else ExperimentStream.ALLOCATION
    return default_rng([int(stream), case.floor, case.tower_seed, case.allocation_seed])


def room_seed(case: Case, room: int) -> int:
    # Fixed across conditions and allocation seeds; matches the actual room identity.
    rng = default_rng([int(ExperimentStream.ROOM_FURNISHING), case.floor, case.tower_seed, room])
    return int(rng.integers(0, 2**32, dtype="uint64"))


def demands(areas: Mapping[int, int], density: float = DENSITY) -> dict[str, float]:
    return {a: sum(areas.values()) * density * fraction for a, fraction in zip(ACTIVITIES, MIX)}


def allocate_floor(analysis: FloorAnalysis, case: Case, parameters: Parameters = PARAMETERS,
                   density: float = DENSITY) -> Allocation[int, str]:
    areas = {i: len(r.tiles) for i, r in sorted(analysis.rooms.items())}
    return allocate(areas, demands(areas, density), case.condition, parameters, allocation_rng(case))


def vector(row: Mapping[str, float]) -> ActivityVector:
    return row["cooking"], row["eating"], row["reading"], row["writing"]


def canonical(value: Any) -> Any:
    """Plain JSON for compact physical records and stable cache fingerprints."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(k): canonical(v) for k, v in value.items()}
    if isinstance(value, (set, frozenset)):
        return [canonical(v) for v in sorted(value)]
    if isinstance(value, (list, tuple)):
        return [canonical(v) for v in value]
    return value


def json_bytes(value: Any) -> bytes:
    return json.dumps(canonical(value), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def fingerprint(floor: FurnishingFloor) -> str:
    return sha256(json_bytes(asdict(floor))).hexdigest()


def engine_fingerprint() -> str:
    """Include the actual engine source and relevant numeric environment."""
    source = Path(__file__).resolve().parents[1] / "furnishing"
    digest = sha256()
    for path in sorted(source.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


ENGINE_FINGERPRINT = engine_fingerprint()
ENVIRONMENT = {"python": ".".join(map(str, sys.version_info[:3])), "numpy": np.__version__}
CACHE_SCHEMA = 1


def cache_key(floor_hash: str, room: int, activities: ActivityVector, seed: int) -> str:
    return sha256(json_bytes([CACHE_SCHEMA, ENGINE_REVISION, ENGINE_FINGERPRINT, ENVIRONMENT,
                              GENERATOR_REVISION, floor_hash, room, activities, seed, 1.])).hexdigest()


def placement_record(p: Placement) -> dict[str, Any]:
    return cast(dict[str, Any], canonical(asdict(p)))


def restore_placement(record: Mapping[str, Any]) -> Placement:
    item, site = record["offering"], record["site"]
    offering = SizedOffering(item["id"], Kind(item["kind"]), tuple(item.get("size", (1, 1))), item.get("size_quantile"))
    point: Position = tuple(site["position"])
    face: Position = tuple(site["working_face"])
    if "pose" in site:
        placement_site: Site = RectSite(site["room_id"], point, face, Pose(**site["pose"]),
                                       frozenset(tuple(p) for p in site["available"]))
    else:
        placement_site = Site(site["room_id"], point, face)
    return Placement(offering, placement_site)


def generate_room(floor: FurnishingFloor, room: int, activities: ActivityVector, seed: int) -> dict[str, Any]:
    start = perf_counter()
    layout, terminal = furnish_room(floor, room, InventorySettings(activities, seed))
    realized = assess_activities(floor, room, layout.placements)
    occupied = sum(len(occupied_tiles(p.site)) for p in layout.placements)
    return {"placements": [placement_record(p) for p in layout.placements], "realized": canonical(asdict(realized)),
            "occupied": occupied, "stop": terminal.reason, "seconds": perf_counter() - start}


def entropy(values: Sequence[float]) -> float:
    total = fsum(values)
    return -fsum((x / total) * log(x / total) for x in values if x) if total else 0.


def intended_metrics(areas: Mapping[int, int], result: Allocation[int, str]) -> dict[str, float]:
    rows = list(result.matrix.values())
    loads = [fsum(row.values()) for row in rows]
    occupied = [row for row, load in zip(rows, loads) if load > 0]
    def mean(numbers: Sequence[float]) -> float:
        return fsum(numbers) / len(numbers) if numbers else 0.
    area_values = list(areas.values())
    area_mean, load_mean = mean(area_values), mean(loads)
    cross = fsum((a-area_mean)*(l-load_mean) for a,l in zip(area_values, loads))
    variance = sqrt(fsum((a-area_mean)**2 for a in area_values) * fsum((l-load_mean)**2 for l in loads))
    totals = {a: fsum(row[a] for row in rows) for a in ACTIVITIES}
    entropies = [entropy([row[a] for row in rows]) / log(len(rows)) for a in ACTIVITIES if totals[a] and len(rows)>1]
    effective = [exp(entropy([row[a] for row in rows])) for a in ACTIVITIES if totals[a]]
    quantities = [q for a in ACTIVITIES for q in result.quantities[a]]
    densities = [l/a for l,a in zip(loads,area_values)]
    density_mean = mean(densities)
    metrics = {
        "empty_fraction": 1 - len(occupied) / len(rows),
        "activities_per_occupied_room": mean([float(sum(x>0 for x in row.values())) for row in occupied]),
        "mean_room_intensity": load_mean,
        "room_intensity_sd": sqrt(mean([(x-load_mean)**2 for x in loads])),
        "max_room_intensity": max(loads),
        "mean_tile_density": fsum(loads)/sum(area_values),
        "room_density_sd": sqrt(mean([(d-density_mean)**2 for d in densities])),
        "activity_entropy": mean(entropies),
        "effective_rooms": mean(effective),
        "mean_dominance": mean([max(row.values())/fsum(row.values()) for row in occupied]),
        "mixture_entropy": mean([entropy(list(row.values()))/log(len(ACTIVITIES)) for row in occupied]),
        "area_load_correlation": cross/variance if variance else 0.,
        "draw_count": float(sum(result.draws.values())),
        "mean_quantity": mean(quantities),
        "largest_quantity": max(quantities, default=0.),
    }

    for activity in ACTIVITIES:
        shares = [row[activity] for row in rows]
        h = entropy(shares)
        quantities_for_activity = result.quantities[activity]
        metrics[f"{activity}_entropy"] = h/log(len(rows)) if totals[activity] and len(rows)>1 else 0.
        metrics[f"{activity}_effective_rooms"] = exp(h) if totals[activity] else 0.
        metrics[f"{activity}_draw_count"] = float(result.draws[activity])
        metrics[f"{activity}_mean_quantity"] = mean(quantities_for_activity)
        metrics[f"{activity}_largest_quantity"] = max(quantities_for_activity, default=0.)
    return metrics
