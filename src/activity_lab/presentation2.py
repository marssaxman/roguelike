"""Blind gallery and revealed interactive inspection for the expanded experiment."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from html import escape
from pathlib import Path
from typing import Any
import json

from numpy.random import default_rng

from activity_lab.experiment import Architecture, ExperimentStream, architecture, json_bytes
from activity_lab.experiment2 import ALLOCATION_SEEDS, PRESENTATION_SEED, REVIEW_FLOORS, ROOM_SAMPLE, restore_item
from activity_lab.presentation import TILE_PIXELS, aliases, map_image, map_tag, page
from activity_lab.reveal import fmt, table
from activity_lab.vocabulary import ALL_ACTIVITIES, CAPACITY_FIELDS
from furnishing import Placement, occupied_tiles
from maze.basemap import Tile

COLORS = ((231,128,82),(244,204,104),(112,190,220),(188,147,227),
          (234,146,179),(111,222,216),(210,163,224),(200,166,107))


def geometry_cache2(records: Mapping[str,Any]) -> dict[tuple[int,int],Architecture]:
    return {key:architecture(*key) for key in sorted({(r["case"]["tower_seed"],r["case"]["floor"]) for r in records.values()})}


def geometry_for(record: Mapping[str,Any], geometries: Mapping[tuple[int,int],Architecture]) -> Architecture:
    c = record["case"]
    return geometries[c["tower_seed"],c["floor"]]


def placements(record: Mapping[str,Any], room: int | None = None) -> tuple[Placement,...]:
    return tuple(restore_item(p) for rid,r in record["rooms"].items() if room is None or int(rid)==room for p in r["placements"])


def review_mapping(records: Mapping[str,Any]) -> dict[str,Any]:
    room_rng = default_rng([int(ExperimentStream.PRESENTATION),PRESENTATION_SEED,1])
    floor_rng = default_rng([int(ExperimentStream.PRESENTATION),PRESENTATION_SEED,2])
    first = {k:r for k,r in records.items() if r["case"]["allocation_seed"]==ALLOCATION_SEEDS[0] and not r["case"]["furnishing_variant"]}
    groups = []
    for seed,level,rid in ROOM_SAMPLE:
        group = [(key,rid) for key,r in sorted(first.items()) if (r["case"]["tower_seed"],r["case"]["floor"])==(seed,level)]
        assert len(group)==10
        groups.append(group)
    # Independent shuffle within each identity, then randomized interleaving.
    queues = [[g[int(i)] for i in room_rng.permutation(len(g))] for g in groups]
    ordered = []
    previous = -1
    for _ in range(10):
        order = list(map(int,room_rng.permutation(len(groups))))
        if order[0]==previous:
            order[0],order[1] = order[1],order[0]
        for index in order:
            ordered.append(queues[index].pop())
        previous = order[-1]
    rooms = [{"id":alias,"case":key,"room":rid} for alias,(key,rid) in zip(aliases("R2",len(ordered),room_rng),ordered)]
    floor_ids = iter(aliases("F2",len(REVIEW_FLOORS)*10,floor_rng))
    floors = []
    for group_no,i in enumerate(floor_rng.permutation(len(REVIEW_FLOORS)),1):
        geom = REVIEW_FLOORS[int(i)]
        keys = [k for k,r in sorted(first.items()) if (r["case"]["tower_seed"],r["case"]["floor"])==geom]
        assert len(keys)==10
        for index in floor_rng.permutation(len(keys)):
            floors.append({"id":next(floor_ids),"case":keys[int(index)],"group":group_no})
    return {"presentation_seed":PRESENTATION_SEED,"rooms":rooms,"floors":floors}


def blind_rooms(records: Mapping[str,Any], mapping: Mapping[str,Any], geometries: Mapping[tuple[int,int],Architecture]) -> str:
    cards = []
    for item in mapping["rooms"]:
        r = records[item["case"]]
        image = map_image(geometry_for(r,geometries),placements(r,item["room"]),item["room"])
        cards.append(f'<article class="card"><h3>{item["id"]}</h3><div class="scroll">{map_tag(image,item["id"])}</div></article>')
    intro = """<p>Review 1 of 2. Each map uses the same tile scale. Inspect individual rooms, recording impressions by anonymous ID before opening the floor review.</p>
