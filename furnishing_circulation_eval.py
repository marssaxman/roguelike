#!/usr/bin/env python3
"""Matched experiment-five evaluation and anonymous offline contact sheets."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
import json
from pathlib import Path
import random
from typing import Any

from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from furnishing_space_eval import Case, encode, evaluate, gallery_html, render, restore_layout
from tower_lab_model import Settings
from tower_lab_view import Canvas

DOCS = Path(__file__).resolve().parent / "docs"


def base(**kwargs: Any) -> Settings:
    return replace(Settings(seed=6, clearance=True, circulation=True, openness=True), **kwargs)


def experiments(stage: str) -> list[Case]:
    if stage == "R":
        # One configuration only. Seed 10 has a high intrinsic table-size quantile
        # (.9951) and provides a deliberate check that a spacious hall can still
        # receive an extravagant table. The remaining seeds reuse prior controls.
        recommended_fixtures = (
            ("Spacious hall · large intrinsic draw", Settings(seed=10,scenario="table-spacious")),
            ("Banquet hall", Settings(seed=3,scenario="table-large")),
            ("Narrow room", Settings(seed=3,scenario="narrow")),
            ("Concave mixed furnishings", Settings(seed=6,scenario="l-shaped")),
            ("Upper tower floor", Settings(seed=42,floor=9,density=.20)),
            ("Middle tower floor", Settings(seed=6,floor=5,density=.10)),
        )
        return [Case(f"E5-R{index:03}",name,"recommended",settings.recommended(),True)
                for index,(name,settings) in enumerate(recommended_fixtures,1)]
    groups: list[tuple[str, list[tuple[str, Settings]], bool]] = []
    if stage == "A":
        fixtures = [
            ("Banquet hall", base(scenario="table-large"), True),
            ("Four tables", base(scenario="table-small"), True),
            ("Narrow opposite openings", base(scenario="narrow"), True),
            ("Alternate protected lane", base(scenario="narrow-alternate"), True),
            ("Recorded B-19 room", base(seed=42,floor=1,scenario="B-19-room10",size_policy="geometry"), True),
            ("Mixed furnishings", base(scenario="mixed",alignment=True), False),
            ("Concave room", base(scenario="l-shaped",alignment=True), True),
            ("Comparable rectangle", base(scenario="equal-rectangle",alignment=True), True),
            ("Door in shelving wall", base(scenario="shelves-door",alignment=True), False),
            ("Passage in shelving wall", base(scenario="shelves-passage",alignment=True), False),
            ("Reversed mixed sequence", base(scenario="mixed",order="reverse",alignment=True), False),
            ("Largest-first variable sequence", base(scenario="mixed",order="largest",alignment=True,size_policy="geometry"), False),
            ("Seed 42 upper · 10%", base(seed=42,floor=9,mode="variable",density=.10,alignment=True,size_policy="geometry"), False),
            ("Seed 42 upper · 20%", base(seed=42,floor=9,mode="variable",density=.20,alignment=True,size_policy="geometry"), True),
            ("Seed 6 upper · 10%", base(floor=9,mode="variable",density=.10,alignment=True,size_policy="geometry"), False),
            ("Seed 6 middle · 10% pre-sized", base(floor=5,mode="variable",density=.10,alignment=True), False),
            ("Seed 42 ground · 10% pre-sized", base(seed=42,floor=1,mode="variable",density=.10,alignment=True), False),
            ("Narrow room · variable sizes", base(scenario="narrow",size_policy="geometry"), False),
            ("Narrow room · other size draw", base(seed=3,scenario="narrow",size_policy="geometry"), False),
            ("Spacious hall · variable sizes", base(scenario="table-large",size_policy="geometry"), False),
            ("Spacious hall · other size draw", base(seed=3,scenario="table-large",size_policy="geometry"), False),
            ("Recorded clearance-only hall", base(scenario="table-large",circulation=False,openness=False), False),
        ]
        for title, settings, gallery in fixtures:
            policies = [(p, replace(settings,ordinary_policy=p)) for p in ("existing","strict","adaptive")]
            if title in ("Banquet hall","Alternate protected lane","Recorded B-19 room","Concave room","Seed 42 upper · 20%"):
                policies.append(("adaptive no reference",replace(settings,ordinary_policy="adaptive",lane_reference=False)))
            groups.append((title,policies,gallery))
    elif stage == "B":
        for title, settings, gallery in (
            ("Recorded B-19 room", base(seed=42,floor=1,scenario="B-19-room10",size_policy="geometry"), True),
            ("Narrow variable table", base(scenario="narrow",size_policy="geometry"), True),
            ("Narrow alternate lane", base(seed=3,scenario="narrow-alternate",size_policy="geometry"), False),
            ("Narrow six-tile shapes", base(seed=3,scenario="narrow",size_policy="geometry",table_sizes=((1,6),(2,3))), False),
            ("Spacious banquet hall", base(scenario="table-large"), True),
            ("Spacious variable table", base(seed=3,scenario="table-large",size_policy="geometry"), False),
            ("Concave mixed use", base(scenario="l-shaped",alignment=True,size_policy="geometry"), True),
            ("Mixed use", base(scenario="mixed",alignment=True,size_policy="geometry"), False),
            ("Upper floor · 15%", base(seed=42,floor=9,mode="variable",density=.15,size_policy="geometry",alignment=True), False),
        ):
            groups.append((title,[(name,replace(settings,ordinary_policy="adaptive",use_conflicts=use))
                                  for name,use in (("adaptive",False),("in-use",True))],gallery))
    elif stage == "C":
        for title, settings, gallery in (
            ("Banquet seating", base(scenario="table-large",ordinary_policy="adaptive",use_conflicts=True), True),
            ("Four smaller tables", base(scenario="table-small",ordinary_policy="adaptive",use_conflicts=True), True),
            ("Narrow service room", base(seed=3,scenario="narrow",size_policy="geometry",ordinary_policy="adaptive",use_conflicts=True), True),
            ("Concave surroundings", base(scenario="l-shaped",alignment=True,ordinary_policy="adaptive",use_conflicts=True), True),
            ("Mixed furnishings", base(scenario="mixed",alignment=True,ordinary_policy="adaptive",use_conflicts=True), False),
            ("Upper tower · 20%", base(seed=42,floor=9,mode="variable",density=.20,size_policy="geometry",alignment=True,ordinary_policy="adaptive",use_conflicts=True), False),
            ("Strict small tables", base(scenario="table-small",ordinary_policy="strict"), False),
            ("Strict mixed room", base(scenario="mixed",alignment=True,ordinary_policy="strict"), False),
        ):
            groups.append((title,[(name,replace(settings,openness=openness))
                                  for name,openness in (("openness",True),("no openness",False))],gallery))
    rng = random.Random({"A":71294,"B":62287,"C":91321}[stage])
    numbers = list(range(1,sum(len(conditions) for _,conditions,_ in groups)+1))
    rng.shuffle(numbers)
    cases = []
    for group, conditions, gallery in groups:
        rng.shuffle(conditions)
        cases += [Case(f"E5-{stage}{numbers.pop():03}",group,name,settings,gallery) for name,settings in conditions]
    return cases


def build_gallery(stage: str) -> None:
    rows = [json.loads(line) for line in
            (DOCS/f"furnishing-experiment-5-{stage}-evidence.jsonl").read_text().splitlines()]
    selected = {row["case"]["group"] for row in rows if row["case"]["gallery"]}
    # Preserve additional matched counterexamples selected by explicit measured failures.
    failures = [row for row in rows if row["case"]["group"] not in selected and
                (row["ordinary"]["ordinary_missing"] or row["measurements"]["skips"])]
    if failures:
        worst = max(failures,key=lambda row:(len(row["ordinary"]["ordinary_missing"]),
                                             sum(row["measurements"]["skips"].values())))
        selected.add(worst["case"]["group"])
    if stage == "A":
        selected.add("Recorded clearance-only hall")
        reused = [row for row in rows if row["case"]["condition"] == "adaptive"
                  and row["case"]["group"] not in selected]
        if reused:
            most = max(reused,key=lambda r:sum(len(room["lane_occupied"]) for room in r["ordinary"]["rooms"]))
            selected.add(most["case"]["group"])
    if stage == "C":
        selected.add("Strict small tables")
    groups: dict[str,list[tuple[str,str]]] = {}
    lib.SDL_SetHint(b"SDL_VIDEO_DRIVER",b"dummy")
    if not lib.SDL_InitSubSystem(lib.SDL_INIT_VIDEO):
        raise RuntimeError("Cannot initialize SDL software rendering")
    window = new_window(530,460,flags=lib.SDL_WINDOW_HIDDEN)
    renderer = new_renderer(window,driver="software",vsync=0)
    canvas = Canvas(renderer)
    try:
        for row in rows:
            case = row["case"]
            if case["group"] in selected:
                geometry, placed = restore_layout(row)
                title = "Recommended local furnishing · sanity check" if stage == "R" else case["group"]
                caption = f'{case["code"]} · {case["group"]}' if stage == "R" else case["code"]
                groups.setdefault(title,[]).append((caption,render(geometry,placed,canvas)))
    finally:
        canvas.textures.clear()
        del canvas,renderer,window
        lib.SDL_QuitSubSystem(lib.SDL_INIT_VIDEO)
    html = gallery_html(groups).replace("Experiment four blind review","Experiment five blind review")
    if stage == "R":
        html = html.replace("Experiment five blind review","Recommended furnishing configuration")
        html = html.replace("Tower Lab · Blind comparisons","Tower Lab · Recommended configuration")
        html = html.replace("Compare the arrangements within each group. Case codes can be opened in Tower Lab. The generation conditions and measurements are recorded separately.",
                            "Six representative layouts using the reviewed configuration, including geometry-conditioned sizes with intrinsic floor 0.05. Case codes can be opened directly in Tower Lab.")
        (DOCS/"furnishing-experiment-5-R-contact.html").write_text(html)
    else:
        (DOCS/f"furnishing-experiment-5-{stage}-blind.html").write_text(html)


def run(stage: str, workers: int) -> None:
    cases = experiments(stage)
    manifest = {case.code:asdict(case.settings) for case in cases}
    (DOCS/f"furnishing-experiment-5-{stage}-cases.json").write_text(json.dumps(manifest,indent=2)+"\n")
    with ProcessPoolExecutor(max_workers=workers) as pool:
        with (DOCS/f"furnishing-experiment-5-{stage}-evidence.jsonl").open("w") as evidence:
            for index,row in enumerate(pool.map(evaluate,cases),1):
                evidence.write(json.dumps(row,default=encode)+"\n")
                evidence.flush()
                print(f"{stage} {index}/{len(cases)} {cases[index-1].code} {row['timings']['observed_seconds']:.2f}s",flush=True)
    build_gallery(stage)


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("A","B","C","R","all"),default="all")
    parser.add_argument("--workers",type=int,default=4)
    parser.add_argument("--gallery-only",action="store_true")
    args=parser.parse_args()
    for stage in ("A","B","C") if args.stage=="all" else (args.stage,):
        if args.gallery_only:
            build_gallery(stage)
        else:
            run(stage,args.workers)
    if args.stage == "R":
        return
    manifest={}
    for stage in ("A","B","C"):
        path=DOCS/f"furnishing-experiment-5-{stage}-cases.json"
        if path.exists():
            manifest.update(json.loads(path.read_text()))
    (DOCS/"furnishing-experiment-5-cases.json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__=="__main__":
    main()
