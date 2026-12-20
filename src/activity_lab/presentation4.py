"""Self-contained blind graphical review and reference sheet."""
from collections.abc import Mapping
from html import escape
from pathlib import Path
from typing import Any

from numpy.random import default_rng

from activity_lab.experiment import ExperimentStream, json_bytes
from activity_lab.experiment2 import ARCHITECTURES, ALLOCATION_SEEDS
from activity_lab.experiment4 import ROOMS, PRESENTATION_SEED
from activity_lab.graphics4 import map_svg, reference_items, reference_svg, opening, stair, svg_start
from activity_lab.presentation import aliases, map_image, map_tag
from activity_lab.presentation2 import geometry_cache2, geometry_for, placements
from furnishing import Kind, RectSite, Pose

CSS = '''
:root{color-scheme:light;--paper:#f7f5ed;--ink:#293b3c;--line:#c6cec7;--muted:#536465;--accent:#365e5e}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,sans-serif}header,main{max-width:1500px;margin:auto;padding:24px}h1{font-size:2.1rem;margin:0 0 8px}h2{font-size:1.35rem}p{max-width:100ch}a{color:#285a5c}button,select,input{font:inherit}button,select{border:1px solid #aebdb7;background:#fffdf7;border-radius:6px;padding:7px 12px;color:var(--ink)}button:hover{background:#e4eee6}button:focus-visible,select:focus-visible{outline:3px solid #739f9a;outline-offset:2px}button:disabled{opacity:.4}details{padding:10px 16px;background:#f0eee4;border:1px solid var(--line);border-radius:8px;margin:12px 0}summary{cursor:pointer;font-weight:650}.legend{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;padding:10px 0}.legend-item{display:flex;align-items:center;gap:8px}.legend-item svg{width:75px;height:75px;max-width:75px}.workspace{display:grid;grid-template-columns:minmax(180px,235px) minmax(0,1fr);gap:15px}.sidebar{height:72vh;min-height:450px;overflow:auto;padding:10px;background:#f0eee4;border:1px solid var(--line);border-radius:8px}.sidebar h3{margin:14px 0 5px;font-size:.95rem;color:var(--muted)}.sidebar button{display:block;width:100%;text-align:left;margin:4px 0}.sidebar button.active{background:#375f5d;color:#fff;border-color:#375f5d}.viewer{min-width:0}.toolbar{display:flex;flex-wrap:wrap;gap:7px;align-items:center;margin-bottom:8px}.toolbar label{display:flex;align-items:center;gap:5px}.toolbar input[type=range]{width:105px}.viewport{height:68vh;min-height:360px;overflow:auto;background:#e9e6da;border:1px solid var(--line);border-radius:8px;cursor:grab;touch-action:pan-x pan-y}.viewport.dragging{cursor:grabbing;user-select:none}.plan{display:block;max-width:none;flex:none}.tile-grid{display:none}.show-grid .tile-grid{display:block}.card{width:max-content;min-width:100%;min-height:100%;padding:8px}.card svg,.card img{display:block;margin:0 auto;max-width:none}.card img[hidden],.card svg[hidden],[hidden]{display:none!important}.meta{font-variant-numeric:tabular-nums;color:var(--muted);font-weight:650}.reference-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}.reference-card{background:#fffdf7;border:1px solid var(--line);border-radius:8px;padding:8px;overflow:auto}.reference-card svg{margin:auto}.reference-card p{font-size:.9em;margin:0;text-align:center}.table-scroll{overflow:auto;margin:12px 0}table{border-collapse:collapse;font-size:.83rem;background:#fffdf8;width:max-content;min-width:100%}th,td{padding:6px 10px;border:1px solid #c9d0c9;text-align:left}th{background:#dce6de;position:sticky;top:0}tr:nth-child(even){background:#f3f0e7}.reveal-card{border:1px solid var(--line);padding:12px;margin:12px 0;border-radius:8px}.reveal-card .scroll{overflow:auto;max-height:75vh;background:#ece9dd}.reveal-card .scroll svg{display:block}.reveal-card label{display:block;margin:8px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}@media(max-width:700px){header,main{padding:12px}.workspace{grid-template-columns:1fr}.sidebar{height:auto;max-height:160px;min-height:0}.sidebar button{display:inline-block;width:auto}.viewport{min-height:340px}}
'''
SCRIPT = '''<script>
(()=>{const cards=[...document.querySelectorAll('.card')], buttons=[...document.querySelectorAll('.case-button')],viewport=document.getElementById('viewport');if(!cards.length)return;let current=0,zoom=1,diagnostic=false;
const range=document.getElementById('zoom'),readout=document.getElementById('zoom-value');
function resize(){let c=cards[current],svg=c.querySelector('svg.plan'),img=c.querySelector('img.map'),w=Number(svg.getAttribute('width')),h=Number(svg.getAttribute('height'));svg.style.width=img.style.width=(w*zoom)+'px';svg.style.height=img.style.height=(h*zoom)+'px';svg.toggleAttribute('hidden',diagnostic);img.hidden=!diagnostic;range.value=Math.round(zoom*100);readout.textContent=Math.round(zoom*100)+'%';}
function show(i){if(i<0||i>=cards.length)return;let same=cards[i].dataset.group===cards[current].dataset.group,oldX=viewport.scrollLeft,oldY=viewport.scrollTop;cards[current].hidden=true;buttons[current].classList.remove('active');current=i;cards[current].hidden=false;buttons[current].classList.add('active');buttons[current].scrollIntoView({block:'nearest'});document.getElementById('case-label').textContent=buttons[current].textContent+' · '+(i+1)+' / '+cards.length;document.getElementById('prev').disabled=i===0;document.getElementById('next').disabled=i===cards.length-1;resize();viewport.scrollLeft=same?oldX:0;viewport.scrollTop=same?oldY:0;}
function fit(){let svg=cards[current].querySelector('svg.plan');zoom=Math.max(.1,Math.min(1,(viewport.clientWidth-20)/Number(svg.getAttribute('width')),(viewport.clientHeight-20)/Number(svg.getAttribute('height'))));resize();viewport.scrollLeft=viewport.scrollTop=0;}
buttons.forEach((b,i)=>b.onclick=()=>show(i));document.getElementById('prev').onclick=()=>show(current-1);document.getElementById('next').onclick=()=>show(current+1);range.oninput=()=>{zoom=Number(range.value)/100;resize()};document.getElementById('fit').onclick=fit;document.getElementById('reset').onclick=()=>{zoom=1;resize();viewport.scrollLeft=viewport.scrollTop=0};document.getElementById('diagnostic').onchange=e=>{diagnostic=e.target.checked;resize()};document.getElementById('grid').onchange=e=>viewport.classList.toggle('show-grid',e.target.checked);document.addEventListener('keydown',e=>{if(['INPUT','SELECT','BUTTON','TEXTAREA'].includes(document.activeElement.tagName))return;if(e.key==='ArrowLeft')show(current-1);else if(e.key==='ArrowRight')show(current+1);});let drag=null;viewport.addEventListener('pointerdown',e=>{if(e.button!==0||e.pointerType==='touch')return;drag=[e.clientX,e.clientY,viewport.scrollLeft,viewport.scrollTop];viewport.classList.add('dragging');viewport.setPointerCapture(e.pointerId)});viewport.addEventListener('pointermove',e=>{if(!drag)return;viewport.scrollLeft=drag[2]+drag[0]-e.clientX;viewport.scrollTop=drag[3]+drag[1]-e.clientY});function end(){drag=null;viewport.classList.remove('dragging')}viewport.addEventListener('pointerup',end);viewport.addEventListener('pointercancel',end);show(0);if(cards[0].dataset.group!=='rooms')fit();})();
</script>'''


