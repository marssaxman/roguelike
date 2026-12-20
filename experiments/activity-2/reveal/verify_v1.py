"""Fingerprint the corrected four-activity inputs from experiment one in a selected checkout.

Run with the repository's venv interpreter. The current repository supplies
the unchanged original input records. CHECKOUT identifies a source tree
at the continuity correction or the experiment-two revision. OUT receives
a compact ordered comparison vector.
"""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(Path(os.environ["CHECKOUT"])/"src"))

from activity_lab.experiment import architecture, canonical, json_bytes
from furnishing import InventorySettings, assess_activities, furnish_room

GEOMETRY = {level:architecture(42,level).floor for level in (7,8)}


def run(args: tuple[int,int,tuple[float,float,float,float],int]) -> str:
    level,rid,intended,seed = args
    floor = GEOMETRY[level]
    layout,stop = furnish_room(floor,rid,InventorySettings(intended,seed))
    evidence = {"placements":[canonical(asdict(p)) for p in layout.placements],
                "realized":canonical(asdict(assess_activities(floor,rid,layout.placements))),
                "stop":stop.reason}
    return sha256(json_bytes(evidence)).hexdigest()


def main() -> None:
    records = ROOT/"experiments/activity-1/reveal"
    inputs = set()
    for filename in ("primary.json","replication.json"):
        for row in json.loads((records/filename).read_text())["cases"].values():
            for rid,room in row["rooms"].items():
                inputs.add((row["case"]["floor"],int(rid),tuple(room["intended"]),room["room_seed"]))
    with ProcessPoolExecutor(max_workers=3) as pool:
        hashes = list(pool.map(run,sorted(inputs)))
    Path(os.environ["OUT"]).write_text(json.dumps(hashes)+"\n")
    print(f"Fingerprinted {len(hashes)} corrected four-activity inputs.")


if __name__=="__main__":
    main()
