"""Self-contained maps for separate blind reviews and revealed inspection."""

from base64 import b64encode
from collections import defaultdict
from collections.abc import Mapping, Sequence
from hashlib import sha256
from html import escape
from io import BytesIO
from math import fsum
from pathlib import Path
from typing import Any

from numpy.random import Generator, default_rng
from PIL import Image, ImageDraw, ImageFont

from activity_lab.experiment import (
    ACTIVITIES, PRESENTATION_SEED, ROOM_SAMPLE, Architecture, ExperimentStream,
    architecture, json_bytes, restore_placement,
)
from activity_lab.observations import CAPACITY_FIELDS
from furnishing import Kind, Placement, Pose, RectSite
from furnishing.experimental import EXTRA_KINDS
from furnishing.geometry import BedPose
from floor_analysis import SIDES
from maze.basemap import Position, Tile
from tower_lab_view import BG, KIND_COLORS, SYMBOLS, TEXT, WALL

TILE_PIXELS = 28
FLOOR_COLOR = (32, 51, 68)
DOOR_COLOR = (132, 105, 75)
PASSAGE_COLOR = (62, 91, 108)
LANDING_COLOR = (76, 95, 118)
ACTIVITY_COLORS = ((231, 128, 82), (244, 204, 104), (112, 190, 220), (188, 147, 227))


def rgb_mix(a: tuple[int, int, int], b: tuple[int, int, int], fraction: float) -> tuple[int, int, int]:
    r, g, blue = (round(x+(y-x)*fraction) for x,y in zip(a,b))
    return r,g,blue


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


