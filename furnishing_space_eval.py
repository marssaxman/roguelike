#!/usr/bin/env python3
"""Reproduce experiment-four measurements and anonymous offline contact sheets."""

import argparse
from base64 import b64encode
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, is_dataclass, replace
from html import escape
from io import BytesIO
import json
from pathlib import Path
import random
import sys
from time import perf_counter
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PIL import Image
from tcod import lib
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from furnishing_circulation import CirculationRules
from furnishing_experiment import Condition, Kind, Layout, Placement, Rejection, Site
from furnishing_geometry import Pose, RectSite, SizedOffering, inspect_pose, poses_for, size_of
from furnishing_rectangles import generate_rectangular_layout, size_weights
from furnishing_space_observations import summarize_space
from furnishing_circulation_observations import summarize_circulation
from furnishing_space import SpaceRules
from tower_lab_model import Geometry, Layer, ObservedDecision, Playback, Settings, Viewport, prepare_experiment, run_generation
from tower_lab_view import BG, Canvas, KIND_COLORS, draw_floor

DOCS = Path(__file__).resolve().parent / "docs"


@dataclass(frozen=True)
class Case:
    code: str
    group: str
    condition: str
    settings: Settings
    gallery: bool


def experiments(stage: str) -> list[Case]:
    groups: list[tuple[str, list[tuple[str, Settings]], bool]] = []
    combined = SpaceRules(True, True, True)
    conditions = (("control", SpaceRules()), ("clearance", SpaceRules(clearance=True)),
                  ("circulation", SpaceRules(circulation=True)), ("openness", SpaceRules(openness=True)),
                  ("combined", combined))
    def with_rules(settings: Settings, rules: SpaceRules) -> Settings:
        return replace(settings,clearance=rules.clearance,circulation=rules.circulation,openness=rules.openness)
    if stage == "space":
        fixtures = (("Banquet table and twelve chairs", Settings(seed=6, scenario="table-large")),
                    ("Four smaller tables and twelve chairs", Settings(seed=6, scenario="table-small")),
                    ("Narrow corridor with opposite openings", Settings(seed=6, scenario="narrow")),
                    ("Alternative protected route", Settings(seed=6, scenario="narrow-alternate")),
                    ("Recorded ground-floor room", Settings(seed=42,floor=1,scenario="B-19-room10")),
                    ("Continuous shelving wall", Settings(seed=6,scenario="shelves-long",alignment=True)),
                    ("Interrupted shelving wall", Settings(seed=6,scenario="shelves-door",alignment=True)),
                    ("Mixed furnishings and later placements", Settings(seed=6,scenario="mixed",alignment=True)),
                    ("Concave room", Settings(seed=6,scenario="l-shaped",alignment=True)),
                    ("Comparable rectangular room", Settings(seed=6,scenario="equal-rectangle",alignment=True)),
                    ("Upper tower floor", Settings(seed=6,floor=9,mode="variable",density=.15,alignment=True)),
                    ("Second upper tower floor", Settings(seed=42,floor=9,mode="variable",density=.15,alignment=True)))
        for title, settings in fixtures:
            groups.append((title, [(name, with_rules(settings, flags)) for name, flags in conditions], True))
        for title, settings in (
            ("Middle tower floor", Settings(seed=6,floor=5,mode="variable",density=.10,alignment=True)),
            ("Ground floor at density 10%", Settings(seed=42,floor=1,mode="variable",density=.10,alignment=True)),
            ("Reversed mixed inventory", Settings(seed=6,scenario="mixed",order="reverse",alignment=True)),
            ("Largest-first mixed inventory", Settings(seed=6,scenario="mixed",order="largest",alignment=True)),
            ("Reversed hall inventory", Settings(seed=6,scenario="table-small",order="reverse")),
        ):
            groups.append((title, [(name,with_rules(settings,flags)) for name,flags in (conditions[0],conditions[-1])],True))
    else:
        for fixture in ("table-large","narrow","shelves-long","shelves-door","mixed","l-shaped","equal-rectangle"):
            for seed in range(1,9):
                settings = Settings(seed=seed,scenario=fixture,alignment=True,clearance=True,circulation=True,openness=True)
                groups.append((f"Size choice · {fixture} · draw population {seed}",
                               [(policy,replace(settings,size_policy=policy)) for policy in
                                ("independent","feasible","geometry")],seed in (3,6)))
        for title, settings in (
            ("Recorded room size choices", Settings(seed=42,floor=1,scenario="B-19-room10",clearance=True,circulation=True,openness=True)),
            ("Nominal largest-first size choices", Settings(seed=6,scenario="mixed",order="largest",alignment=True,clearance=True,circulation=True,openness=True)),
            ("Upper tower size choices", Settings(seed=6,floor=9,mode="variable",alignment=True,clearance=True,circulation=True,openness=True)),
            ("Equal six-tile table shapes", Settings(seed=6,scenario="narrow",table_sizes=((1,6),(2,3)),clearance=True,circulation=True,openness=True)),
            ("Equal eight-tile table shapes", Settings(seed=6,scenario="narrow",table_sizes=((1,8),(2,4)),clearance=True,circulation=True,openness=True)),
        ):
            groups.append((title,[(policy,replace(settings,size_policy=policy)) for policy in
                                  ("independent","feasible","geometry")],True))
    rng = random.Random(92481 if stage == "space" else 301921)
    prefix = "E4-S" if stage == "space" else "E4-D"
    cases = []
    numbers = list(range(1,sum(len(rows) for _,rows,_ in groups)+1))
    rng.shuffle(numbers)
    for group, rows, gallery in groups:
        rng.shuffle(rows)
        for condition, settings in rows:
            cases.append(Case(f"{prefix}{numbers.pop():03}", group, condition, settings, gallery))
    return cases