def page(title: str,intro: str,body: str,script: str='') -> str:
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title><style>{CSS}</style></head><body><header><h1>{escape(title)}</h1>{intro}</header><main>{body}</main>{script}</body></html>\n'


def legend() -> str:
    body=[]
    for kind in Kind:
        item=reference_items(kind)[0]
        body.append(f'<div class="legend-item">{reference_svg(item)}<span>{escape(kind.value.title())}</span></div>')
    for label,svg in (('Door',opening(1,1,'north','door')),('Open passage',opening(1,1,'north','passage')),('Arrival',stair(1,1,False)),('Upward stair',stair(1,1,True))):
        body.append(f'<div class="legend-item">{svg_start(3,3,label)}{svg}</svg><span>{label}</span></div>')
    return '<details><summary>Graphical furniture and architecture legend</summary><div class="legend">'+''.join(body)+'</div><p>Furniture occupies the entire shaded rectangular footprint. Chair backs and door leaves use a consistent illustrative convention where direction is unspecified. Arrival is A and upward stairs U. Use the diagnostic toggle for the original symbols.</p></details>'


def reference_sheet() -> str:
    body=legend()
    for kind in Kind:
        body+=f'<h2>{escape(kind.value.title())}</h2><div class="reference-grid">'
        for item in reference_items(kind):
            pose=item.site.pose if isinstance(item.site,RectSite) else Pose()
            body+=f'<article class="reference-card">{reference_svg(item)}<p>{pose.width}×{pose.height} tiles</p></article>'
        body+='</div>'
    return page('Graphical furniture reference','<p>Safe to consult during blind review. All existing physical kinds, minimum and maximum sizes, and available orientations. These are isolated schematic examples, independent of generated floors.</p>',body)


