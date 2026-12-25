"""Offline blind views rendered by the game's SDL terrain and furniture passes."""
from __future__ import annotations

import base64
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from random import Random
from typing import Any, cast

import numpy as np
from PIL import Image
import tcod
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from art_pack import BUNDLED, bundled_furniture, load_atlas
from cases import COHORT, HISTORICAL, STRESS, architecture, plan
from doors import install_doors
from engine import Engine
import entity_factories
from furnishing import FurnishedRoom, FurnishingFloor, Kind, RectSite, occupied_tiles
from furnishing.activities import ACTIVITIES
from furniture_art import furniture_frames, chair_direction, pose_key
from game_map import GameMap, MapViewport
from generation_seeds import GenerationSeeds, Stream
import graphics
from layout import MODES, unpack_room
from map_painter import paint_terrain
from maze.basemap import BaseMap, Position
from measure import DATA, ROOT, read
from procgen import style_rooms
from run import check_lock
from sdl_game import MapPresentation, SDLGame
from sdl_support import software_video

Row = dict[str, Any]
Key = tuple[int,int,int]
TILE = 32
FLOORS = ((6,1),(42,8),(109,3),(17,5),(53,1),(83,6),(131,4),(257,9))
TITLES = {
    "rooms": ("Furnished rooms", "Ordinary rooms across the tower, including a few independent redraws. Compare how the furniture and the open spaces work together."),
    "floors": ("Complete floors", "Compare entire stories with all rooms visible. Inspect a single layout to follow routes between doors and landings."),
    "stress": ("Architectural challenges", "Designed rooms with difficult shapes, demanding uses or intentionally awkward starting arrangements. These are stress cases."),
    "inventory": ("Fixed inventories", "Every layout in a case has the same possessions and group membership. Look at spacing, orientation and how one might use the room."),
}


def png(image: Image.Image) -> str:
    output = BytesIO()
    image.save(output, format="PNG", compress_level=5)
    return base64.b64encode(output.getvalue()).decode("ascii")


