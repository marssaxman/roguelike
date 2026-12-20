#!/usr/bin/env python3
"""Run, verify and inspect the first activity distribution experiment."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from activity_lab.allocation import Condition
from activity_lab.batch import build_records, primary_cases
from activity_lab.calibration import calibrate
from activity_lab.experiment import (
    ALLOCATION_SEED, ENGINE_FINGERPRINT, Case, allocate_floor, architecture, json_bytes, room_seed, vector,
)
from activity_lab.observations import measure
from activity_lab.presentation import geometry_cache, write_blind_assets
from activity_lab.reveal import build_reveal, preview_page
from generation_seeds import parse_seed

ROOT = Path(__file__).resolve().parent / "experiments/activity-1"
REVEAL = ROOT / "reveal"


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def save(path: Path, data: Any) -> None:
    path.write_bytes(json_bytes(data)+b"\n")


def case_from_record(record: dict[str, Any]) -> Case:
    c = record["case"]
    return Case(c["tower_seed"],c["floor"],Condition(c["condition"]),c["allocation_seed"])


def compare_without_timing(expected: dict[str, Any], actual: dict[str, Any]) -> None:
    actual = json.loads(json_bytes(actual))
    if expected.keys() != actual.keys():
        raise AssertionError("Case field names differ.")
    for key in expected:
        a, b = expected[key], actual[key]
        if key != "rooms":
            if a != b:
                raise AssertionError(f"Case field differs: {key}")
            continue
        if a.keys() != b.keys():
            raise AssertionError("Room IDs differ.")
        for rid in a:
            if a[rid].keys() != b[rid].keys():
                raise AssertionError(f"Recorded room {rid} fields differ.")
            for field in a[rid]:
                if field != "seconds" and a[rid][field] != b[rid][field]:
                    raise AssertionError(f"Recorded room {rid} field differs: {field}")


def generate(workers: int, cache: Path) -> None:
    data = build_records(primary_cases(),cache,workers)
    save(REVEAL/"primary.json",data)
    if data["timing"]["wall_seconds"] < 300:
        replica = build_records([Case(42,8,c,20261221) for c in Condition],cache,workers)
        save(REVEAL/"replication.json",replica)


def get_records() -> tuple[dict[str, Any], dict[str, Any] | None]:
    primary = read(REVEAL/"primary.json")
    path = REVEAL/"replication.json"
    return primary,read(path) if path.exists() else None


def make_galleries() -> None:
    primary,replica = get_records()
    mapping = write_blind_assets(ROOT,primary)
    observations = {}
    for name,data in (("primary",primary),("replication",replica)):
        if data is None:
            continue
        geometries = geometry_cache(data["cases"])
        observations[name] = {key:measure(geometries[(r["case"]["tower_seed"],r["case"]["floor"])].floor,r)
                              for key,r in data["cases"].items()}
    save(REVEAL/"observations.json",observations)
    calibration = read(REVEAL/"calibration.json")
    (REVEAL/"index.html").write_text(build_reveal(primary,replica,mapping,observations,calibration))
    print("Wrote both blind galleries and the separate reveal.")


def verify(workers: int, regenerate: bool) -> None:
    primary,replica = get_records()
    records = {**primary["cases"],**(replica["cases"] if replica else {})}
    geometries = geometry_cache(records)
    failures = 0
    for record in records.values():
        c = record["case"]
        result = measure(geometries[c["tower_seed"],c["floor"]].floor,record)
        audit = result["circulation"]
        failures += bool(audit["local_failures"] or audit["floor_missing_endpoints"])
    if regenerate:
        with TemporaryDirectory(prefix="activity-1-verify-") as cache:
            restored = build_records([case_from_record(r) for r in records.values()],Path(cache),workers)
            if records.keys() != restored["cases"].keys():
                raise AssertionError("Reproduced case keys differ.")
            for key, expected in records.items():
                compare_without_timing(expected,restored["cases"][key])
    print(f"Verified {len(records)} complete floor cases; {failures} circulation failures.")
    if failures:
        raise AssertionError("Circulation audit failed.")


def reproduce(identity: str, workers: int, output: Path | None) -> None:
    primary,replica = get_records()
    records = {**primary["cases"],**(replica["cases"] if replica else {})}
    mapping = read(REVEAL/"mapping.json")
    # Accept either blind namespace or full reproduction key.
    key = next((item["case"] for item in (*mapping["rooms"],*mapping["floors"]) if item["id"] == identity),identity)
    if key not in records:
        raise ValueError("Unknown recorded case ID.")
    expected = records[key]
    case = case_from_record(expected)
    with TemporaryDirectory(prefix="activity-1-replay-") as cache:
        actual = build_records([case],Path(cache),workers)["cases"][key]
    compare_without_timing(expected,actual)
    geometry = architecture(case.tower_seed,case.floor)
    measure(geometry.floor,actual)
    if output:
        output.write_text(preview_page(geometry,actual,furnished=True))
    print(f"Reproduced {identity} exactly (timing excluded).")


def preview(case: Case, output: Path, furnish: bool, workers: int) -> None:
    geometry = architecture(case.tower_seed,case.floor)
    if furnish:
        with TemporaryDirectory(prefix="activity-1-preview-") as cache:
            record = build_records([case],Path(cache),workers)["cases"][case.key]
    else:
        result = allocate_floor(geometry.floor.analysis,case)
        record = {"case": {"condition":case.condition.value,"tower_seed":case.tower_seed,
                           "floor":case.floor,"allocation_seed":case.allocation_seed},
                  "rooms": {str(rid): {"intended":vector(row),"room_seed":room_seed(case,rid)}
                            for rid,row in result.matrix.items()}}
    output.write_text(preview_page(geometry,record,furnished=furnish))
    print(f"Wrote {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command",required=True)
    subs.add_parser("calibrate",help="write allocation-only summaries (reveal material)")
    generate_parser = subs.add_parser("generate",help="generate the locked primary and cost-bounded replication")
    generate_parser.add_argument("--workers",type=int,default=4)
    generate_parser.add_argument("--cache",type=Path,default=Path("/tmp/activity-1-cache"))
    subs.add_parser("galleries",help="render blind galleries and separate reveal from saved cases")
    verify_parser = subs.add_parser("verify",help="audit saved cases")
    verify_parser.add_argument("--workers",type=int,default=4)
    verify_parser.add_argument("--regenerate",action="store_true",help="cold replay every saved floor")
    replay_parser = subs.add_parser("reproduce",help="cold replay a recorded case (reveals its layout)")
    replay_parser.add_argument("case")
    replay_parser.add_argument("--workers",type=int,default=4)
    replay_parser.add_argument("--output",type=Path,help="optional revealed HTML inspection page")
    preview_parser = subs.add_parser("preview",help="inspect intended fields, optionally furnish once")
    preview_parser.add_argument("--condition",type=Condition,choices=list(Condition),default=Condition.A)
    preview_parser.add_argument("--seed",type=parse_seed,default=42)
    preview_parser.add_argument("--floor",type=int,choices=range(1,10),default=8)
    preview_parser.add_argument("--allocation-seed",type=parse_seed,default=ALLOCATION_SEED)
    preview_parser.add_argument("--output",type=Path,required=True)
    preview_parser.add_argument("--furnish",action="store_true")
    preview_parser.add_argument("--workers",type=int,default=4)
    args = parser.parse_args()
    recorded = REVEAL / "primary.json"
    if recorded.exists() and read(recorded)["engine_fingerprint"] != ENGINE_FINGERPRINT:
        parser.error("Experiment one uses the archived engine at 1053111. "
                     "Run its original CLI from that revision; see "
                     "experiments/activity-2/reveal/continuity.md for exact replay instructions.")
    if hasattr(args,"workers") and not 1 <= args.workers <= 8:
        parser.error("Workers must be between 1 and 8.")
    REVEAL.mkdir(parents=True,exist_ok=True)
    if args.command == "calibrate":
        save(REVEAL/"calibration.json",calibrate())
        print("Wrote allocation-only summaries.")
    elif args.command == "generate":
        generate(args.workers,args.cache)
    elif args.command == "galleries":
        make_galleries()
    elif args.command == "verify":
        verify(args.workers,args.regenerate)
    elif args.command == "reproduce":
        reproduce(args.case,args.workers,args.output)
    elif args.command == "preview":
        preview(Case(args.seed,args.floor,args.condition,args.allocation_seed),args.output,args.furnish,args.workers)


if __name__ == "__main__":
    main()