def mapping_for(records: Mapping[str,Any]) -> dict[str,Any]:
    rng=default_rng([int(ExperimentStream.PRESENTATION),PRESENTATION_SEED,1])
    first={k:r for k,r in records.items() if r['case']['allocation_seed']==ALLOCATION_SEEDS[0]}
    groups=[[(key,rid) for key,r in sorted(first.items()) if (r['case']['tower_seed'],r['case']['floor'])==(s,f)] for s,f,rid in ROOMS]
    assert all(len(g)==4 for g in groups)
    queues=[[g[int(i)] for i in rng.permutation(4)] for g in groups]; ordered: list[tuple[str,int]]=[]; last=-1
    for _ in range(4):
        order=list(map(int,rng.permutation(len(groups))))
        if order[0]==last: order[0],order[1]=order[1],order[0]
        ordered.extend(queues[i].pop() for i in order);last=order[-1]
    rooms=[{'id':identity,'case':key,'room':rid} for identity,(key,rid) in zip(aliases('R4',len(ordered),rng),ordered)]
    def floors(seed: int,stream: int,prefix: str) -> list[dict[str,Any]]:
        rng=default_rng([int(ExperimentStream.PRESENTATION),PRESENTATION_SEED,stream]);ids=iter(aliases(prefix,16,rng));items: list[dict[str,Any]]=[]
        for g,i in enumerate(rng.permutation(len(ARCHITECTURES)),1):
            arch=ARCHITECTURES[int(i)];keys=[k for k,r in sorted(records.items()) if (r['case']['tower_seed'],r['case']['floor'])==arch and r['case']['allocation_seed']==seed]
            assert len(keys)==4
            items.extend({'id':next(ids),'case':keys[int(i)],'group':g} for i in rng.permutation(4))
        return items
    return {'rooms':rooms,'floors':floors(ALLOCATION_SEEDS[0],2,'F4'),'optional':floors(ALLOCATION_SEEDS[1],3,'X4')}


ROOM_GUIDE='''<p>Review individual rooms before complete floors. Record impressions by anonymous identifier. What happens here? Who might use it? Do the furnishings suggest a recognizable purpose or a story connecting several activities? Is the architecture appropriate? Are obstructions, socially awkward arrangements, distinctive details or plausible vacancies apparent?</p>'''
FLOOR_GUIDE='''<p>Compare realizations within each architectural group. What sort of household or institution occupies the floor? Where might the inhabitants work, eat, sleep or bathe? How would they travel between related activities, and whose activities might they interrupt? Are alternative routes sensible? Does the household feel adapted to the architecture, distinctive, eccentric or repetitive? Where could stealth, deception, escape, or emergent comedy occur?</p><p>Record separate judgments of household coherence, individual room plausibility, variety and character, and gameplay interest before opening the reveal.</p>'''


def blind(records: Mapping[str,Any], entries: list[dict[str,Any]], room: bool, optional: bool=False) -> str:
    geoms=geometry_cache2(records);cards=[];nav=[];group=None
    for i,item in enumerate(entries):
        r=records[item['case']];geom=geometry_for(r,geoms);rid=item.get('room');identity=item['id'];g=item.get('group','rooms')
        if g!=group and not room: nav.append(f'<h3>Architecture {g}</h3>');group=g
        nav.append(f'<button class="case-button" type="button">{identity}</button>')
        physical=placements(r,rid);svg=map_svg(geom,physical,rid,identity);diagnostic=map_tag(map_image(geom,physical,rid),identity).replace('<img ','<img hidden ',1)
        cards.append(f'<div class="card" data-group="{g}"{" hidden" if i else ""}>{svg}{diagnostic}</div>')
    toolbar='''<div class="toolbar"><button id="prev">← Previous</button><button id="next">Next →</button><span id="case-label" class="meta"></span><label>Zoom <input id="zoom" type="range" min="10" max="250" value="100"><span id="zoom-value">100%</span></label><button id="fit">Fit</button><button id="reset">Reset</button><label><input type="checkbox" id="diagnostic"> Diagnostic symbols</label><label><input type="checkbox" id="grid"> Tile grid</label></div>'''
    body=legend()+f'<p>Choose a case or use the arrow keys. Drag or scroll the map to pan. Fit and reset change the scale; zoom and viewport are retained within a shared architecture.</p><div class="workspace"><nav class="sidebar" aria-label="Cases">{"".join(nav)}</nav><section class="viewer">{toolbar}<div id="viewport" class="viewport">{"".join(cards)}</div></section></div>'
    title='Blind individual rooms' if room else 'Extended blind floors' if optional else 'Blind complete floors'
    return page('Experiment 4 · '+title,ROOM_GUIDE if room else FLOOR_GUIDE,body,SCRIPT)


def render_blind(root: Path,primary: dict[str,Any]) -> dict[str,Any]:
    records=primary['cases'];mapping=mapping_for(records)
    (root/'graphical-reference.html').write_text(reference_sheet())
    for key,name,room,optional in (('rooms','blind-rooms.html',True,False),('floors','blind-floors.html',False,False),('optional','blind-extended.html',False,True)):
        (root/name).write_text(blind(records,mapping[key],room,optional))
    (root/'reveal/mapping.json').write_bytes(json_bytes(mapping)+b'\n')
    return mapping