def unobserved(geometry: Geometry, plan: Any) -> Layout:
    s = geometry.settings
    return generate_rectangular_layout(geometry.floor, plan.draws, condition=s.condition,
                                       room_id=s.room_id, table_edges=s.table_edges, alignment=s.alignment,
                                       rules=s.rules, size_policy=s.size_policy, table_sizes=s.table_sizes,
                                       initial=geometry.initial,circulation=s.circulation_rules,
                                       intrinsic_size_floor=s.intrinsic_size_floor)


def rejection_counts(geometry: Geometry, frame: ObservedDecision, all_poses: bool = False) -> dict[str, int]:
    if frame.pose_rejected is None or (frame.decision.selected is not None and not all_poses):
        return {}
    rooms = (room for rid, room in geometry.floor.analysis.rooms.items()
             if geometry.settings.room_id is None or rid == geometry.settings.room_id)
    anchors = (point for room in rooms for point in room.tiles)
    return dict(Counter(Rejection(int(code)).name for point in anchors
                        for code in frame.pose_rejected[:,point[0],point[1]] if code))


def evaluate(case: Case) -> dict[str, Any]:
    start = perf_counter()
    geometries: list[Geometry] = []
    frames: list[ObservedDecision] = []
    layout = run_generation(case.settings, geometries.append, frames.append)
    assert layout is not None
    elapsed = perf_counter() - start
    geometry = geometries[0]
    for frame in frames:
        decision = frame.decision
        if decision.selected:
            assert abs(float(frame.values[:,4].sum()) - 1) < 1e-10
            match = next(i for i in range(len(frame.sites)) if frame.site_at(i).position == decision.selected.site.position
                         and (not isinstance(decision.selected.site,RectSite)
                              or isinstance(site := frame.site_at(i),RectSite) and site.pose == decision.selected.site.pose))
            assert abs(float(frame.values[match,3]) - decision.selected.weight) < 1e-10
    timings = {"observed_seconds": elapsed, "snapshot_bytes": sum(frame.bytes for frame in frames),
               "max_poses": max((len(frame.sites) for frame in frames),default=0)}
    # Selected representative cases measure observation overhead and exact equivalence.
    if (case.condition == "recommended" and case.group in ("Spacious hall · large intrinsic draw","Upper tower floor")) or (case.code.startswith("E5-") and case.condition in ("adaptive","in-use") and case.group in
        ("Banquet hall", "Recorded B-19 room", "Seed 42 ground · 10% pre-sized", "Narrow room · variable sizes", "Mixed use")) or (case.condition in ("combined","geometry") and (case.group in ("Ground floor at density 10%",
        "Concave room","Recorded room size choices","Banquet table and twelve chairs",
        "Size choice · table-large · draw population 6","Upper tower size choices"))):
        g, plan = prepare_experiment(case.settings)
        start = perf_counter()
        other = unobserved(g,plan)
        timings["unobserved_seconds"] = perf_counter()-start
        assert other == layout
        timings["observed_unobserved_equal"] = True
    row: dict[str, Any] = {"case": asdict(case), "measurements": summarize_space(geometry.floor,layout,geometry.initial,geometry.budget,
                                   protect_lane=geometry.settings.ordinary_policy!="adaptive"),
           "timings": timings,
           "placements": [(p.offering.id,p.offering.kind.value,size_of(p.offering),p.site.room_id,p.site.position,
                           p.site.pose.label if isinstance(p.site,RectSite) else "1x1") for p in layout.placements],
           "decisions": [{"id":d.offering.id,"quantile":d.draw.quantile,"count":d.candidate_count,
                          "total_weight":d.total_weight,"selected":d.selected.site.position if d.selected else None,
                          "selected_weight":d.selected.weight if d.selected else None,
                          "space":d.selected.space if d.selected else None,"skip":d.skip_reason,
                          "size_choices":d.size_choices, "rejections":rejection_counts(geometry,frame)}
                         for d,frame in zip(layout.decisions,frames)]}
    if case.code.startswith("E5-"):
        ordinary = summarize_circulation(geometry.floor,layout)
        row["ordinary"] = ordinary
        if geometry.settings.ordinary_policy != "existing":
            assert not ordinary["ordinary_missing"], case.code
            assert ordinary["counts"]["rooms"] == ordinary["counts"]["connected_rooms"], case.code
        for d,frame,record in zip(layout.decisions,frames,row["decisions"]):
            record["rejections"] = rejection_counts(geometry,frame,all_poses=True)
            if frame.use_values is not None:
                values = frame.use_values
                no_access = values[:,1] + values[:,2] == 0
                lowered = values[:,5] > 0
                record["use_candidate_audit"] = {
                    "legal": len(values), "no_access": int(no_access.sum()),
                    "no_access_neutral": int((no_access & (values[:,0] == 1)).sum()),
                    "lost_available": int((values[:,4] > 0).sum()),
                    "lost_and_lower_conflict": int(lowered.sum()),
                    "lost_and_lower_conflict_neutral": int((lowered & (values[:,0] == 1)).sum()),
                    "lost_all": int((values[:,6] > 0).sum()),
                }
            if geometry.settings.size_policy == "geometry" and len(d.size_choices) > 1 and case.condition != "recommended":
                sensitivities = []
                for intrinsic_floor in (.25,.10,.05):
                    weights = size_weights(d.size_choices,True,intrinsic_floor)
                    total = sum(weights)
                    probabilities = [weight/total if total else 0. for weight in weights]
                    sensitivities.append({"floor":intrinsic_floor,"probabilities":probabilities})
                record["size_floor_sensitivity"] = sensitivities
    return row


