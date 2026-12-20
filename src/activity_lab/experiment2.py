"""Matched experiment-two allocation, provenance, and compact room generation."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from enum import Enum
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Any, cast
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import json

from numpy.random import default_rng

from activity_lab.allocation import Allocation
from activity_lab.allocation2 import Method, distribute
from activity_lab.experiment import (
    ACTIVITIES, PARAMETERS, DENSITY, MIX, ENVIRONMENT, ExperimentStream,
    ENGINE_FINGERPRINT, architecture, fingerprint, json_bytes, canonical,
)
from activity_lab.vocabulary import ALL_ACTIVITIES, assess_expanded
from furnishing import ActivityVector, FurnishingFloor, InventorySettings, Kind, Placement, Pose, RectSite, Site, SizedOffering, furnish_room, occupied_tiles
from furnishing.experimental import ExpandedActivityVector
from furnishing.geometry import BedPose
from generation_seeds import GENERATOR_REVISION

ARCHITECTURES = ((42,8), (42,7), (6,6), (109,3))
ALLOCATION_SEEDS = tuple(range(20261220,20261225))
REVIEW_FLOORS = ((42,8), (109,3))
ROOM_SAMPLE = ((42,8,2), (42,7,4), (42,8,5), (6,6,6), (109,3,8))
MIX2 = (.15,.15,.10,.10,.15,.10,.15,.10)
PRESENTATION_SEED = 830271
ENGINE_REVISION = "41d6abb"
CONTINUITY_REVISION = "09bc1d7"
ALLOCATOR_REVISION = "aacb4fb"
EVALUATOR_FINGERPRINT = sha256((Path(__file__).parent/"vocabulary.py").read_bytes()).hexdigest()


class Vocabulary(str, Enum):
    V1 = "V1"
    V2 = "V2"


@dataclass(frozen=True)
class Case2:
    tower_seed: int
    floor: int
    method: Method
    vocabulary: Vocabulary
    allocation_seed: int
    furnishing_variant: int = 0

    @property
    def key(self) -> str:
        return f"{self.tower_seed}-{self.floor}-{self.allocation_seed}-{self.furnishing_variant}-{self.vocabulary.value}-{self.method.value}"


def case_from_record(record: Mapping[str, Any]) -> Case2:
    c = record["case"]
    return Case2(c["tower_seed"],c["floor"],Method(c["method"]),Vocabulary(c["vocabulary"]),
                 c["allocation_seed"],c["furnishing_variant"])


def primary_cases() -> list[Case2]:
    return [Case2(seed,level,method,vocab,allocation_seed)
            for seed,level in ARCHITECTURES for allocation_seed in ALLOCATION_SEEDS
            for vocab in Vocabulary for method in Method]


def replication_cases() -> list[Case2]:
    return [Case2(seed,level,method,vocab,ALLOCATION_SEEDS[0],1)
            for seed,level in REVIEW_FLOORS for vocab in Vocabulary for method in Method]


def total_demand(areas: Mapping[int,int], vocabulary: Vocabulary) -> dict[str,float]:
    names, mixture = (ACTIVITIES,MIX) if vocabulary is Vocabulary.V1 else (ALL_ACTIVITIES,MIX2)
    total = sum(areas.values())*DENSITY
    return {a: total*fraction for a,fraction in zip(names,mixture)}


def allocate_case(areas: Mapping[int,int], case: Case2) -> Allocation[int,str]:
    # Exact old stream for A, B, E, F. G shares F's stream until the
    # different stopping rule consumes a different number of variates.
    stream = ExperimentStream.STICK_BREAKING if case.method in (Method.F,Method.G) else ExperimentStream.ALLOCATION
    rng = default_rng([int(stream),case.floor,case.tower_seed,case.allocation_seed])
    return distribute(areas,total_demand(areas,case.vocabulary),case.method,PARAMETERS,rng)


def local_seed(case: Case2, room: int) -> int:
    words = [int(ExperimentStream.ROOM_FURNISHING),case.floor,case.tower_seed,room]
    if case.furnishing_variant:
        words.append(case.furnishing_variant)
    return int(default_rng(words).integers(0,2**32,dtype="uint64"))


def local_vector(row: Mapping[str,float], vocabulary: Vocabulary) -> ActivityVector | ExpandedActivityVector:
    if vocabulary is Vocabulary.V1:
        return row["cooking"], row["eating"], row["reading"], row["writing"]
    return cast(ExpandedActivityVector,tuple(row[a] for a in ALL_ACTIVITIES))


def cache_key2(floor_hash: str, room: int, activities: tuple[float,...], seed: int) -> str:
    return sha256(json_bytes([2, ENGINE_FINGERPRINT, EVALUATOR_FINGERPRINT, ENVIRONMENT, GENERATOR_REVISION,
                              floor_hash,room,activities,seed,1.])).hexdigest()


def restore_item(record: Mapping[str,Any]) -> Placement:
    item, site = record["offering"],record["site"]
    kind = Kind(item["kind"])
    offering = SizedOffering(item["id"],kind,tuple(item.get("size",(1,1))),item.get("size_quantile"))
    point, face = tuple(site["position"]), tuple(site["working_face"])
    if "pose" in site:
        pose = BedPose(**site["pose"]) if kind is Kind.BED else Pose(**site["pose"])
        physical: Site = RectSite(site["room_id"],point,face,pose,frozenset(tuple(p) for p in site["available"]))
    else:
        physical = Site(site["room_id"],point,face)
    return Placement(offering,physical)


def generate_room2(floor: FurnishingFloor, rid: int, activities: ActivityVector | ExpandedActivityVector,
                   seed: int) -> dict[str,Any]:
    start = perf_counter()
    layout,terminal = furnish_room(floor,rid,InventorySettings(activities,seed))
    return {"placements":[canonical(asdict(p)) for p in layout.placements],
            "realized":assess_expanded(floor,rid,layout.placements),
            "occupied":sum(len(occupied_tiles(p.site)) for p in layout.placements),
            "stop":terminal.reason,"seconds":perf_counter()-start}


_FLOORS: dict[tuple[int,int],FurnishingFloor] = {}


def worker_init(floors: dict[tuple[int,int],FurnishingFloor]) -> None:
    global _FLOORS
    _FLOORS = floors


def worker_generate(key: tuple[int,int], rid: int, activities: ActivityVector | ExpandedActivityVector,
                    seed: int) -> dict[str,Any]:
    return generate_room2(_FLOORS[key],rid,activities,seed)


def build_records2(cases: list[Case2], cache: Path, workers: int = 6) -> dict[str,Any]:
    start = perf_counter()
    cache.mkdir(parents=True,exist_ok=True)
    floors = {key:architecture(*key).floor for key in sorted({(c.tower_seed,c.floor) for c in cases})}
    hashes = {key:fingerprint(floor) for key,floor in floors.items()}
    work: dict[str,tuple[tuple[int,int],int,ActivityVector | ExpandedActivityVector,int]] = {}
    records: dict[str,Any] = {}
    for case in cases:
        key = case.tower_seed,case.floor
        floor = floors[key]
        areas = {r:len(room.tiles) for r,room in sorted(floor.analysis.rooms.items())}
        allocation = allocate_case(areas,case)
        rooms = {}
        for rid,row in allocation.matrix.items():
            seed = local_seed(case,rid)
            activities = local_vector(row,case.vocabulary)
            identity = cache_key2(hashes[key],rid,activities,seed)
            work[identity] = (key,rid,activities,seed)
            rooms[str(rid)] = {"intended":list(activities),"room_seed":seed,"cache_key":identity}
        records[case.key] = {"case":canonical(asdict(case)),"totals":total_demand(areas,case.vocabulary),
                             "floor_fingerprint":hashes[key],"rooms":rooms,"draws":allocation.draws,
                             "quantities":allocation.quantities}
    cached = {key:json.loads((cache/(key+".json")).read_text()) for key in work if (cache/(key+".json")).exists()}
    pending = {key:args for key,args in work.items() if key not in cached}
    print(f"{len(cases)} floors; {sum(len(r['rooms']) for r in records.values())} room instances; "
          f"{len(work)} distinct room inputs; {len(cached)} cached",flush=True)
    with ProcessPoolExecutor(max_workers=workers,initializer=worker_init,initargs=(floors,)) as pool:
        futures = {pool.submit(worker_generate,*args):key for key,args in pending.items()}
        for index,future in enumerate(as_completed(futures),1):
            identity = futures[future]
            result = future.result()
            temporary = cache/(identity+".tmp")
            temporary.write_bytes(json_bytes(result))
            temporary.replace(cache/(identity+".json"))
            cached[identity] = result
            if index%100==0 or index==len(pending):
                print(f"Completed {index}/{len(pending)} distinct room inputs; {perf_counter()-start:.1f}s elapsed",flush=True)
    for record in records.values():
        for room in record["rooms"].values():
            room.update(cached[room["cache_key"]])
    return {"engine_revision":ENGINE_REVISION,"continuity_revision":CONTINUITY_REVISION,
            "allocator_revision":ALLOCATOR_REVISION,"engine_fingerprint":ENGINE_FINGERPRINT,
            "evaluator_fingerprint":EVALUATOR_FINGERPRINT,"environment":ENVIRONMENT,
            "generator_revision":GENERATOR_REVISION,"density":DENSITY,"mixtures":{"V1":MIX,"V2":MIX2},
            "parameters":asdict(PARAMETERS),"cases":records,
            "timing":{"unique_rooms":len(work),"cached_rooms":len(work)-len(pending),"wall_seconds":perf_counter()-start,
                      "workers":workers}}


def write_record(path: Path, data: Any) -> None:
    content = json_bytes(data)+b"\n"
    path.write_bytes(gzip.compress(content,compresslevel=6,mtime=0) if path.suffix==".gz" else content)


def read_record(path: Path) -> Any:
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix==".gz" else data)
