#!/usr/bin/env python3
"""Predeclared experiment-six sample, reproducible evidence and blind galleries."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
import json
from pathlib import Path
import random
from time import perf_counter
from typing import Any
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from furnishing_activities import assess_activities
from furnishing_circulation_observations import summarize_circulation
from furnishing_experiment import Kind
from furnishing_geometry import RectSite, size_of
from furnishing_inventory import InventoryDecision, generate_inventory
from furnishing_space_eval import Case, encode, gallery_html, render, restore_layout
from tower_lab_model import Geometry, ObservedDecision, Settings, run_generation
from tower_lab_view import Canvas

DOCS = Path(__file__).resolve().parent / "docs"
STEM = "furnishing-experiment-6"

PROFILES = (
    ("Pure cooking", (1.,0.,0.,0.), Settings(scenario="cramped")),
    ("Pure eating", (0.,1.,0.,0.), Settings(scenario="narrow")),
    ("Pure reading", (0.,0.,1.,0.), Settings(scenario="equal-rectangle")),
    ("Pure writing", (0.,0.,0.,1.), Settings(seed=42,floor=9,room_id=1)),
    ("Kitchen and dining", (1.,.8,0.,0.), Settings(scenario="table-spacious")),
    ("Reading and writing", (0.,0.,1.,.8), Settings(scenario="l-shaped")),
    ("Mixed domestic", (.3,.7,.5,.2), Settings(seed=42,floor=9,room_id=3)),
    ("Unusual mixture", (.8,0.,.7,0.), Settings(scenario="l-shaped")),
    ("Low demand", (.1,.1,.1,.1), Settings(seed=6,floor=5,room_id=9)),
    ("Empty", (0.,0.,0.,0.), Settings(scenario="cramped")),
)


def experiments() -> list[Case]:
    settings_list: list[tuple[str, Settings]] = []
    for i, (name, activities, geometry) in enumerate(PROFILES):
        base = replace(geometry.recommended(), mode="inventory", activities=activities,
                       room_id=geometry.room_id or 1, density=.15)
        for seed in (11,29,47) if i in (1,5) else (11,29):
            for condition in ("6A","6B","6C"):
                settings_list.append((name,replace(base,inventory_seed=seed,inventory_condition=condition)))
        if i == 5:
            for density in (.08,.25):
                for condition in ("6A","6B"):
                    settings_list.append((name,replace(base,density=density,inventory_condition=condition)))
        if i == 3:
            for seed in (11,29):
                for strength in (.25,2.):
                    settings_list.append((name,replace(base,inventory_seed=seed,inventory_condition="6C",
                                                        activities=(0.,0.,0.,strength))))
    numbers = list(range(1,len(settings_list)+1))
    random.Random(60821).shuffle(numbers)
    return [Case(f"E6-{number:03}",name,settings.inventory_condition,settings,True)
            for number,(name,settings) in zip(numbers,settings_list)]


def strength_experiments() -> list[Case]:
    cases: list[Case] = []
    for name, activities, geometry in PROFILES[:3]:
        for seed in (11,29):
            for strength in (.25,2.):
                scaled = tuple(a*strength for a in activities)
                settings = replace(geometry.recommended(), mode="inventory", room_id=1, density=.15,
                                   inventory_condition="6C", inventory_seed=seed,
                                   activities=(scaled[0],scaled[1],scaled[2],scaled[3]))
                cases.append(Case(f"E6-S{len(cases)+1:03}",name,"6C",settings,False))
    return cases


def serial(value: Any) -> Any:
    if isinstance(value, (set,frozenset)):
        return sorted(value)
    return encode(value)


def evaluate(case: Case) -> dict[str, Any]:
    geometries: list[Geometry] = []
    frames: list[ObservedDecision] = []
    trace: list[InventoryDecision] = []
    start = perf_counter()
    layout = run_generation(case.settings,geometries.append,frames.append,on_inventory=trace.append)
    elapsed = perf_counter()-start
    assert layout is not None
    g = geometries[0]
    rid = g.settings.room_id
    assert rid is not None
    terminal = trace[-1]
    room_area = len(g.floor.analysis.rooms[rid].tiles)
    realized = assess_activities(g.floor,rid,layout.placements)
    circulation = summarize_circulation(g.floor,layout)
    assert not circulation["ordinary_missing"] and not circulation["mechanical_missing"]
    assert circulation["counts"].get("mechanically_usable",0) == len(layout.placements)
    assert len(trace) == len(frames)+1 and terminal.selected is None
    for step, frame in zip(trace,frames):
        assert abs(sum(d.probability for d in step.demands)+step.stop_probability-1) < 1e-10
        assert step.selected == frame.decision.offering.kind
        assert abs(float(frame.values[:,4].sum())-1) < 1e-10
    timings = {"observed_seconds": elapsed, "snapshot_bytes": sum(f.bytes for f in frames),
               "inventory_json_bytes": len(json.dumps(trace,default=serial))}
    if case.group in ("Pure eating","Mixed domestic") and case.settings.inventory_seed == 11:
        start = perf_counter()
        other, stop = generate_inventory(g.floor,rid,g.settings.inventory_settings)
        timings["unobserved_seconds"] = perf_counter()-start
        assert other == layout and terminal == stop
    row = {"case":asdict(case), "room_area":room_area,"occupied":terminal.occupied,
           "occupancy":terminal.occupied/room_area,"budget":terminal.budget,
           "budget_difference":terminal.occupied-terminal.budget if terminal.budget is not None else None,
           "counts":{kind.value:sum(p.offering.kind is kind for p in layout.placements) for kind in Kind},
           "termination":terminal.reason,"number_of_decisions":len(trace),
           "remaining_demand":sum(d.weight for d in terminal.demands),
           "remaining_feasible_demand":sum(d.weight for d in terminal.demands if not d.exclusion),
           "realized":asdict(realized),"ordinary":circulation,"timings":timings,
           "placements":[(p.offering.id,p.offering.kind.value,size_of(p.offering),p.site.room_id,p.site.position,
                          p.site.pose.label if isinstance(p.site,RectSite) else "1x1") for p in layout.placements],
           "inventory_trace":trace,
           "activity_history":[assess_activities(g.floor,rid,layout.placements[:i]).scores
                               for i in range(len(layout.placements)+1)],
           "decisions":[{"id":d.offering.id,"quantile":d.draw.quantile,"count":d.candidate_count,
                         "total_weight":d.total_weight,"selected_weight":d.selected.weight if d.selected else None,
                         "size_choices":d.size_choices,"skip":d.skip_reason}
                        for d in layout.decisions]}
    return row


def is_main(row: dict[str, Any]) -> bool:
    s = row["case"]["settings"]
    return s["density"] == .15 and s["activities"] not in ([0.,0.,0.,.25],[0.,0.,0.,2.])


def build_galleries() -> None:
    rows = [json.loads(line) for line in (DOCS/f"{STEM}-evidence.jsonl").read_text().splitlines()]
    main_rows = [row for row in rows if is_main(row)]
    def select(group: str, condition: str | None = None, seed: int | None = None) -> list[dict[str, Any]]:
        return [row for row in main_rows if row["case"]["group"] == group
                and (condition is None or row["case"]["condition"] == condition)
                and (seed is None or row["case"]["settings"]["inventory_seed"] == seed)]
    rng = random.Random(62917)
    recognition = [row for row in main_rows if row["case"]["condition"] == "6C"
                   and row["case"]["settings"]["inventory_seed"] == 11]
    rng.shuffle(recognition)
    diversity = [select(group,"6B") for group in ("Pure eating","Reading and writing","Mixed domestic")]
    comparisons = [select(group,seed=11) for group in
                   ("Pure cooking","Pure writing","Kitchen and dining","Reading and writing","Unusual mixture","Low demand")]
    # Quantitative outliers are deliberately selected, not additional sample cases.
    nonempty = [r for r in main_rows if any(r["case"]["settings"]["activities"])]
    crowded = max(nonempty,key=lambda r:r["occupancy"])
    secondary = max(nonempty,key=lambda r:max((score for intended,score in
                    zip(r["case"]["settings"]["activities"],r["realized"]["scores"]) if intended == 0),default=0.))
    missing = min(nonempty,key=lambda r:sum(a*s for a,s in zip(r["case"]["settings"]["activities"],r["realized"]["scores"])))
    def distinct(row: dict[str, Any]) -> str:
        return str(row["case"]["code"])
    repetition = max(nonempty,key=lambda r:max(r["counts"].values()))
    starved = max((r for r in nonempty if not any(a > 0 and score > 0 for a,score in
                  zip(r["case"]["settings"]["activities"],r["realized"]["scores"]))),
                  key=lambda r:r["occupied"])
    inaccessible = max(nonempty,key=lambda r:r["ordinary"]["counts"].get("no_ordinary_access",0))
    outliers = list({distinct(r):r for r in
                     (crowded,secondary,missing,repetition,starved,inaccessible)}.values())
    groups = {
        "recognizability": {"Identify the activities":recognition},
        "diversity": {f"Group {i}":group for i,group in enumerate(diversity,1)},
        "mechanisms": {**{f"Group {i}":group for i,group in enumerate(comparisons,1)},
                       "Selected outliers":outliers},
    }
    lib.SDL_SetHint(b"SDL_VIDEO_DRIVER",b"dummy")
    if not lib.SDL_InitSubSystem(lib.SDL_INIT_VIDEO):
        raise RuntimeError("Cannot initialize software rendering")
    window = new_window(530,460,flags=lib.SDL_WINDOW_HIDDEN)
    renderer = new_renderer(window,driver="software",vsync=0)
    canvas = Canvas(renderer)
    cache: dict[str,str] = {}
    try:
        for gallery, sections in groups.items():
            cards: dict[str, list[tuple[str,str]]] = {}
            for title, group in sections.items():
                rng.shuffle(group)
                cards[title] = []
                for row in group:
                    code = distinct(row)
                    if code not in cache:
                        g,placed = restore_layout(row)
                        cache[code] = render(g,placed,canvas)
                    cards[title].append((code,cache[code]))
            html = gallery_html(cards).replace("Experiment four blind review","Experiment six blind review")
            (DOCS/f"{STEM}-{gallery}-blind.html").write_text(html)
    finally:
        canvas.textures.clear()
        del canvas,renderer,window
        lib.SDL_QuitSubSystem(lib.SDL_INIT_VIDEO)
    (DOCS/f"{STEM}-gallery-mapping.json").write_text(json.dumps(
        {key:{title:[distinct(r) for r in group] for title,group in sections.items()}
         for key,sections in groups.items()},indent=2)+"\n")


def build_reveal() -> None:
    lines = [
        "# Experiment six — revealed case mapping",
        "",
        "Read the [blind guide](furnishing-experiment-6-blind.md) before opening this table.",
        "Each identifier replays with `venv/bin/python tower_lab.py --case IDENTIFIER`.",
        "Select Reveal, then Home for the first decision or End for the completed arrangement.",
        "Vectors and scores are ordered cooking/eating/reading/writing. Counts are ordered",
        "range/table/cupboard/desk/bookcase/chair. Budget and occupied area are tiles.",
        "The terminal lottery counts as a decision. Under 6C the budget is absent.",
        "",
    ]
    for suffix,title in (("","Primary sample"),("-strength","Supplemental strength comparisons")):
        path = DOCS/f"{STEM}{suffix}-evidence.jsonl"
        if not path.exists():
            continue
        lines += [f"## {title}","","| Case | Condition | Geometry | Inventory seed | Intended | Counts | Budget / occupied | Realized | Decisions | Stop |",
                  "| --- | --- | --- | ---: | --- | --- | --- | --- | ---: | --- |"]
        for line in path.read_text().splitlines():
            row = json.loads(line)
            case = row["case"]
            spec = case["settings"]
            geometry = spec["scenario"] or f'Tower {spec["seed"]}/{spec["floor"]}'
            geometry += f' room {spec["room_id"]} ({row["room_area"]})'
            intended = "/".join(f"{a:g}" for a in spec["activities"])
            counts = "/".join(str(row["counts"][k]) for k in ("range","worktable","cupboard","desk","bookcase","chair"))
            realized = "/".join(f"{a:.2f}" for a in row["realized"]["scores"])
            budget = str(row["budget"]) if row["budget"] is not None else "—"
            lines.append(f'| {case["code"]} | {case["condition"]} | {geometry} | {spec["inventory_seed"]} | {intended} | {counts} | {budget} / {row["occupied"]} | {realized} | {row["number_of_decisions"]} | {row["termination"]} |')
        lines.append("")
    lines += ["## Files", "",
              "[Primary settings](furnishing-experiment-6-cases.json) · [Primary evidence](furnishing-experiment-6-evidence.jsonl) · "
              "[Strength settings](furnishing-experiment-6-strength-cases.json) · [Strength evidence](furnishing-experiment-6-strength-evidence.jsonl) · "
              "[Gallery order and identifiers](furnishing-experiment-6-gallery-mapping.json) · [Results](furnishing-experiment-6-results.md).", ""]
    (DOCS/f"{STEM}-reveal.md").write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--gallery-only",action="store_true")
    parser.add_argument("--strength",action="store_true",help="evaluate the supplementary strength comparisons")
    parser.add_argument("--resume",action="store_true",help="continue an interrupted run with the same manifest")
    args = parser.parse_args()
    if not args.gallery_only:
        cases = strength_experiments() if args.strength else experiments()
        stem = f"{STEM}-strength" if args.strength else STEM
        (DOCS/f"{stem}-cases.json").write_text(json.dumps({c.code:asdict(c.settings) for c in cases},indent=2)+"\n")
        evidence_path = DOCS/f"{stem}-evidence.jsonl"
        completed = evidence_path.read_text().splitlines() if args.resume and evidence_path.exists() else []
        for case, line in zip(cases,completed):
            assert json.loads(line)["case"] == json.loads(json.dumps(asdict(case)))
        with ProcessPoolExecutor(max_workers=args.workers) as pool, evidence_path.open("a" if completed else "w") as output:
            for i,row in enumerate(pool.map(evaluate,cases[len(completed):]),len(completed)+1):
                output.write(json.dumps(row,default=serial)+"\n")
                output.flush()
                print(f"{i}/{len(cases)} {row['case']['code']} {row['timings']['observed_seconds']:.2f}s",flush=True)
    if not args.strength:
        build_galleries()
    build_reveal()


if __name__ == "__main__":
    main()