<section class="guide"><h2>Review prompts</h2><ol>
<li>What happens here? Who might use this room?</li>
<li>Does it suggest specialization, mixed use, incidental use or vacancy?</li>
<li>Can you tell a coherent story about the combination of furnishings?</li>
<li>Does it suggest a particular inhabitant or social relationship?</li>
<li>Is it physically comfortable, crowded, awkward or implausible?</li>
<li>Are there surprising or delightful combinations?</li>
<li>Does it feel distinct from other rooms you have seen?</li></ol>
<p>Record free-form impressions, preserving uncertainty. Complete these observations before proceeding to the complete-floor review.</p></section>"""
    return page("Experiment 2 · Blind individual rooms",intro,'<div class="grid">'+''.join(cards)+'</div>',expanded=True)


def blind_floors(records: Mapping[str,Any], mapping: Mapping[str,Any], geometries: Mapping[tuple[int,int],Architecture]) -> str:
    sections = []
    previous = None
    for item in mapping["floors"]:
        if item["group"]!=previous:
            previous = item["group"]
            sections.append(f'<h2>Architecture {previous}</h2>')
        r = records[item["case"]]
        image = map_image(geometry_for(r,geometries),placements(r))
        sections.append(f'<article class="card full-card"><h3>{item["id"]}</h3><div class="scroll">{map_tag(image,item["id"])}</div></article>')
    intro = """<p>Review 2 of 2. Complete the individual-room review first. Compare different furnished realizations of each shared architectural plan. Record observations and comparative preferences by anonymous ID. Use zoom and scroll to examine both the whole arrangement and individual rooms.</p>
