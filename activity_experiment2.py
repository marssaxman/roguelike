#!/usr/bin/env python3
"""Generate, measure, reproduce and inspect the second activity-lab experiment."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from typing import Any

sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))

from activity_lab.experiment import json_bytes
from activity_lab.experiment2 import (
    ALLOCATION_SEEDS, Case2, Method, Vocabulary, build_records2, case_from_record, primary_cases,
    replication_cases, read_record, write_record,
)

ROOT = Path(__file__).resolve().parent/"experiments/activity-2"
REVEAL = ROOT/"reveal"


def load_cases() -> tuple[dict[str,Any],dict[str,Any]]:
    return read_record(REVEAL/"primary.json.gz"),read_record(REVEAL/"replication.json.gz")


def compare(expected: dict[str,Any], actual: dict[str,Any]) -> None:
    decoded = json.loads(json_bytes(actual))
    if expected.keys()!=decoded.keys():
        raise AssertionError("Case field names differ.")
    for field,value in expected.items():
        if field!="rooms":
            if value!=decoded[field]:
                raise AssertionError(f"Case field differs: {field}")
            continue
        if value.keys()!=decoded[field].keys():
            raise AssertionError("Room identities differ.")
        for rid,room in value.items():
            other = decoded[field][rid]
            if room.keys()!=other.keys():
                raise AssertionError(f"Room {rid} field names differ.")
            for name,evidence in room.items():
                if name!="seconds" and evidence!=other[name]:
                    raise AssertionError(f"Room {rid} field differs: {name}")


def cold_replay(records: dict[str,Any], workers: int) -> None:
    with TemporaryDirectory(prefix="activity2-cold-") as cache:
        actual = build_records2([case_from_record(r) for r in records.values()],Path(cache),workers)["cases"]
    if records.keys()!=actual.keys():
        raise AssertionError("Replayed case keys differ.")
    for key,record in records.items():
        try:
            compare(record,actual[key])
        except AssertionError as exc:
            raise AssertionError(f"Case {key}: {exc}") from exc
    print(f"Cold replay exact for {len(records)} floor cases, excluding timings.",flush=True)


def verify(workers: int, cold: str) -> None:
    from activity_lab.observations2 import audit_case
    from activity_lab.presentation2 import geometry_cache2

    primary,replica = load_cases()
    all_records = {**primary["cases"],**replica["cases"]}
    geometries = geometry_cache2(all_records)
    for record in all_records.values():
        c = record["case"]
        audit = audit_case(geometries[c["tower_seed"],c["floor"]].floor,record)
        if any(audit[k] for k in ("local_failures","isolated_unoccupied","floor_isolated_unoccupied","floor_missing_endpoints")):
            raise AssertionError("Mechanical continuity or ordinary endpoints failed.")
    print(f"Audited {len(all_records)} fully furnished floors.",flush=True)
    if cold=="sample":
        chosen = {key:r for key,r in primary["cases"].items() if r["case"]["allocation_seed"]==ALLOCATION_SEEDS[0]}
        chosen.update(replica["cases"])
        cold_replay(chosen,workers)
    elif cold=="all":
        cold_replay(all_records,workers)


def galleries() -> None:
    from activity_lab.presentation2 import render_blind
    from activity_lab.reveal2 import build_reveal2

    primary,replica = load_cases()
    observations = read_record(REVEAL/"observations.json.gz")
    mapping = render_blind(ROOT,primary["cases"])
    (REVEAL/"index.html").write_text(build_reveal2(primary,replica,observations,mapping,read_record(REVEAL/"vocabulary-calibration.json")))
    print("Wrote both blind galleries and separate reveal.")


def reproduce(identity: str, workers: int, output: Path | None) -> None:
    from activity_lab.experiment import architecture
    from activity_lab.observations2 import audit_case, betweenness
    from activity_lab.presentation import page
    from activity_lab.presentation2 import LAYER_SCRIPT, layer_view, room_table

    primary,replica = load_cases()
    records = {**primary["cases"],**replica["cases"]}
    mapping = read_record(REVEAL/"mapping.json")
    key = next((r["case"] for r in (*mapping["rooms"],*mapping["floors"]) if r["id"]==identity),identity)
    if key not in records:
        raise ValueError("Unknown case identity.")
    record = records[key]
    cold_replay({key:record},workers)
    case = case_from_record(record)
    geometry = architecture(case.tower_seed,case.floor)
    audit = audit_case(geometry.floor,record)
    if audit["local_failures"] or audit["floor_missing_endpoints"] or audit["floor_isolated_unoccupied"]:
        raise AssertionError("Recorded floor failed its connectivity audit.")
    if output:
        centrality = betweenness(geometry.floor.analysis)
        maximum = max(v for r in record["rooms"].values() for v in r["intended"])
        body = layer_view(record,geometry,centrality,maximum)+room_table(record,geometry,centrality,{})
        output.write_text(page("Reproduced experiment-two case",f"<p>Case {key}</p>",
                               body+'<style>[hidden]{display:none!important}canvas.map{display:block;max-width:none;height:auto}</style>'+LAYER_SCRIPT,
                               expanded=True))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    for name in ("generate","calibrate-cost"):
        command = sub.add_parser(name)
        command.add_argument("--workers",type=int,default=6)
        command.add_argument("--cache",type=Path,default=Path("/tmp/activity2-room-cache"))
    sub.add_parser("analyze",help="recompute all independent measurements and audits")
    sub.add_parser("galleries",help="render both blind galleries and separate reveal from saved records")
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--workers",type=int,default=6)
    verify_parser.add_argument("--cold",choices=("none","sample","all"),default="none")
    reproduce_parser = sub.add_parser("reproduce",help="cold replay a revealed case or anonymous card")
    reproduce_parser.add_argument("case")
    reproduce_parser.add_argument("--workers",type=int,default=6)
    reproduce_parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    if hasattr(args,"workers") and not 1<=args.workers<=8:
        parser.error("Workers must be between 1 and 8.")
    REVEAL.mkdir(parents=True,exist_ok=True)
    if args.command=="generate":
        write_record(REVEAL/"primary.json.gz",build_records2(primary_cases(),args.cache,args.workers))
        write_record(REVEAL/"replication.json.gz",build_records2(replication_cases(),args.cache,args.workers))
    elif args.command=="calibrate-cost":
        cases = [Case2(seed,level,method,vocab,701) for seed,level in ((6,8),(17,5))
                 for method in (Method.A,Method.G) for vocab in Vocabulary]
        result = build_records2(cases,args.cache,args.workers)
        write_record(REVEAL/"cost-calibration.json",{"cases":[asdict(c) for c in cases],
                     "timing":result["timing"],"room_instances":sum(len(r["rooms"]) for r in result["cases"].values())})
    elif args.command=="analyze":
        from activity_lab.report2 import build_observation_record
        build_observation_record(REVEAL)
    elif args.command=="galleries":
        galleries()
    elif args.command=="verify":
        verify(args.workers,args.cold)
    elif args.command=="reproduce":
        reproduce(args.case,args.workers,args.output)


if __name__ == "__main__":
    main()
