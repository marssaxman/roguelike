"""Validate paired Household Lab reports and reproduce Experiment 2's comparison CSV."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import mean, median
from typing import Any

CONFIGS = ("baseline", "moderate", "strong", "social", "strong-short", "strong-long")
ACTIVITIES = ("Eat", "Rest", "Sleep", "Read", "Company")
NEEDS = ("Hunger", "Fatigue", "Boredom", "Loneliness")


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    experiment = data["experiment2"]
    people = experiment["inhabitants"]
    original = data["inhabitants"]
    ticks = data["ticks"] * data["population"]
    totals = data["totals"]
    modes = totals["mode_ticks"]
    repeats = sum(sum(person["consecutive_repetitions"].values()) for person in people)
    pairs = sum(person["activity_pairs"] for person in people)
    decisions = sum(person["decisions"] for person in original)
    intervals: dict[str, list[float]] = defaultdict(list)
    habituation: dict[str, list[float]] = defaultdict(list)
    for person in people:
        last: dict[str, int] = {}
        for tick, activity in person["activity_start_trace"]:
            if activity in last:
                intervals[activity].append((tick - last[activity]) / 100)
            last[activity] = tick
        for selection in person["selection_trace"]:
            activity = selection[1]
            habituation[activity].append(selection[5][experiment["activity_order"].index(activity)])
    rooms = experiment["room_concentration"]
    row = {
        "seed": data["seed"], "floor": data["floor"], "config": experiment["configuration"],
        "idle_pct": round(100 * modes.get("Idle", 0) / ticks, 3),
        "travel_pct": round(100 * modes.get("Travel", 0) / ticks, 3),
        "proximity_pct": round(100 * data["total_company_ticks"] / ticks, 3),
        "top_room": rooms[0][0], "top_room_pct": round(rooms[0][1] * 100, 3),
        "top_two_room_pct": round(sum(room[1] for room in rooms[:2]) * 100, 3),
        "mean_distinct_rooms": round(mean(p["distinct_rooms_visited"] for p in people), 3),
        "room_boundary_changes": sum(p["room_transitions"] for p in people),
        "activity_repeat_pct": round(100 * repeats / max(1, pairs), 3),
        "mean_effective_activities": round(mean(p["effective_activities"] for p in people), 3),
        "mean_distinct_activities": round(mean(p["distinct_activities"] for p in people), 3),
        "longest_repetition": max(p["longest_repetition_streak"] for p in people),
        "changed_activity_decision_pct": round(100 * sum(p["changed_activity_choices"] for p in people) / decisions, 3),
        "abandonments": sum(totals["abandonments"].values()),
        "blocked_moves": sum(p["blocked_moves"] for p in original),
        "failed_routes": sum(p["failed_routes"] for p in original),
        "actor_events": data["actor_events"], "seconds": round(data["simulation_seconds"], 3),
    }
    for activity in ACTIVITIES:
        name = activity.lower()
        values = sorted(intervals[activity])
        row[f"completed_{name}"] = totals["completions"].get(activity, 0)
        row[f"{name}_time_pct"] = round(100 * modes.get(activity, 0) / ticks, 3)
        row[f"{name}_median_repeat_units"] = round(median(values), 2) if values else ""
        row[f"{name}_p90_repeat_units"] = round(values[(len(values) * 9 - 1) // 10], 2) if values else ""
        row[f"{name}_mean_h_at_selection"] = round(mean(habituation[activity]), 4) if habituation[activity] else ""
    for need in NEEDS:
        row[f"{need.lower()}_mean"] = round(mean(p["needs"][need]["average"] for p in original), 4)
        row[f"{need.lower()}_severe_pct"] = round(100 * sum(p["needs"][need]["severe_ticks"] for p in original) / ticks, 4)
    return row


def compare(directory: Path, baseline_directory: Path, output: Path) -> None:
    reports = [json.loads(path.read_text()) for path in directory.glob("seed-*-floor-*-*.json")]
    reports.sort(key=lambda d: (d["seed"], d["floor"], CONFIGS.index(d["experiment2"]["configuration"])))
    if not reports:
        raise ValueError(f"No comparison reports in {directory}.")
    paired: dict[tuple[int,int], Any] = {}
    rows = []
    for data in reports:
        seed, story = data["seed"], data["floor"]
        config = data["experiment2"]["configuration"]
        static = (data["experiment2"]["initial_population_fingerprint"], data["ticks"], data["population"],
                  data["candidate_positions"], data["furniture_types"],
                  {rid: {key: value for key,value in room.items() if key not in ("visits", "person_ticks")}
                   for rid,room in data["rooms"].items()})
        if paired.setdefault((seed,story), static) != static:
            raise ValueError(f"Unmatched initial conditions on seed {seed} floor {story}.")
        if config == "baseline":
            prior = baseline_directory / f"seed-{seed}-floor-{story}.json"
            if prior.exists() and json.loads(prior.read_text())["fingerprint"] != data["fingerprint"]:
                raise ValueError(f"Experiment 1 fingerprint differs on seed {seed} floor {story}.")
        rows.append(summarize(data))
    with output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Validated {len(rows)} paired reports and wrote {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("experiments/household-2"))
    parser.add_argument("--baseline-directory", type=Path, default=Path("experiments/household-1"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    compare(args.directory, args.baseline_directory, args.output or args.directory / "comparison.csv")


if __name__ == "__main__":
    main()
