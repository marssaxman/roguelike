#!/usr/bin/env python3
"""Final experiment-seven worktable activity-matrix sensitivity check."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0,str(Path(__file__).resolve().parent / "src"))

from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from furnishing_assembly_eval import evaluate, input_key
from furnishing_inventory_eval import serial
from furnishing_space_eval import Case, gallery_html, recorded_settings, render, restore_layout
from tower_lab_view import Canvas

DOCS = Path(__file__).resolve().parent / "docs"
STEM = "furnishing-experiment-7-matrix"
MATRICES = ("7AB","7AB-E0","7AB-W0","7AB-EW0")
SUFFIXES = ("C","E0","W0","EW0")
PRIORITY = ("E7-059","E7-046","E7-037","E7-040","E7-042","E7-101","E7-110","E7-111","E7-010")
ADDITIONAL_CHANGED = ("E7-100","E7-108")
LABELS = ("Current (1,1)","Remove eating (0,1)","Remove writing (1,0)","Remove both (0,0)")


def baseline_rows() -> list[dict[str, Any]]:
    return [row for line in (DOCS/"furnishing-experiment-7-evidence.jsonl").read_text().splitlines()
            if (row:=json.loads(line))["case"]["condition"]=="7AB"]


def cases() -> list[Case]:
    result = []
    for row in baseline_rows():
        source = row["case"]
        settings = recorded_settings(source["settings"])
        a,b,c,d = settings.activities
        settings = replace(settings,activities=(a,b,c,d))
        for condition,suffix in zip(MATRICES,SUFFIXES):
            result.append(Case(f"E7-M{source['code'][3:]}-{suffix}",source["group"],condition,
                               replace(settings,inventory_condition=condition),source["code"] in PRIORITY))
    return result


def source_code(code: str) -> str:
    return "E7-"+code.split("-")[1][1:]


def verify_baseline(rows: list[dict[str, Any]]) -> None:
    original = {row["case"]["code"]:row for row in baseline_rows()}
    for row in rows:
        source = original[source_code(row["case"]["code"])]
        assert input_key(row)==input_key(source)
        if row["case"]["condition"]=="7AB":
            for key in source.keys()-{"case","timings"}:
                assert row[key]==source[key],(row["case"]["code"],key)


def build_contact_sheet(rows: list[dict[str, Any]]) -> None:
    # Four columns in the supplied order, so both individual removals are directly comparable.
    groups: dict[str,list[tuple[str,str]]] = {}
    lib.SDL_SetHint(b"SDL_VIDEO_DRIVER",b"dummy")
    if not lib.SDL_InitSubSystem(lib.SDL_INIT_VIDEO):
        raise RuntimeError("Cannot initialize software rendering")
    window = new_window(390,340,flags=lib.SDL_WINDOW_HIDDEN)
    renderer = new_renderer(window,driver="software",vsync=0)
    canvas = Canvas(renderer)
    try:
        for source in (*PRIORITY,*ADDITIONAL_CHANGED):
            matched = [next(r for r in rows if source_code(r["case"]["code"])==source and
                            r["case"]["condition"]==condition) for condition in MATRICES]
            title = f"{source} · {matched[0]['case']['group']} · seed {matched[0]['case']['settings']['inventory_seed']}"
            if source in ADDITIONAL_CHANGED:
                title += " · additionally selected changed case"
            cards = []
            # If all four layouts are identical, the single image represents all conditions.
            if all(r["placements"]==matched[0]["placements"] for r in matched[1:]):
                g,placed = restore_layout(matched[0])
                cards.append((f"All four layouts identical · {matched[0]['case']['code']} · {matched[0]['occupied']}/{matched[0]['room_area']} tiles",
                              render(g,placed,canvas)))
            else:
                for label,row in zip(LABELS,matched):
                    g,placed = restore_layout(row)
                    scores = "/".join(f"{s:.2f}" for s in row["realized"]["scores"])
                    cards.append((f"{label} · {row['case']['code']} · {row['occupied']}/{row['room_area']} tiles · C/E/R/W {scores}",
                                  render(g,placed,canvas)))
            groups[title] = cards
    finally:
        canvas.textures.clear()
        del canvas,renderer,window
        lib.SDL_QuitSubSystem(lib.SDL_INIT_VIDEO)
    html = gallery_html(groups).replace("Experiment four blind review","Experiment seven matrix sensitivity").replace(
        "Tower Lab · Blind comparisons","Experiment seven · Worktable affinity sensitivity").replace(
        "Compare the arrangements within each group. Case codes can be opened in Tower Lab. The generation conditions and measurements are recorded separately.",
        "Each row uses identical intended activities, geometry and seed. Columns show the original unscaled eating/writing worktable entries. Scores are cooking/eating/reading/writing. Open each case in Tower Lab for its acquisition history.")
    html = html.replace("repeat(auto-fit,minmax(255px,1fr))","repeat(4,minmax(200px,1fr))").replace(
        ".grid{display:grid;",".grid{display:grid;min-width:836px;").replace("section{padding-bottom:16px;","section{overflow-x:auto;padding-bottom:16px;")
    (DOCS/f"{STEM}-contact.html").write_text(html+"\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--gallery-only",action="store_true")
    args = parser.parse_args()
    planned = cases()
    evidence = DOCS/f"{STEM}-evidence.jsonl"
    if not args.gallery_only:
        completed = evidence.read_text().splitlines() if args.resume and evidence.exists() else []
        for case,line in zip(planned,completed):
            assert json.loads(line)["case"]==json.loads(json.dumps(asdict(case)))
        (DOCS/f"{STEM}-cases.json").write_text(json.dumps({c.code:asdict(c.settings) for c in planned},indent=2)+"\n")
        with ProcessPoolExecutor(max_workers=args.workers) as pool, evidence.open("a" if completed else "w") as output:
            for i,row in enumerate(pool.map(evaluate,planned[len(completed):]),len(completed)+1):
                output.write(json.dumps(row,default=serial)+"\n")
                output.flush()
                print(f"{i}/{len(planned)} {row['case']['code']} {row['timings']['observed_seconds']:.2f}s",flush=True)
    rows = [json.loads(line) for line in evidence.read_text().splitlines()]
    assert len(rows)==len(planned)==120
    verify_baseline(rows)
    build_contact_sheet(rows)


if __name__ == "__main__":
    main()
