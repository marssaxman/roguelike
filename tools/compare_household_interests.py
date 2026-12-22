"""Validate Experiment 4 reports and derive spatial and burglar-perspective comparisons."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import mean
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from household.environment import generate_scene
from household.metrics import interval_summary
from household.motivation import VARIANTS, PRIMARY_VARIANTS, SPECIFIC_NEEDS
from maze.basemap import Tile

NEEDS = (*SPECIFIC_NEEDS, "Loneliness")
ACTIVITIES = ("Eat", "Rest", "Sleep", "Read", "Company", "Walk")


def merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if end <= start:
            continue
        if merged and merged[-1][1] >= start:
            a, b = merged[-1]
            merged[-1] = (a, max(b, end))
        else:
            merged.append((start, end))
    return merged


def spatial_observations(data: dict[str, Any], doorways: set[tuple[int, int]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    horizon = data["ticks"]
    people = data["experiment4"]["people"]
    rooms = [int(r) for r in data["rooms"]]
    spans: dict[int, list[tuple[int, int]]] = defaultdict(list)
    entry_ticks: dict[int, list[int]] = defaultdict(list)
    per_person = []
    pooled_visits: Counter[int] = Counter()
    pooled_substantial: Counter[int] = Counter()
    target_entries: Counter[int] = Counter()
    passage_entries: Counter[int] = Counter()
    for person, original in zip(people, data["inhabitants"]):
        entries = person["room_entries"]
        sequence: list[int] = []
        visit_ticks: dict[int, list[int]] = defaultdict(list)
        dwell: Counter[int] = Counter()
        for i, (tick, room, purpose, target) in enumerate(entries):
            end = entries[i+1][0] if i+1 < len(entries) else horizon
            dwell[room] += end - tick
            if room:
                spans[room].append((tick, end))
                visit_ticks[room].append(tick)
                if purpose != "Initial":
                    entry_ticks[room].append(tick)
                    (target_entries if target else passage_entries)[room] += 1
                if not sequence or sequence[-1] != room:
                    sequence.append(room)
        if dict(dwell) != {int(r): t for r,t in original["room_ticks"].items()}:
            # An entry at the precise horizon can produce a zero-duration room.
            if {r:t for r,t in dwell.items() if t} != {int(r):t for r,t in original["room_ticks"].items() if t}:
                raise ValueError("Room entry timeline does not reconcile with elapsed room ticks.")
        if sum(t for _,_,t in person["occupancy"]) != horizon:
            raise ValueError("Incomplete tile occupancy.")
        if sum(n for _,_,n in person["traffic"]) != sum(person["movement"].values()):
            raise ValueError("Tile traffic differs from movement count.")
        visits = Counter({int(r):n for r,n in person["visits"].items()})
        substantial = Counter({int(r):n for r,n in person["substantial_visits"].items()})
        pooled_visits.update(visits)
        pooled_substantial.update(substantial)
        patterns = Counter(tuple(sequence[i:i+4]) for i in range(max(0,len(sequence)-3))
                           if sequence[i] == sequence[i+3])
        reversals = sum(a == c for a,_,c in zip(sequence, sequence[1:], sequence[2:]))
        intervals = {str(r): interval_summary([b-a for a,b in zip(ts,ts[1:])]) for r,ts in visit_ticks.items()}
        per_person.append({
            "name": person["name"], "coverage": person["coverage"], "top_room_pct": 100*max(
                (t for r,t in dwell.items() if r), default=0)/horizon,
            "substantial_rooms": len(substantial), "visit_intervals_by_room": intervals,
            "room_reversals_pct": 100*reversals/max(1,len(sequence)-2),
            "common_three_transition_loops": [[list(k), n] for k,n in patterns.most_common(5)],
            "doorway_entries": sum(n for x,y,n in person["traffic"] if (x,y) in doorways),
            "near_encounters": sum(person["near_encounters"].values()),
            "movements": sum(person["movement"].values()),
            "walk_movements": person["movement"].get("Walk",0),
            "exercise_relief": person["exercise_relief"], "curiosity_realized": person["curiosity_realized"],
            "scores": person["score_totals"],
        })
    room_observations = {}
    windows = {}
    for room in rooms:
        occupied = merge_spans(spans[room])
        vacancies = []
        last = 0
        for start,end in occupied:
            if start > last:
                vacancies.append(start-last)
            last = end
        if horizon > last:
            vacancies.append(horizon-last)
        room_observations[room] = {
            "entries_including_initial": pooled_visits[room],
            "substantial_visits": pooled_substantial[room],
            "target_entries": target_entries[room], "passage_entries": passage_entries[room],
            "entry_intervals_ticks": interval_summary([b-a for a,b in zip(sorted(entry_ticks[room]),sorted(entry_ticks[room])[1:])]),
            "occupied_pct": 100*sum(end-start for start,end in occupied)/horizon,
            "vacancy_ticks": interval_summary(vacancies),
        }
    for units in (25,50,100):
        size=units*100
        count=(horizon+size-1)//size
        occupied_windows: list[set[int]] = [set() for _ in range(count)]
        entry_windows: list[set[int]] = [set() for _ in range(count)]
        for room in rooms:
            for a,b in merge_spans(spans[room]):
                for i in range(a//size,(b-1)//size+1):
                    occupied_windows[i].add(room)
            for tick in entry_ticks[room]:
                if tick < horizon:
                    entry_windows[tick//size].add(room)
        windows[units] = {"mean_occupied_pct": 100*mean(len(w) for w in occupied_windows)/len(rooms),
                          "mean_entered_pct": 100*mean(len(w) for w in entry_windows)/len(rooms),
                          "mean_rooms_occupied": mean(len(w) for w in occupied_windows)}
    return {"rooms": room_observations, "windows": windows}, per_person


def row_for(data: dict[str, Any], obs: dict[str, Any], individuals: list[dict[str, Any]]) -> dict[str, Any]:
    horizon = data["ticks"]
    total = horizon*data["population"]
    people = data["inhabitants"]
    variation = data["experiment2"]["inhabitants"]
    modes = data["totals"]["mode_ticks"]
    row = {
        "seed": data["seed"], "floor": data["floor"], "variant": data["experiment4"]["variant"]["name"],
        "scoring": data["experiment3"]["scoring"], "habituation": data["experiment2"]["configuration"],
        "idle_pct": round(100*modes.get("Idle",0)/total,3),
        "travel_pct": round(100*modes.get("Travel",0)/total,3),
        "proximity_pct": round(100*data["total_company_ticks"]/total,3),
        "effective_types": round(mean(p["effective_activities"] for p in variation),3),
        "repeated_pct": round(100*sum(sum(p["consecutive_repetitions"].values()) for p in variation)/
                             max(1,sum(p["activity_pairs"] for p in variation)),3),
        "coverage_pct": round(100*mean(p["coverage"] for p in individuals),3),
        "mean_substantial_rooms": round(mean(p["substantial_rooms"] for p in individuals),3),
        "mean_top_room_pct": round(mean(p["top_room_pct"] for p in individuals),3),
        "room_reversal_pct": round(mean(p["room_reversals_pct"] for p in individuals),3),
        "walk_moves_pct": round(100*sum(p["walk_movements"] for p in individuals)/max(1,sum(p["movements"] for p in individuals)),3),
        "doorway_entries": sum(p["doorway_entries"] for p in individuals),
        "near_encounter_starts": sum(p["near_encounters"] for p in individuals)//2,
        "mean_room_occupied_pct": round(mean(r["occupied_pct"] for r in obs["rooms"].values()),3),
        "never_visited_rooms": sum(r["entries_including_initial"] == 0 for r in obs["rooms"].values()),
        "abandonments": sum(data["totals"]["abandonments"].values()),
        "blocked_moves": sum(p["blocked_moves"] for p in people),
        "failed_routes": sum(p["failed_routes"] for p in people),
        "realized_exercise": round(sum(p["exercise_relief"] for p in individuals),3),
        "realized_curiosity": round(sum(p["curiosity_realized"] for p in individuals),3),
    }
    for name in ("activity","exercise","curiosity","travel_cost"):
        row[f"score_{name}"] = round(sum(p["scores"].get(name,0.) for p in individuals),3)
    for units, window in obs["windows"].items():
        row[f"window_{units}_occupied_pct"]=round(window["mean_occupied_pct"],3)
        row[f"window_{units}_entered_pct"]=round(window["mean_entered_pct"],3)
    for activity in ACTIVITIES:
        row[f"completed_{activity.lower()}"]=data["totals"]["completions"].get(activity,0)
        row[f"{activity.lower()}_time_pct"]=round(100*modes.get(activity,0)/total,3)
    for need in NEEDS:
        records=[p["needs"][need] for p in people if need in p["needs"]]
        row[f"{need.lower()}_present"]=len(records)
        row[f"{need.lower()}_mean"]=round(mean(p["average"] for p in records),4) if records else ""
        row[f"{need.lower()}_severe_pct"]=round(100*sum(p["severe_ticks"] for p in records)/(horizon*len(records)),4) if records else ""
    return row


def compare(directory: Path) -> None:
    expected = {(s,f,v,"urgency") for s,f in ((42,8),(42,10),(78,1)) for v in PRIMARY_VARIANTS}
    expected |= {(42,8,v,"uniform") for v in ("appetites","personalities")}
    expected |= {(42,8,v,"urgency") for v in ("curiosity-low","personalities-nohab")}
    static: dict[tuple[int,int], Any] = {}
    geometry: dict[tuple[int,int], set[tuple[int,int]]] = {}
    rows, people_rows, observations = [], [], []
    reports = [json.loads(p.read_text()) for p in directory.glob("seed-*-floor-*-*.json")]
    reports.sort(key=lambda d: (d["seed"],d["floor"],tuple(VARIANTS).index(d["experiment4"]["variant"]["name"]),d["experiment3"]["scoring"]))
    for d in reports:
        seed, floor = d["seed"], d["floor"]
        variant, scoring = d["experiment4"]["variant"]["name"], d["experiment3"]["scoring"]
        expected.remove((seed,floor,variant,scoring))
        if d["ticks"] != 1_000_000 or d["population"] != 6:
            raise ValueError("Unexpected comparison horizon or population.")
        immutable = (d["experiment2"]["initial_population_fingerprint"], d["candidate_positions"], d["furniture_types"],
                     {r:{k:v for k,v in item.items() if k not in ("visits","person_ticks")} for r,item in d["rooms"].items()})
        if static.setdefault((seed,floor),immutable) != immutable:
            raise ValueError("Unpaired environment or initial population.")
        for initial, expanded in zip(d["experiment2"]["initial_people"],d["experiment4"]["initial_motivations"]):
            if initial[3][:2]!=expanded[2][:2] or initial[4][:2]!=expanded[3][:2] or initial[5][:2]!=expanded[4][:2]:
                raise ValueError("Physiological initial conditions changed.")
        if variant == "reference":
            old=json.loads(Path(f"experiments/household-3/seed-{seed}-floor-{floor}-strong-urgency.json").read_text())
            if any(d[k]!=old[k] for k in ("fingerprint","experiment2_fingerprint","experiment3_fingerprint")):
                raise ValueError(f"Experiment 3 reference fingerprint differs on {seed}/{floor}.")
        if (seed,floor) not in geometry:
            scene=generate_scene(seed,floor)
            geometry[seed,floor] = {p for p in scene.environment.walkable if scene.base.tiles[p] == Tile.DOOR}
            reachable = set(scene.environment.room_destinations)
            for initial in d["experiment2"]["initial_people"]:
                distances = scene.environment.routes(tuple(initial[2]),set()).distances
                if {scene.environment.room_at.get(p,0) for p in distances} & reachable != reachable:
                    raise ValueError("Some room interiors are not reachable from an initial position.")
        obs, individuals = spatial_observations(d,geometry[seed,floor])
        row = row_for(d,obs,individuals)
        rows.append(row)
        observations.append({"seed":seed,"floor":floor,"variant":variant,"scoring":scoring,**obs,"individuals":individuals})
        for p, base, variation in zip(individuals,d["inhabitants"],d["experiment2"]["inhabitants"]):
            ir = {"seed":seed,"floor":floor,"variant":variant,"scoring":scoring,"name":p["name"],
                  **{k:v for k,v in p.items() if k not in ("name","scores","visit_intervals_by_room","common_three_transition_loops")},
                  "effective_types":variation["effective_activities"]}
            for need in NEEDS:
                record=base["needs"].get(need)
                ir[f"{need.lower()}_mean"]=record["average"] if record else ""
                ir[f"{need.lower()}_severe_pct"]=round(100*record["severe_ticks"]/d["ticks"],3) if record else ""
            for activity in ACTIVITIES:
                ir[f"completed_{activity.lower()}"]=base["completions"].get(activity,0)
            people_rows.append(ir)
    if expected:
        raise ValueError(f"Missing reports: {sorted(expected)}")
    for filename, records in (("comparison.csv",rows),("individuals.csv",people_rows)):
        with (directory/filename).open("w",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    (directory/"spatial-diagnostics.json").write_text(json.dumps(observations,sort_keys=True,separators=(",",":"))+"\n")
    print(f"Validated {len(rows)} runs, {len(people_rows)} individuals, all three Experiment 3 references, and spatial accounting.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory",type=Path,default=Path("experiments/household-4"))
    compare(parser.parse_args().directory)