<section class="guide"><h2>Review prompts</h2><ol>
<li>Where is the social center? Which spaces seem public, private, domestic or utilitarian?</li>
<li>Which rooms appear to belong together?</li>
<li>What ordinary journeys might inhabitants make, and whose activities would they interrupt?</li>
<li>Are there places where occupants would reasonably object to people passing through?</li>
<li>Does the sequence of spaces make social sense?</li>
<li>Does the floor have a recognizable identity? What sort of household might live or work here?</li>
<li>Does it feel repetitive within itself? How does it differ from the other realizations of the same architecture?</li>
<li>What opportunities for stealth, deception or mischief might it offer?</li>
<li>Which arrangements would you most enjoy exploring in the game?</li></ol>
<p>Record your comparative preferences within each architectural group before opening the separate reveal.</p></section>"""
    return page("Experiment 2 · Blind complete floors",intro,''.join(sections),expanded=True)


def render_blind(root: Path, records: Mapping[str,Any]) -> dict[str,Any]:
    mapping = review_mapping(records)
    geoms = geometry_cache2(records)
    (root/"blind-rooms.html").write_text(blind_rooms(records,mapping,geoms))
    (root/"blind-floors.html").write_text(blind_floors(records,mapping,geoms))
    (root/"reveal"/"mapping.json").write_bytes(json_bytes(mapping)+b"\n")
    return mapping


def room_table(record: Mapping[str,Any], geom: Architecture, centrality: Mapping[int,float],
               aliases_by_room: Mapping[int,str]) -> str:
    rows = []
    for rid,room in sorted(geom.floor.analysis.rooms.items()):
        saved = record["rooms"][str(rid)]
        roles = ["degree "+str(room.degree)]
        if room.on_shortest_route:
            roles.append("through route")
        if room.cuts_journey:
            roles.append("mandatory")
        if room.degree==1:
            roles.append("dead end")
        rows.append([rid,aliases_by_room.get(rid,"—"),len(room.tiles),", ".join(roles),room.from_arrival,centrality[rid],
                     saved["room_seed"]," / ".join(repr(v) for v in saved["intended"]),
                     " / ".join(fmt(v) for v in saved["realized"]["scores"]),
                     " / ".join(str(saved["realized"][f]) for f in CAPACITY_FIELDS),saved["occupied"]])
    return table(["Room","Blind room ID","Area","Architecture","Depth","Betweenness","Room seed",
                  "Intended (activity order)","Realized scores (eight)","Usable capacities (eight)","Occupied tiles"],rows)


def layer_view(record: Mapping[str,Any], geometry: Architecture, centrality: Mapping[int,float],
               maximum: float) -> str:
    """One base PNG per case; draw disclosure-only fields over its exact tile coordinates."""
    physical = placements(record)
    image = map_image(geometry,physical,annotate=True)
    visible = {(x,y) for x in range(geometry.base.shape[0]) for y in range(geometry.base.shape[1])
               if geometry.base.tiles[x,y] is not Tile.VOID} | {
                   o.position for r in geometry.floor.analysis.rooms.values() for o in r.openings}
    left,top = min(x for x,y in visible)-1,min(y for x,y in visible)-1
    occupied = {tile for p in physical for tile in occupied_tiles(p.site)}
    room_data = []
    for rid,r in sorted(geometry.floor.analysis.rooms.items()):
        saved = record["rooms"][str(rid)]
        tiles = [[x-left,y-top] for x,y in sorted(r.tiles-occupied-geometry.floor.landings)]
        point = min(r.tiles,key=lambda p:(p[1],p[0]))
        room_data.append({"id":rid,"tiles":tiles,"label":[point[0]-left,point[1]-top],
                          "intended":saved["intended"]+[0.]*(8-len(saved["intended"])),
                          "realized":saved["realized"]["scores"],"exposure":centrality[rid]})
    data = json.dumps({"rooms":room_data,"tile":TILE_PIXELS,"maximum":maximum,"colors":COLORS},separators=(",",":"))
    options = ['<option value="layout">Physical plan</option>']
    for i,a in enumerate(ALL_ACTIVITIES):
        options.append(f'<option value="intended-{i}">Intended {a} (0–{maximum:.3g})</option>')
        options.append(f'<option value="realized-{i}">Realized {a} (0–1)</option>')
    options.append('<option value="exposure-0">Room graph betweenness (0–1)</option>')
    return (f'<div class="layer-view"><label>Inspect layer <select>{"".join(options)}</select></label>'
            f'<div class="scroll">{map_tag(image,"Revealed physical floor plan")}<canvas class="map" hidden '
            f'width="{image.width}" height="{image.height}"></canvas></div>'
            f'<script type="application/json">{data}</script></div>')


LAYER_SCRIPT = """<script>
function resizeLayers(){const zoom=Number(document.getElementById('zoom').value)/100;
document.querySelectorAll('canvas.map').forEach(c=>c.style.width=Math.round(c.width*zoom)+'px');}
document.getElementById('zoom').addEventListener('input',resizeLayers);
document.querySelectorAll('.layer-view').forEach(view=>{
 const select=view.querySelector('select'),img=view.querySelector('img'),canvas=view.querySelector('canvas');
 const data=JSON.parse(view.querySelector('script[type="application/json"]').textContent);
 select.addEventListener('change',()=>{
 if(select.value==='layout'){img.hidden=false;canvas.hidden=true;return;}
 const [mode,indexText]=select.value.split('-'), index=Number(indexText), ctx=canvas.getContext('2d');
 ctx.drawImage(img,0,0);const size=data.tile, max=mode==='intended'?data.maximum:1;
 const color=mode==='exposure'?[89,224,202]:data.colors[index];
 for(const room of data.rooms){
  const v=mode==='exposure'?room.exposure:room[mode][index],alpha=max?Math.min(1,v/max)*.8:0;
  ctx.fillStyle='rgba('+color.join(',')+','+alpha+')';
  for(const [x,y] of room.tiles) ctx.fillRect(x*size+1,y*size+1,size-2,size-2);
  const label=room.id+' · '+v.toFixed(2),x=room.label[0]*size+2,y=room.label[1]*size+2;
  ctx.font='10px sans-serif';ctx.fillStyle='#111720';ctx.fillRect(x,y,ctx.measureText(label).width+4,15);
  ctx.fillStyle='#e6edf7';ctx.fillText(label,x+2,y+11);
 }
 img.hidden=true;canvas.hidden=false;resizeLayers();
 });
});
</script>"""
