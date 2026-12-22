"""Validate Experiment 3 paired conditions and summarize population and individual urgency."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median
from typing import Any

from compare_household_habituation import summarize, NEEDS

SCORING = ("original", "uniform", "urgency")
CONFIGS = ("baseline", "strong", "social", "strong-long")


def aggregate_urgency(data: dict[str, Any]) -> dict[str, Any]:
    people = data["experiment3"]["inhabitants"]
    ticks = data["ticks"] * data["population"]
    histograms: dict[str, list[list[int]]] = {}
    for p in people:
        for name, hist in p["selection_need_histograms"].items():
            pooled = histograms.setdefault(name, [[0]*10 for _ in NEEDS])
            for destination, values in zip(pooled, hist):
                for i, value in enumerate(values):
                    destination[i] += value
    physiological = {}
    for name in NEEDS[:2]:
        records = [p["physiological"][name] for p in people]
        episodes = [e for p in records for e in p["episode_trace"]]
        waits = sorted(e[2]-e[0] for e in episodes if e[2] is not None)
        pooled_counters: dict[str, dict[str, int]] = {}
        for key in ("severe_mode_ticks", "severe_selections", "severe_decision_reasons", "ineffective_completions"):
            counter: Counter[str] = Counter()
            for p in records:
                counter.update(p[key])
            pooled_counters[key] = dict(counter)
        physiological[name] = {
            "episodes": len(episodes),
            "longest_severe_ticks": max(p["longest_severe_ticks"] for p in records),
            "episodes_without_relief_start": sum(p["episodes_without_relief_start"] for p in records),
            "ongoing_at_horizon": sum(p["ongoing_at_horizon"] for p in records),
            "median_wait_ticks": median(waits) if waits else None,
            "p90_wait_ticks": waits[(len(waits)*9-1)//10] if waits else None,
            "longest_ineffective_streak": max(p["longest_ineffective_streak"] for p in records),
            **pooled_counters,
        }
    return {
        "selection_need_histograms": histograms,
        "maximum_need_pct": {name: round(100*sum(p["maximum_ticks"][name] for p in people)/ticks, 5) for name in NEEDS},
        "physiological": physiological,
    }


def static_data(data: dict[str, Any]) -> tuple[Any, ...]:
    return (data["experiment2"]["initial_population_fingerprint"], data["ticks"], data["population"],
            data["candidate_positions"], data["furniture_types"],
            {rid: {k: v for k, v in room.items() if k not in ("visits", "person_ticks")}
             for rid, room in data["rooms"].items()})


def compare(directory: Path, prior: Path) -> None:
    reports = [json.loads(path.read_text()) for path in directory.glob("seed-*-floor-*-*.json")]
    reports.sort(key=lambda d: (d["seed"], d["floor"], CONFIGS.index(d["experiment2"]["configuration"]),
                               SCORING.index(d["experiment3"]["scoring"])))
    expected = {(seed, floor, config, model) for seed, floor in ((42,8), (42,10), (78,1))
                for config in CONFIGS[:2] for model in SCORING}
    expected |= {(42, 8, config, model) for config in CONFIGS[2:] for model in SCORING}
    rows, individual_rows, aggregates = [], [], []
    paired: dict[tuple[int, int], Any] = {}
    for data in reports:
        seed, floor = data["seed"], data["floor"]
        config, model = data["experiment2"]["configuration"], data["experiment3"]["scoring"]
        expected.remove((seed, floor, config, model))
        if data["ticks"] != 1_000_000 or data["population"] != 6:
            raise ValueError("Unexpected horizon or population.")
        if paired.setdefault((seed, floor), static_data(data)) != static_data(data):
            raise ValueError(f"Initial conditions differ on {seed}/{floor}.")
        if model == "original":
            old = json.loads((prior / f"seed-{seed}-floor-{floor}-{config}.json").read_text())
            for key in ("fingerprint", "experiment2_fingerprint"):
                if data[key] != old[key]:
                    raise ValueError(f"Legacy {key} differs for {seed}/{floor}/{config}.")
        for p in data["inhabitants"]:
            if sum(p["mode_ticks"].values()) != data["ticks"] or sum(p["room_ticks"].values()) != data["ticks"]:
                raise ValueError("Incomplete person-time accounting.")
        if len({tuple(p["position"]) for p in data["inhabitants"]}) != data["population"]:
            raise ValueError("Overlapping final positions.")
        for person, urgency in zip(data["inhabitants"], data["experiment3"]["inhabitants"]):
            if person["id"] != urgency["id"]:
                raise ValueError("Individual diagnostic identity mismatch.")
            for name in NEEDS:
                severe = person["needs"][name]["severe_ticks"]
                if not 0 <= urgency["maximum_ticks"][name] <= severe + .001:
                    raise ValueError("Maximum-time accounting exceeds severe need time.")
            for name in NEEDS[:2]:
                record = urgency["physiological"][name]
                episodes = record["episode_trace"]
                severe = person["needs"][name]["severe_ticks"]
                tolerance = .002 * (len(episodes) + 1)
                if abs(sum(end - start for start, end, _ in episodes) - severe) > tolerance:
                    raise ValueError("Episode durations differ from severe time.")
                if abs(sum(record["severe_mode_ticks"].values()) - severe) > .01:
                    raise ValueError("Severe mode durations differ from severe time.")
                if sum(record["severe_selections"].values()) != sum(record["severe_decision_reasons"].values()):
                    raise ValueError("Missing severe decision classifications.")
            for name, bins in urgency["selection_need_histograms"].items():
                if any(sum(histogram) != person["selections"][name] for histogram in bins):
                    raise ValueError("Selection histogram count differs from recorded selections.")
        agg = aggregate_urgency(data)
        row = summarize(data)
        row["scoring"] = model
        for name in NEEDS:
            row[f"{name.lower()}_maximum_pct"] = agg["maximum_need_pct"][name]
        for name, record in agg["physiological"].items():
            for key in ("episodes", "longest_severe_ticks", "episodes_without_relief_start", "median_wait_ticks",
                        "p90_wait_ticks", "longest_ineffective_streak"):
                row[f"{name.lower()}_{key}"] = record[key]
        rows.append(row)
        aggregates.append({"seed": seed, "floor": floor, "config": config, "scoring": model, **agg})
        for p, variation, urgency in zip(data["inhabitants"], data["experiment2"]["inhabitants"], data["experiment3"]["inhabitants"]):
            individual = {"seed": seed, "floor": floor, "config": config, "scoring": model, "name": p["name"],
                          "effective_activities": variation["effective_activities"],
                          "distinct_rooms": variation["distinct_rooms_visited"],
                          "room_transitions": variation["room_transitions"]}
            for name in NEEDS:
                individual[f"{name.lower()}_mean"] = p["needs"][name]["average"]
                individual[f"{name.lower()}_severe_pct"] = round(100*p["needs"][name]["severe_ticks"]/data["ticks"], 5)
                individual[f"{name.lower()}_maximum_pct"] = round(100*urgency["maximum_ticks"][name]/data["ticks"], 5)
            for name in NEEDS[:2]:
                record = urgency["physiological"][name]
                for key in ("episodes", "longest_severe_ticks", "episodes_without_relief_start", "longest_ineffective_streak"):
                    individual[f"{name.lower()}_{key}"] = record[key]
            individual_rows.append(individual)
    if expected:
        raise ValueError(f"Missing runs: {sorted(expected)}")
    for filename, records in (("comparison.csv", rows), ("individuals.csv", individual_rows)):
        with (directory / filename).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    (directory / "urgency-aggregates.json").write_text(json.dumps(aggregates, indent=2, sort_keys=True)+"\n")
    print(f"Validated {len(rows)} runs, {len(individual_rows)} individual records, and all 8 legacy configurations (both fingerprints).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("experiments/household-3"))
    parser.add_argument("--prior", type=Path, default=Path("experiments/household-2"))
    args = parser.parse_args()
    compare(args.directory, args.prior)


if __name__ == "__main__":
    main()