def map_image(geometry: Architecture, placements: Sequence[Placement], room_id: int | None = None,
              *, field: Mapping[int, float] | None = None, maximum: float = 1.,
              color: tuple[int, int, int] = (89, 224, 202), annotate: bool = False) -> Image.Image:
    """Render absolute tile scale; a room crop includes only its own openings and walls."""
    analysis = geometry.floor.analysis
    rooms = analysis.rooms if room_id is None else {room_id: analysis.rooms[room_id]}
    owners = {p: rid for rid, r in rooms.items() for p in r.tiles}
    openings = {o.position: o.kind for r in rooms.values() for o in r.openings}
    if room_id is None:
        visible = {(x,y) for x in range(geometry.base.shape[0]) for y in range(geometry.base.shape[1])
                   if geometry.base.tiles[x,y] is not Tile.VOID} | set(openings)
    else:
        adjacent = {(x+dx,y+dy) for x,y in owners for dx in (-1,0,1) for dy in (-1,0,1)}
        walls = {p for p in adjacent if 0 <= p[0] < geometry.base.shape[0] and 0 <= p[1] < geometry.base.shape[1]
                 and geometry.base.tiles[p] is Tile.WALL}
        visible = set(owners) | walls | set(openings)

    left, top = min(x for x,y in visible)-1, min(y for x,y in visible)-1
    right, bottom = max(x for x,y in visible)+1, max(y for x,y in visible)+1
    cell = TILE_PIXELS
    im = Image.new("RGB", ((right-left+1)*cell, (bottom-top+1)*cell), BG)
    draw = ImageDraw.Draw(im)
    regular, small, tiny = font(16), font(11), font(9)

    def rect(point: Position, width: int = 1, height: int = 1) -> tuple[int, int, int, int]:
        x,y = (point[0]-left)*cell, (point[1]-top)*cell
        return x,y,x+width*cell-1,y+height*cell-1

    def label(box: tuple[int,int,int,int], text: str, shade: tuple[int,int,int], face: ImageFont.FreeTypeFont | ImageFont.ImageFont) -> None:
        x,y,x2,y2 = box
        a,b,c,d = draw.textbbox((0,0),text,font=face)
        draw.text(((x+x2-c-a)/2,(y+y2-d-b)/2),text,fill=shade,font=face)

    for point in sorted(visible):
        box = rect(point)
        x,y,x2,y2 = box
        if point in openings:
            passage = openings[point] == "passage"
            draw.rectangle((x+1,y+1,x2-1,y2-1), fill=PASSAGE_COLOR if passage else DOOR_COLOR)
            label(box, "·" if passage else "+", TEXT, regular)
        elif point in owners:
            shade = FLOOR_COLOR
            if field is not None:
                intensity = field[owners[point]]
                shade = rgb_mix(FLOOR_COLOR,color,min(1.,intensity/maximum) if maximum else 0.)
            draw.rectangle((x+1,y+1,x2-1,y2-1),fill=shade)
        else:
            draw.rectangle((x+1,y+1,x2-1,y2-1),fill=WALL)
    for landing, symbol in ((analysis.arrival,"A"),(analysis.destination,"U")):
        if landing is not None and landing in owners:
            x,y,x2,y2 = rect(landing)
            draw.rectangle((x+3,y+3,x2-3,y2-3),fill=LANDING_COLOR)
            label((x,y,x2,y2),symbol,TEXT,regular)

    for p in placements:
        if p.site.room_id not in rooms:
            continue
        site = p.site
        pose = site.pose if isinstance(site,RectSite) else Pose()
        x,y,x2,y2 = rect(site.position,pose.width,pose.height)
        shade = KIND_COLORS[p.offering.kind]
        body = x+3,y+3,x2-3,y2-3
        draw.rectangle(body,fill=BG,outline=shade,width=2)
        symbol = SYMBOLS[p.offering.kind]
        if pose.width * pose.height > 1:
            dimensions = f"{pose.width}×{pose.height}"
            if pose.width >= 3:
                label(body,f"{symbol} {dimensions}",shade,small)
            elif pose.height >= 2:
                label((x,y,x2,y2-cell//2),symbol,shade,regular)
                label((x,y+cell//2,x2,y2),dimensions,shade,tiny)
            else:
                label(body,symbol,shade,regular)
        else:
            label(body,symbol,shade,regular)

        # A clear edge indicates the working/front face, matching Tower Lab's notation.
        normal = None
        if isinstance(pose,BedPose):
            normal = next((dx,dy) for side,dx,dy in SIDES if side == pose.back)
        elif pose.back:
            normal = next((-dx,-dy) for side,dx,dy in SIDES if side == pose.back)
        elif p.offering.kind in (Kind.DESK,Kind.CUPBOARD,Kind.RANGE,Kind.WASHSTAND,Kind.ARMCHAIR,Kind.BEDSIDE_STAND):
            normal = (site.working_face[0]-site.position[0],site.working_face[1]-site.position[1])
        if normal:
            if normal == (0,-1):
                edge = (x+5,y+5,x2-5,y+5)
            elif normal == (0,1):
                edge = (x+5,y2-5,x2-5,y2-5)
            elif normal == (-1,0):
                edge = (x+5,y+5,x+5,y2-5)
            else:
                edge = (x2-5,y+5,x2-5,y2-5)
            draw.line(edge,fill=TEXT,width=5 if isinstance(pose,BedPose) else 3)

    if annotate:
        for rid, room in rooms.items():
            point = min(room.tiles, key=lambda p: (p[1],p[0]))
            x,y,_,_ = rect(point)
            title = str(rid)
            if field is not None:
                title += f" · {field[rid]:.2f}"
            bounds = draw.textbbox((0,0),title,font=tiny)
            draw.rectangle((x+2,y+2,x+5+bounds[2],y+4+bounds[3]),fill=BG)
            draw.text((x+3,y+2),title,font=tiny,fill=TEXT)
    return im


def image_url(image: Image.Image) -> str:
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + b64encode(buffer.getvalue()).decode("ascii")


def map_tag(image: Image.Image, label: str) -> str:
    return f'<img class="map" src="{image_url(image)}" width="{image.width}" height="{image.height}" alt="{escape(label)}">'


CSS = """
:root{color-scheme:dark;font-family:system-ui,sans-serif;color:#e6edf7;background:#111720}
body{max-width:1280px;margin:0 auto;padding:20px;line-height:1.5}
h1,h2,h3{line-height:1.2;margin:0 0 12px} h1{font-size:30px} h2{font-size:24px} h3{font-size:18px}
p{max-width:92ch;margin:8px 0 16px;color:#d7e0ed}
header{padding:16px 0 20px;border-bottom:1px solid #354657;margin-bottom:20px}
.guide{background:#192330;border:1px solid #354657;border-radius:9px;padding:16px;margin:16px 0}
.legend{display:flex;flex-wrap:wrap;gap:10px 18px;font-size:14px;margin:10px 0}
.legend span{white-space:nowrap}.swatch{display:inline-block;width:15px;height:15px;border:1px solid currentColor;
text-align:center;line-height:15px;font-size:11px;vertical-align:middle;margin-right:5px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(350px,100%),1fr));gap:14px}
.card{background:#192330;border:1px solid #354657;border-radius:8px;padding:12px;min-width:0;margin:0 0 12px}
.card h3{font-variant-numeric:tabular-nums;color:#e6edf7}
.scroll{overflow:auto;background:#111720;border-radius:5px;padding:5px;min-height:100px}
img.map{display:block;max-width:none;height:auto}.full-card{margin-bottom:22px}
.toolbar{position:sticky;top:0;background:#192330;padding:10px 14px;border:1px solid #354657;border-radius:6px;z-index:1;display:flex;gap:16px;align-items:center;margin:16px 0}
input,select,button{font:inherit}input[type=range]{width:160px;accent-color:#59e0ca}
table{border-collapse:collapse;width:100%;font-size:14px;margin:12px 0 22px;font-variant-numeric:tabular-nums}
td,th{border-bottom:1px solid #354657;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#243243} .table-scroll{overflow:auto} a{color:#59e0ca} code{overflow-wrap:anywhere;color:#ffc468}
details{border:1px solid #354657;border-radius:6px;padding:10px;margin:12px 0}
summary{cursor:pointer;color:#59e0ca} .muted{color:#9baebc}
"""
ZOOM = """<div class="toolbar"><label for="zoom">Map zoom</label><input id="zoom" type="range" min="50" max="200" step="25" value="100"><output id="zoom-value">100%</output><span class="muted">Scroll within a map to inspect its edges.</span></div>"""
SCRIPT = """<script>
const zoom=document.getElementById('zoom');
function resizeMaps(){const factor=Number(zoom.value)/100;document.getElementById('zoom-value').textContent=zoom.value+'%';
document.querySelectorAll('img.map').forEach(im=>{im.style.width=Math.round(Number(im.getAttribute('width'))*factor)+'px';});}
zoom.addEventListener('input',resizeMaps);
</script>"""


def legend(expanded: bool = False) -> str:
    parts = []
    for kind in Kind:
        if kind in EXTRA_KINDS and not expanded:
            continue
        color = '#%02x%02x%02x' % KIND_COLORS[kind]
        parts.append(f'<span><b class="swatch" style="color:{color}">{SYMBOLS[kind]}</b>{escape(kind.value.title())}</span>')
    parts.extend(('<span>+ door</span>','<span>· passage</span>','<span>A arrival</span>','<span>U upward stair</span>',
                  '<span>White edge · working face or shelf front</span>'))
    if expanded:
        parts.append("<span>Thick white bed edge · head</span>")
    return '<div class="legend">' + ''.join(parts) + '</div>'


def page(title: str, intro: str, body: str, *, expanded: bool = False) -> str:
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{escape(title)}</title><style>{CSS}</style></head>'
            f'<body><header><h1>{escape(title)}</h1>{intro}</header>{legend(expanded)}{ZOOM}{body}{SCRIPT}</body></html>\n')


def rng_for(substream: int) -> Generator:
    return default_rng([int(ExperimentStream.PRESENTATION), PRESENTATION_SEED, substream])


def aliases(prefix: str, count: int, rng: Generator) -> list[str]:
    ids = rng.choice(16**6, count, replace=False)
    return [f"{prefix}-{int(value):06X}" for value in ids]


def presentation_order(records: Mapping[str, Any]) -> dict[str, Any]:
    room_rng, floor_rng = rng_for(1), rng_for(2)
    groups = []
    for seed, level, rid in ROOM_SAMPLE:
        cases = [key for key, value in sorted(records.items())
                 if (value["case"]["tower_seed"],value["case"]["floor"]) == (seed,level)]
        groups.append([(key,rid) for key in cases])
    # Rejection sampling avoids consecutively presenting the same architectural room.
    all_rooms = [(group, key, rid) for group, members in enumerate(groups) for key,rid in members]
    room_order = []
    for _ in range(10000):
        ordered = [all_rooms[int(i)] for i in room_rng.permutation(len(all_rooms))]
        if all(a[0]!=b[0] for a,b in zip(ordered,ordered[1:])):
            room_order = ordered
            break
    if not room_order:
        raise RuntimeError("Could not shuffle room sample without consecutive matched geometry.")
    room_ids = aliases("R",len(room_order),room_rng)
    rooms = [{"id": alias,"case": key,"room": rid} for alias,(_,key,rid) in zip(room_ids,room_order)]

    floor_groups: dict[tuple[int,int], list[str]] = defaultdict(list)
    for key, record in sorted(records.items()):
        floor_groups[record["case"]["tower_seed"],record["case"]["floor"]].append(key)
    group_keys = sorted(floor_groups)
    floor_ids = iter(aliases("F",len(records),floor_rng))
    floors = []
    for group_number, index in enumerate(floor_rng.permutation(len(group_keys)),1):
        keys = floor_groups[group_keys[int(index)]]
        for i in floor_rng.permutation(len(keys)):
            floors.append({"id":next(floor_ids),"group":group_number,"case":keys[int(i)]})
    return {"presentation_seed": PRESENTATION_SEED, "rooms": rooms, "floors": floors}


def placements_for(record: Mapping[str, Any], room: int | None = None) -> tuple[Placement, ...]:
    return tuple(restore_placement(p) for rid, data in record["rooms"].items()
                 if room is None or int(rid)==room for p in data["placements"])


def physical_signature(placements: Sequence[Placement]) -> str:
    """Ignore identity/acquisition order for physically identical map comparisons."""
    records = []
    for p in placements:
        site = p.site
        pose = site.pose if isinstance(site,RectSite) else Pose()
        # Single-tile work surfaces have a visible working edge; the orientation
        # of a flexible table or shelf is already expressed by its pose.
        face = site.working_face if p.offering.kind in (Kind.RANGE,Kind.CUPBOARD,Kind.DESK) else None
        records.append((p.offering.kind.value,site.position,pose.width,pose.height,pose.back,face))
    return sha256(json_bytes(sorted(records))).hexdigest()


def architecture_for(record: Mapping[str, Any], geometries: Mapping[tuple[int,int],Architecture]) -> Architecture:
    return geometries[record["case"]["tower_seed"],record["case"]["floor"]]


def blind_rooms(records: Mapping[str, Any], mapping: Mapping[str, Any],
                geometries: Mapping[tuple[int,int],Architecture]) -> str:
    cards = []
    for item in mapping["rooms"]:
        record, rid = records[item["case"]], item["room"]
        image = map_image(architecture_for(record,geometries),placements_for(record,rid),rid)
        cards.append(f'<article class="card"><h3>{item["id"]}</h3><div class="scroll">{map_tag(image,item["id"])}</div></article>')
    intro = """<p>Review 1 of 2. Inspect each room as a possible part of a real household. Every map uses the same tile scale, including small and empty spaces. Record free-form observations by anonymous ID before opening the complete-floor review.</p>
<section class="guide"><h2>Review prompts</h2><ol>
<li>What do you think happens here?</li><li>Does the room suggest a particular occupant or use?</li>
<li>Does it feel specialized, multifunctional, incidental or empty?</li>
<li>Is anything surprising? Can you tell a plausible story about it?</li>
<li>Is anything actively incoherent or physically troublesome?</li></ol>
<p>Describe coherence, character and surprise in your own words. Preserve ambiguous or uncertain impressions. Proceed to the full-floor review only after recording these observations.</p></section>"""
    return page("Blind review 1 · Individual rooms",intro,'<div class="grid">'+''.join(cards)+'</div>')


def blind_floors(records: Mapping[str, Any], mapping: Mapping[str, Any],
                 geometries: Mapping[tuple[int,int],Architecture]) -> str:
    sections = []
    previous = None
    for item in mapping["floors"]:
        if item["group"] != previous:
            sections.append(f'<h2>Architecture {item["group"]}</h2>')
            previous = item["group"]
        record = records[item["case"]]
        image = map_image(architecture_for(record,geometries),placements_for(record))
        sections.append(f'<article class="card full-card"><h3>{item["id"]}</h3><div class="scroll">{map_tag(image,item["id"])}</div></article>')
    intro = """<p>Review 2 of 2. Complete the individual-room review first. Each group contains a shared architectural plan furnished in several ways. Inspect the arrangements independently, then compare preferences within each group.</p>
<section class="guide"><h2>Review prompts</h2><ol>
<li>Where is the social center of this floor?</li><li>Which spaces seem public, private, domestic or utilitarian?</li>
<li>Which rooms appear to belong together?</li><li>What ordinary journeys might inhabitants make?</li>
<li>Whose activities would those journeys interrupt?</li><li>Does the sequence of rooms make social sense?</li>
<li>What surprising or eccentric arrangements suggest a story?</li><li>What opportunities could a burglar exploit?</li>
<li>Which arrangements would you most like to explore in the game?</li></ol>
<p>Record your impressions and comparative preferences by anonymous ID. Consider household coherence independently of the charm of individual rooms. Open the separate reveal only after completing both reviews.</p></section>"""
    return page("Blind review 2 · Complete floors",intro,''.join(sections))


def geometry_cache(records: Mapping[str, Any]) -> dict[tuple[int,int],Architecture]:
    keys = {(record["case"]["tower_seed"],record["case"]["floor"]) for record in records.values()}
    return {key:architecture(*key) for key in sorted(keys)}


def write_blind_assets(root: Path, data: Mapping[str, Any]) -> dict[str, Any]:
    records = data["cases"]
    mapping = presentation_order(records)
    geometries = geometry_cache(records)
    (root/"blind-rooms.html").write_text(blind_rooms(records,mapping,geometries))
    (root/"blind-floors.html").write_text(blind_floors(records,mapping,geometries))
    (root/"reveal"/"mapping.json").write_bytes(json_bytes(mapping)+b"\n")
    return mapping