def legend() -> list[list[str]]:
    result = []
    for name in ("range:N","cupboard:N","worktable:2x3","chair:N","desk:N","bookcase:S3","single bed:N",
                 "double bed:N","bedside stand:N","bathtub:1x3","washstand:N","armchair:N","settee:S3","chest:1x2"):
        pose = BUNDLED.furniture_pose(name)
        image = Image.new("RGBA",(pose.width*TILE,pose.height*TILE))
        for i,frame in enumerate(pose.frames):
            atlas = load_atlas(frame.sheet)
            row,col = divmod(frame.cell,frame.sheet.columns)
            n = frame.sheet.cell_px
            piece = Image.fromarray(atlas[row*n:(row+1)*n,col*n:(col+1)*n])
            image.paste(piece.resize((TILE,TILE),Image.Resampling.NEAREST), (i%pose.width*TILE,i//pose.width*TILE))
        result.append([name.split(":")[0].capitalize(),png(image)])
    return result


@lru_cache(maxsize=64)
def records(seed: int, mode: str, stage: str = "primary", variant: int = 0) -> Row:
    suffix = f"-{variant}" if variant else ""
    if stage == "fixed" and mode == "A":
        stage = "primary"
    return cast(Row, read(DATA / f"{stage}-{seed}-{mode}{suffix}.json.gz")["floors"])


@lru_cache(maxsize=10)
def tower_for(seed: int) -> Any:
    return architecture(seed)


def room_pool() -> dict[Key, Row]:
    return {(seed,int(level),int(rid)):row for seed in COHORT
            for level,floor in records(seed,"A").items() for rid,row in floor["rooms"].items()}


def pick_rooms(pool: dict[Key,Row]) -> tuple[list[Key], list[Key], list[Key]]:
    """Use only architecture, H2 intent and control occupancy. No alternative outcomes."""
    rng = Random(52031)
    keys = sorted(pool)
    rng.shuffle(keys)
    chosen = list(HISTORICAL)
    # Anchor the range of intended uses by dominant activity.
    for i in range(len(ACTIVITIES)):
        choices = [k for k in keys if k not in chosen and pool[k]["metrics"]["count"] >= 2
                   and pool[k]["room"]["intent"][i] == max(pool[k]["room"]["intent"])]
        chosen.append(max(choices, key=lambda k:pool[k]["room"]["intent"][i]))
    # Area bands and control density quantiles. Include a genuinely empty
    # sample as well as chambers with only a single item.
    for lo,hi in ((1,22),(23,65),(66,110),(111,1000)):
        candidates = [k for k in keys if k not in chosen and lo<=pool[k]["metrics"]["area"]<=hi]
        candidates.sort(key=lambda k:pool[k]["metrics"]["occupied"]/pool[k]["metrics"]["area"])
        chosen.extend(candidates[int((len(candidates)-1)*q)] for q in (.15,.5,.9))
    # Repeated architecture, same H2, independent room seed.
    repeat = [k for k in chosen if k[0] in (42,109) and k[1] in (1,5,8)
              and pool[k]["metrics"]["count"]>=2][:4]
    if len(repeat)<4:
        repeat.extend(k for k in keys if k[0] in (42,109) and k[1] in (1,5,8)
                      and k not in repeat and pool[k]["metrics"]["count"]>=2 and len(repeat)<4)
    # Fixed-inventory review excludes the trivial empty control. Favor a
    # range of group types and multiple objects, without filtering failures.
    fixed = [k for k in chosen if pool[k]["metrics"]["count"]>=2]
    fixed.extend(k for k in keys if k not in fixed and pool[k]["metrics"]["count"]>=2 and len(fixed)<24)
    return chosen,repeat,fixed[:24]


@dataclass
class Scene:
    base: BaseMap
    floor: FurnishingFloor
    seed: int
    level: int
    rid: int | None
    rooms: dict[str,dict[int,FurnishedRoom]]
    reference: Row

    def bounds(self) -> MapViewport:
        if self.rid is None:
            return MapViewport(0,0,*self.base.shape)
        (x,y),(u,v) = self.floor.analysis.rooms[self.rid].bounds
        return MapViewport(max(0,x-1),max(0,y-1),min(self.base.shape[0],u+2),min(self.base.shape[1],v+2))


def ordinary(key: Key, stage: str = "primary", variant: int = 0) -> Scene:
    seed,level,rid = key
    base = tower_for(seed)
    floor, plans = plan(base,seed,level)
    rooms = {}
    for mode in MODES:
        rows = records(seed,mode,stage,variant)[str(level)]["rooms"]
        rooms[mode] = {int(r):unpack_room(row["room"]) for r,row in rows.items() if not rid or int(r)==rid}
        assert all(p.intended == plans[i] for i,p in rooms[mode].items())
    return Scene(base.levels[level-1],floor,seed,level,rid or None,rooms,
                 {"seed":seed,"level":level,"room":rid or None,"stage":stage,"variant":variant})


def stress_scene(i: int, matched: list[Row]) -> Scene:
    case = STRESS[i]
    base,floor = case.build()
    return Scene(base,floor,case.seed,1,1,{r["mode"]:{1:unpack_room(r["room"])} for r in matched},
                 {"stress":case.name,"index":i,"seed":case.seed,"stage":"stress"})


def hover(room: FurnishedRoom, tiles: frozenset[Position]) -> dict[Position,str]:
    seen = {}
    groups = {ident:a.kind.value for a in room.assemblies for ident in a.members}
    clear = tiles - {q for p in room.placements for q in occupied_tiles(p.site)}
    for item in room.placements:
        site = item.site
        w,h = (site.pose.width,site.pose.height) if isinstance(site,RectSite) else (1,1)
        front = chair_direction(item,room,clear) if item.offering.kind == Kind.CHAIR else "N"
        key = pose_key(item,front)
        assert key in bundled_furniture()
        label = f"{item.offering.kind.value.capitalize()} · {w}×{h}"
        if item.offering.id in groups:
            label += " · "+groups[item.offering.id]
        if item.offering.kind == Kind.CHAIR:
            label += " · faces "+dict(N="north",W="west",S="south",E="east")[front]
        for p in occupied_tiles(site):
            seen[p] = label
    return seen


class Compositor:
    def __init__(self) -> None:
        self.window = new_window(49*TILE,49*TILE,flags=tcod.lib.SDL_WINDOW_HIDDEN)
        self.renderer = new_renderer(self.window,driver="software",vsync=0)
        self.art = SDLGame(self.renderer,graphics.build_ui_tileset(),60,32,cell_px=TILE)
        self.engine = Engine(deepcopy(entity_factories.player),np.random.default_rng(0))

    def render(self, scene: Scene, rng: Random, prefix: str) -> tuple[Row,Row]:
        view = scene.bounds()
        layout = MapPresentation(view,0,0,TILE)
        w,h = view.width,view.height
        assert w<=49 and h<=49
        tiles = {r.id:r.tiles() for r in scene.base.rooms}
        styles = style_rooms(scene.base,GenerationSeeds(scene.seed).rng(Stream.DECORATION,floor=scene.level))
        self.art._terrain = paint_terrain(scene.base,styles)
        protected = scene.floor.approaches | scene.floor.landings
        def cell(p:Position) -> int:
            return (p[1]-view.top)*w+p[0]-view.left
        id_ = f"{prefix}5-{rng.getrandbits(24):06X}"
        order = list(MODES)
        rng.shuffle(order)
        views = []
        terrain = None
        for mode in order:
            rooms = scene.rooms[mode]
            game = GameMap(self.engine,scene.base,furnished_rooms=rooms)
            install_doors(game)
            game.visible.fill(False)
            for point in self.art._terrain:
                game.visible[point] = True
            self.art._furniture = furniture_frames(BUNDLED,rooms,tiles)
            assert self.art._furniture.keys()==game.furniture_at.keys()
            self.renderer.draw_color = (9,11,15,255)
            self.renderer.clear()
            self.art._draw_terrain(game,layout)
            background = self.renderer.read_pixels(rect=layout.rect,format="RGB")
            if terrain is None:
                terrain=background
            else:
                assert np.array_equal(terrain,background)
            self.art._draw_furniture(game,layout)
            pixels = self.renderer.read_pixels(rect=layout.rect,format="RGB")
            changed = np.any(pixels!=background,axis=2).reshape(h,TILE,w,TILE).any(axis=(1,3))
            info = {}
            for rid,room in rooms.items():
                info.update(hover(room,tiles[rid]))
            assert set(info)==set(game.furniture_at)
            assert all(view.contains(*p) and changed[p[1]-view.top,p[0]-view.left] for p in info)
            assert int(changed.sum())==len(info)
            assert not set(info) & protected
            clear = [cell(p) for p in sorted(scene.floor.walkable) if view.contains(*p) and game.walkable[p]]
            views.append({"png":png(Image.fromarray(pixels)), "clear":clear,
                          "info":{cell(p):text for p,text in info.items()}})
        return ({"id":id_,"w":w,"h":h,"views":views,
                 "protected":[cell(p) for p in sorted(protected) if view.contains(*p)]},
                {**scene.reference,"order":order,"crop":[view.left,view.top,w,h]})


def save_gallery(name: str, scenes: list[Scene], renderer: Compositor, legend_data: list[list[str]]) -> Row:
    rng = Random({"rooms":54913,"floors":65401,"stress":70848,"inventory":283617}[name])
    rng.shuffle(scenes)
    rendered = []
    mapping = {}
    for scene in scenes:
        card,details = renderer.render(scene,rng,{"rooms":"R","floors":"F","stress":"S","inventory":"I"}[name])
        assert card["id"] not in mapping
        mapping[card["id"]]=details
        rendered.append(card)
    title,intro=TITLES[name]
    template = (ROOT / "viewer.html").read_text()
    html = template.replace("@@TITLE@@",title).replace("@@INTRO@@",intro).replace(
        "@@DATA@@",json.dumps({"legend":legend_data,"cases":rendered},separators=(",",":")))
    (ROOT/f"blind-{name}.html").write_text(html)
    print(name,len(rendered),"matched cases",flush=True)
    return mapping


def main() -> None:
    check_lock()
    selected,repeat,fixed = pick_rooms(room_pool())
    stress = [stress_scene(i,m) for i,m in enumerate(read(DATA/"stress.json.gz"))]
    rooms = [ordinary(k) for k in selected] + [ordinary(k,"replication",1) for k in repeat]
    groups = {"rooms":rooms,"floors":[ordinary((s,l,0)) for s,l in FLOORS],"stress":stress,
              "inventory":[ordinary(k,"fixed") for k in fixed] + stress[-2:]}
    mapping = {}
    with software_video():
        renderer = Compositor()
        try:
            art = legend()
            for name,scenes in groups.items():
                mapping[name] = save_gallery(name,scenes,renderer,art)
        finally:
            renderer.art.release_textures()
    (ROOT/"reveal"/"mapping.json").write_text(json.dumps(mapping,indent=2))


if __name__ == "__main__":
    main()