class FinalPlayback(Playback):
    def __init__(self, geometry: Geometry, placed: tuple[Placement, ...]) -> None:
        super().__init__(geometry)
        self.final_placements = placed
        self.complete = True

    @property
    def placements(self) -> tuple[Placement, ...]:
        return self.final_placements


def render(geometry: Geometry, placed: tuple[Placement, ...], canvas: Canvas) -> str:
    width,height=canvas.renderer.output_size
    canvas.fill((0,0,width,height),BG)
    bounds=geometry.bounds
    if geometry.settings.scenario == "B-19-room10":
        (left,top),(right,bottom)=geometry.floor.analysis.rooms[10].bounds
        bounds=(left-1,top-1,right+2,bottom+2)
    view=Viewport((10,10,width-20,height-20),bounds)
    draw_floor(canvas,FinalPlayback(geometry,placed),view,Layer.MAP,set(),None,None)
    output=BytesIO()
    Image.fromarray(canvas.renderer.read_pixels(format="RGB")).save(output,format="PNG",optimize=True)
    return b64encode(output.getvalue()).decode("ascii")


def encode(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value,type):
        return asdict(value)
    raise TypeError(type(value).__name__)


def gallery_html(groups: dict[str,list[tuple[str,str]]]) -> str:
    key = " · ".join(f'<span style="color:rgb{color}">{escape(kind.value.title())}</span>' for kind,color in KIND_COLORS.items())
    sections = []
    for title, cards in groups.items():
        figures = "".join(f'<figure><img alt="Floor plan {code}" src="data:image/png;base64,{png}"><figcaption>{code}</figcaption></figure>'
                          for code,png in cards)
        sections.append(f'<section><h2>{escape(title)}</h2><div class="grid">{figures}</div></section>')
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tower Lab · Experiment four blind review</title><style>
body{background:#111720;color:#e6edf7;font:17px system-ui;margin:28px}h1{font-size:28px;margin-bottom:4px}h2{font-size:20px;margin:24px 0 8px}
p{color:#a8b9ca;max-width:900px;line-height:1.5}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(255px,1fr));gap:12px}
figure{margin:0;background:#192330;border:1px solid #354657;border-radius:6px;overflow:hidden}img{display:block;width:100%;height:auto}
figcaption{padding:10px;text-align:center;color:#e6edf7;font-weight:550}section{padding-bottom:16px;border-bottom:1px solid #354657}
</style><h1>Tower Lab · Blind comparisons</h1><p>Compare the arrangements within each group. Case codes can be opened in Tower Lab. The generation conditions and measurements are recorded separately.</p>""" + f"<p>{key}</p>" + "".join(sections) + "</html>"


def recorded_settings(values: dict[str, Any]) -> Settings:
    values = dict(values)
    values["condition"] = Condition(values["condition"])
    values["sizes"] = tuple((identity,tuple(size)) for identity,size in values["sizes"])
    values["table_sizes"] = tuple(tuple(size) for size in values["table_sizes"])
    return Settings(**values)


def restore_layout(row: dict[str, Any]) -> tuple[Geometry, tuple[Placement, ...]]:
    geometry, _ = prepare_experiment(recorded_settings(row["case"]["settings"]))
    placements: list[Placement] = []
    for identity, kind, size, rid, anchor, label in row["placements"]:
        offering = SizedOffering(identity,Kind(kind),tuple(size))
        pose = Pose() if label == "1x1" else next(p for p in poses_for(offering) if p.label == label)
        site = inspect_pose(geometry.floor,offering,placements,tuple(anchor),pose,
                            circulation=geometry.settings.circulation_rules if identity not in {p.offering.id for p in geometry.initial} else CirculationRules())
        if not isinstance(site,Site) or site.room_id != rid:
            raise ValueError(f"Evidence cannot restore {row['case']['code']} furnishing {identity}")
        placements.append(Placement(offering,site))
    return geometry,tuple(placements)


def build_gallery(stage: str) -> None:
    rows = [json.loads(line) for line in
            (DOCS/f"furnishing-experiment-4-{stage}-evidence.jsonl").read_text().splitlines()]
    # Keep all predeclared gallery groups, plus their matched counterparts whenever
    # an offering failed in a group outside the primary visual sample.
    selected = {r["case"]["group"] for r in rows if r["case"]["gallery"] or r["measurements"]["skips"]}
    if stage == "size":
        sized = [(r["case"]["group"], d) for r in rows if r["case"]["condition"] == "geometry"
                 for d in r["measurements"]["size_draws"] if d["placed"]]
        for first, second in (("top_three","expected"),("expected","realized")):
            if sized:
                group, _ = max(sized,key=lambda item:item[1][first]-item[1][second])
                selected.add(group)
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
                groups.setdefault(case["group"],[]).append((case["code"],render(geometry,placed,canvas)))
    finally:
        canvas.textures.clear()
        del canvas,renderer,window
        lib.SDL_QuitSubSystem(lib.SDL_INIT_VIDEO)
    (DOCS/f"furnishing-experiment-4-{stage}-blind.html").write_text(gallery_html(groups))


def run(stage: str, workers: int) -> None:
    cases = experiments(stage)
    manifest = {case.code:asdict(case.settings) for case in cases}
    (DOCS/f"furnishing-experiment-4-{stage}-cases.json").write_text(json.dumps(manifest,indent=2)+"\n")
    with ProcessPoolExecutor(max_workers=workers) as pool:
        with (DOCS/f"furnishing-experiment-4-{stage}-evidence.jsonl").open("w") as evidence:
            for index,row in enumerate(pool.map(evaluate,cases),1):
                evidence.write(json.dumps(row,default=encode)+"\n")
                evidence.flush()
                print(f"{stage} {index}/{len(cases)} {cases[index-1].code} {row['timings']['observed_seconds']:.2f}s",flush=True)
    build_gallery(stage)


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage",choices=("space","size","all"),default="all")
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--gallery-only",action="store_true",help="rebuild the contact sheets from saved evidence")
    args=parser.parse_args()
    stages=("space","size") if args.stage=="all" else (args.stage,)
    for stage in stages:
        if args.gallery_only:
            build_gallery(stage)
        else:
            run(stage,args.workers)
    manifest={}
    for stage in ("space","size"):
        path=DOCS/f"furnishing-experiment-4-{stage}-cases.json"
        if path.exists():
            manifest.update(json.loads(path.read_text()))
    (DOCS/"furnishing-experiment-4-cases.json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__ == "__main__":
    main()
