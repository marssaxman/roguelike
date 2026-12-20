"""Reproduce the separate local vocabulary calibration."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import perf_counter
from typing import Any, cast

from activity_lab.experiment import json_bytes
from activity_lab.vocabulary import assess_expanded, ALL_ACTIVITIES, CAPACITY_FIELDS
from furnishing import InventorySettings, furnish_room
from furnishing.experimental import ExpandedActivityVector
from tower_lab_model import Settings, prepare_geometry


def run(spec: tuple[str, int, float, int]) -> dict[str, Any]:
    name, index, intensity, seed = spec
    floor = prepare_geometry(Settings(scenario=name)).floor
    rid = min(floor.analysis.rooms)
    activities = cast(ExpandedActivityVector, tuple(intensity if k == index else 0. for k in range(8)))
    start = perf_counter()
    layout, stop = furnish_room(floor, rid, InventorySettings(activities, seed))
    realized = assess_expanded(floor, rid, layout.placements)
    return {"scenario": name, "activity": ALL_ACTIVITIES[index], "intensity": intensity, "seed": seed,
            "area": len(floor.analysis.rooms[rid].tiles),
            "inventory": dict(Counter(p.offering.kind.value for p in layout.placements)),
            "capacity": realized[CAPACITY_FIELDS[index]], "score": realized["scores"][index],
            "physical_count": len(layout.placements), "stop": stop.reason, "seconds": perf_counter()-start}


def calibrate_vocabulary(output: Path, workers: int = 4) -> None:
    inputs = [(name,index,intensity,seed)
              for name in ("cramped","narrow","equal-rectangle","l-shaped")
              for index in range(4,8) for intensity in (.5,1.) for seed in (11,29)]
    start = perf_counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(run, inputs))
    output.write_bytes(json_bytes({"cases": rows, "wall_seconds": perf_counter()-start})+b"\n")
    print(f"Vocabulary calibration completed: {len(rows)} trials", flush=True)


if __name__ == "__main__":
    calibrate_vocabulary(Path("experiments/activity-2/reveal/vocabulary-calibration.json"))
