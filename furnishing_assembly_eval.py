#!/usr/bin/env python3
"""Experiment-seven matched evaluation and anonymous contact sheets."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
import json
from pathlib import Path
import random
import sys
from time import perf_counter
from typing import Any

sys.path.insert(0,str(Path(__file__).resolve().parent / "src"))

from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from furnishing_activities import assess_activities
from furnishing_assemblies import AssemblyKind
from furnishing_circulation import endpoints, ordinary_network
from furnishing_circulation_observations import summarize_circulation
from furnishing_experiment import Kind
from furnishing_geometry import RectSite, interaction_tiles, occupied_tiles, size_of
from furnishing_inventory import InventoryDecision, OfferingDecision, generate_inventory
from furnishing_inventory_eval import PROFILES, serial
from furnishing_space import clear_behind, slots
from furnishing_space_eval import Case, gallery_html, render, restore_layout
from tower_lab_model import Geometry, ObservedDecision, Playback, Settings, run_generation
from tower_lab_view import Canvas

DOCS = Path(__file__).resolve().parent / "docs"
STEM = "furnishing-experiment-7"
CONDITIONS = ("6C","7A","7B","7AB")
DIAGNOSTICS = (
    ("E6-009","E6-072","E6-061"), ("E6-014",), ("E6-018","E6-067"),
    ("E6-066",), ("E6-071",), ("E6-049",), ("E6-013",), ("E6-024",), ("E6-057",),
)


def experiments() -> list[Case]:
    inputs = []
    for i,(name,activities,geometry) in enumerate(PROFILES):
        base = replace(geometry.recommended(),mode="inventory",room_id=geometry.room_id or 1,
                       activities=activities,density=.15)
        for seed in (11,29,47) if i in (1,5) else (11,29):
            for condition in CONDITIONS:
                inputs.append((name,replace(base,inventory_seed=seed,inventory_condition=condition)))
        if i in (1,3):
            for seed in (11,29):
                for strength in (.25,2.):
                    scaled = tuple(a*strength for a in activities)
                    for condition in CONDITIONS:
                        inputs.append((name,replace(base,inventory_seed=seed,inventory_condition=condition,
                                                    activities=(scaled[0],scaled[1],scaled[2],scaled[3]))))
    ids = list(range(1,len(inputs)+1))
    random.Random(70241).shuffle(ids)
    return [Case(f"E7-{number:03}",name,settings.inventory_condition,settings,True)
            for number,(name,settings) in zip(ids,inputs)]


def historical() -> list[dict[str, Any]]:
    return [json.loads(line) for suffix in ("","-strength")
            for line in (DOCS/f"furnishing-experiment-6{suffix}-evidence.jsonl").read_text().splitlines()]


def diagnostic_rows() -> dict[str, dict[str, Any]]:
    old = {row["case"]["code"]:row for row in historical()}
    result = {}
    for i,code in enumerate((code for group in DIAGNOSTICS for code in group),1):
        row = old[code]
        alias = f"E7-D{i:03}"
        result[code] = {**row,"case":{**row["case"],"code":alias},"historical_id":code}
    return result


def evaluate(case: Case) -> dict[str, Any]:
    start = perf_counter()
    geometries: list[Geometry] = []
    frames: list[ObservedDecision] = []
    trace: list[InventoryDecision] = []
    layout = run_generation(case.settings,geometries.append,frames.append,on_inventory=trace.append)
    elapsed = perf_counter()-start
    assert layout is not None
    g = geometries[0]
    rid = g.settings.room_id
    assert rid is not None
    room = g.floor.analysis.rooms[rid]
    terminal = trace[-1]
    assert len(trace) == len(frames)+1 and terminal.selected is None
    playback = Playback(g,frames,inventory_history=trace)
    activity_history = [assess_activities(g.floor,rid,()).scores]
    assembly_ids = {}
    for i,(choice,frame) in enumerate(zip(trace,frames)):
        assert abs(sum(d.probability for d in choice.demands)+choice.stop_probability-1)<1e-10
        assert abs(float(frame.values[:,4].sum())-1)<1e-10
        playback.seek(i+1)
        measured = assess_activities(g.floor,rid,playback.placements)
        activity_history.append(measured.scores)
        if isinstance(choice,OfferingDecision) and choice.assembly:
            assert frame.assembly == choice and len(choice.members)==choice.assembly.achieved+1
            assert isinstance(choice.selected,AssemblyKind)
            surface = choice.members[0]
            assembly_ids[surface.offering.id] = choice.selected.value
            seats = measured.affordances.tables if choice.selected is AssemblyKind.DINING_SET else measured.affordances.desks
            assert {p.site.position for p in choice.members[1:]} <= set(seats[surface.offering.id])
            assert all(measured.affordances.uses[p.offering.id].available for p in choice.members)
        else:
            assert choice.selected == frame.decision.offering.kind
    assert playback.placements == layout.placements
    realized = assess_activities(g.floor,rid,layout.placements)
    circulation = summarize_circulation(g.floor,layout)
    assert not circulation["ordinary_missing"] and not circulation["mechanical_missing"]
    assert circulation["counts"].get("mechanically_usable",0)==len(layout.placements)
    occupied = {point:p for p in layout.placements for point in occupied_tiles(p.site)}
    network = ordinary_network(endpoints(g.floor,room),room.tiles-occupied.keys())
    surfaces = []
    for p in layout.placements:
        if p.offering.kind not in (Kind.WORKTABLE,Kind.DESK):
            continue
        use = realized.affordances.uses[p.offering.id]
        withdrawal = {point for point,direction in slots(p) if point in use.seated and
                      clear_behind(point,direction,occupied,network.reached)}
        surfaces.append({"id":p.offering.id,"kind":p.offering.kind.value,
                         "origin":assembly_ids.get(p.offering.id,"individual"),
                         "dimensions":size_of(p.offering),
                         "perimeter":len(interaction_tiles(p.site) & room.tiles - g.floor.landings),
                         "usable_capacity":use.available,"seats":len(use.seated),
                         "withdrawal_seats":len(withdrawal)})
    offerings = Counter(choice.selected.value for choice in trace if choice.selected is not None)
    timings = {"observed_seconds":elapsed,"snapshot_bytes":sum(f.bytes for f in frames),
               "inventory_json_bytes":len(json.dumps(trace,default=serial))}
    if case.group in ("Pure eating","Pure writing") and case.settings.inventory_seed==11 and max(case.settings.activities)==1:
        start = perf_counter()
        other,stop = generate_inventory(g.floor,rid,g.settings.inventory_settings)
        timings["unobserved_seconds"] = perf_counter()-start
        assert other==layout and stop==terminal
    return {
        "case":asdict(case),"room_area":len(room.tiles),"occupied":terminal.occupied,
        "occupancy":terminal.occupied/len(room.tiles),
        "offering_counts":dict(offerings),
        "counts":{kind.value:sum(p.offering.kind is kind for p in layout.placements) for kind in Kind},
        "termination":terminal.reason,"number_of_decisions":len(trace),
        "remaining_demand":sum(d.weight for d in terminal.demands),
        "remaining_feasible_demand":sum(d.weight for d in terminal.demands if not d.exclusion),
        "stop_probability":terminal.stop_probability,
        "realized":asdict(realized),"ordinary":circulation,"surfaces":surfaces,"timings":timings,
        "placements":[(p.offering.id,p.offering.kind.value,size_of(p.offering),p.site.room_id,p.site.position,
                       p.site.pose.label if isinstance(p.site,RectSite) else "1x1") for p in layout.placements],
        "inventory_trace":trace,"activity_history":activity_history,
        "decisions":[{"id":d.offering.id,"quantile":d.draw.quantile,"count":d.candidate_count,
                      "total_weight":d.total_weight,"selected_weight":d.selected.weight if d.selected else None,
                      "size_choices":d.size_choices,"skip":d.skip_reason} for d in layout.decisions],
    }


def input_key(row: dict[str, Any]) -> tuple[Any,...]:
    s = row["case"]["settings"]
    return s["seed"],s["floor"],s["scenario"],s["room_id"],tuple(s["activities"]),s["inventory_seed"]


def main_sample(row: dict[str, Any]) -> bool:
    return tuple(row["case"]["settings"]["activities"]) in {a for _,a,_ in PROFILES}


def build_galleries(rows: list[dict[str, Any]], diagnostics: dict[str, dict[str, Any]]) -> None:
    main = [row for row in rows if main_sample(row)]
    def group(profile: str, seed: int | None = None, condition: str | None = None) -> list[dict[str, Any]]:
        return [row for row in main if row["case"]["group"]==profile and
                (seed is None or row["case"]["settings"]["inventory_seed"]==seed) and
                (condition is None or row["case"]["condition"]==condition)]
    recognition = [row for row in main if row["case"]["condition"]=="7AB" and row["case"]["settings"]["inventory_seed"]==11]
    mechanisms = [group(profile,seed) for profile,seed in
                  (("Pure eating",29),("Pure writing",29),("Kitchen and dining",11),
                   ("Reading and writing",11),("Unusual mixture",11))]
    diversity = [group(profile,condition="7AB") for profile in ("Pure eating","Reading and writing")]
    diagnostic_groups = []
    for prior_group in DIAGNOSTICS:
        earlier = [diagnostics[code] for code in prior_group]
        combined = next(row for row in rows if input_key(row)==input_key(earlier[0]) and row["case"]["condition"]=="7AB")
        diagnostic_groups.append([*earlier,combined])
    nonempty = [r for r in main if any(r["case"]["settings"]["activities"])]
    crowded = max(nonempty,key=lambda r:r["occupancy"])
    repeated = max(nonempty,key=lambda r:r["counts"]["range"])
    secondary = max(nonempty,key=lambda r:max((score for a,score in
                    zip(r["case"]["settings"]["activities"],r["realized"]["scores"]) if a==0),default=0.))
    oversized = max(nonempty,key=lambda r:max((s["dimensions"][0]*s["dimensions"][1] for s in r["surfaces"]
                        if s["kind"]=="worktable" and not s["seats"]),default=0))
    def code(row: dict[str, Any]) -> str:
        return str(row["case"]["code"])
    many_chairs = max(rows,key=lambda r:r["counts"]["chair"])
    inaccessible = max(rows,key=lambda r:sum(r["counts"].values())-r["realized"]["ordinarily_usable"])
    outliers = list({code(r):r for r in (crowded,repeated,secondary,oversized,many_chairs,inaccessible)}.values())
    groups = {
        "recognizability":{"Identify the activities":recognition},
        "mechanisms":{f"Group {i}":g for i,g in enumerate(mechanisms,1)},
        "diversity":{f"Group {i}":g for i,g in enumerate(diversity,1)},
        "diagnostics":{**{f"Group {i}":g for i,g in enumerate(diagnostic_groups,1)},"Selected outliers":outliers},
    }
    rng = random.Random(70657)
    lib.SDL_SetHint(b"SDL_VIDEO_DRIVER",b"dummy")
    if not lib.SDL_InitSubSystem(lib.SDL_INIT_VIDEO):
        raise RuntimeError("Cannot initialize software rendering")
    window = new_window(530,460,flags=lib.SDL_WINDOW_HIDDEN)
    renderer = new_renderer(window,driver="software",vsync=0)
    canvas = Canvas(renderer)
    cache: dict[str,str] = {}
    try:
        for gallery, sections in groups.items():
            cards: dict[str,list[tuple[str,str]]] = {}
            for title,group_rows in sections.items():
                rng.shuffle(group_rows)
                cards[title] = []
                for row in group_rows:
                    identity = code(row)
                    if identity not in cache:
                        g,placed = restore_layout(row)
                        cache[identity] = render(g,placed,canvas)
                    cards[title].append((identity,cache[identity]))
            html = gallery_html(cards).replace("Experiment four blind review","Experiment seven blind review")
            (DOCS/f"{STEM}-{gallery}-blind.html").write_text(html)
    finally:
        canvas.textures.clear()
        del canvas,renderer,window
        lib.SDL_QuitSubSystem(lib.SDL_INIT_VIDEO)
    (DOCS/f"{STEM}-gallery-mapping.json").write_text(json.dumps(
        {key:{title:[code(r) for r in group_rows] for title,group_rows in sections.items()}
         for key,sections in groups.items()},indent=2)+"\n")


def build_reveal(rows: list[dict[str, Any]], diagnostics: dict[str, dict[str, Any]]) -> None:
    lines = ["# Experiment seven — revealed mapping","",
             "Each identifier replays with `venv/bin/python tower_lab.py --case IDENTIFIER`. Select Reveal after review.",
             "Activities and scores are cooking/eating/reading/writing. Physical counts are range/table/cupboard/desk/bookcase/chair.",
             "Offerings count excludes STOP. Area is occupied/room-owned interior tiles.","",
             "| Case | Condition | Geometry | Seed | Intended | Offerings | Physical counts | Area | Realized | Stop |",
             "| --- | --- | --- | ---: | --- | ---: | --- | --- | --- | --- |"]
    for row in rows:
        case = row["case"]
        spec = case["settings"]
        geo = spec["scenario"] or f'Tower {spec["seed"]}/{spec["floor"]}'
        geo += f' room {spec["room_id"]}'
        intended = "/".join(f"{a:g}" for a in spec["activities"])
        physical = "/".join(str(row["counts"][k]) for k in ("range","worktable","cupboard","desk","bookcase","chair"))
        realized = "/".join(f"{a:.2f}" for a in row["realized"]["scores"])
        lines.append(f'| {case["code"]} | {case["condition"]} | {geo} | {spec["inventory_seed"]} | {intended} | {sum(row["offering_counts"].values())} | {physical} | {row["occupied"]}/{row["room_area"]} | {realized} | {row["termination"]} |')
    lines += ["","## Historical diagnostic aliases","","| Blind ID | Original replay | Original condition |","| --- | --- | --- |"]
    for old,row in diagnostics.items():
        lines.append(f'| {row["case"]["code"]} | {old} | {row["case"]["condition"]} |')
    lines += ["","[Raw new evidence](furnishing-experiment-7-evidence.jsonl) · [Replay settings](furnishing-experiment-7-cases.json) · "
              "[Gallery mapping](furnishing-experiment-7-gallery-mapping.json) · [Results](furnishing-experiment-7-results.md).",""]
    (DOCS/f"{STEM}-reveal.md").write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--gallery-only",action="store_true")
    parser.add_argument("--resume",action="store_true")
    args = parser.parse_args()
    cases = experiments()
    diagnostics = diagnostic_rows()
    evidence_path = DOCS/f"{STEM}-evidence.jsonl"
    if not args.gallery_only:
        manifest = {c.code:asdict(c.settings) for c in cases}
        manifest.update({row["case"]["code"]:row["case"]["settings"] for row in diagnostics.values()})
        completed = evidence_path.read_text().splitlines() if args.resume and evidence_path.exists() else []
        for case,line in zip(cases,completed):
            assert json.loads(line)["case"]==json.loads(json.dumps(asdict(case)))
        (DOCS/f"{STEM}-cases.json").write_text(json.dumps(manifest,indent=2)+"\n")
        with ProcessPoolExecutor(max_workers=args.workers) as pool, evidence_path.open("a" if completed else "w") as output:
            for i,row in enumerate(pool.map(evaluate,cases[len(completed):]),len(completed)+1):
                output.write(json.dumps(row,default=serial)+"\n")
                output.flush()
                print(f"{i}/{len(cases)} {row['case']['code']} {row['timings']['observed_seconds']:.2f}s",flush=True)
    rows = [json.loads(line) for line in evidence_path.read_text().splitlines()]
    assert len(rows)==len(cases)
    old = {input_key(row):row for row in historical() if row["case"]["condition"]=="6C"}
    for row in rows:
        if row["case"]["condition"]=="6C":
            previous = old[input_key(row)]
            for key in ("placements","decisions","inventory_trace","realized","ordinary","activity_history"):
                assert row[key]==previous[key],(row["case"]["code"],key)
    build_galleries(rows,diagnostics)
    build_reveal(rows,diagnostics)


if __name__ == "__main__":
    main()
