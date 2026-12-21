"""Anonymous paired graphical review. Reveal metadata is written separately."""
from html import escape
import json
from pathlib import Path
from random import Random
from collections.abc import Sequence
from typing import Any
from furnishing import Kind, Placement, RectSite
from placement_lab.cases import Architecture, REPLICATION
from placement_lab.graphics import map_svg, reference_items, reference_svg, opening, stair, svg_start
from placement_lab.records import read, placements, load_records, GeometryCache

CSS='''
:root{color-scheme:light;--ink:#293b3c;--paper:#f7f5ed;--line:#c6cec7;--accent:#365e5e}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,sans-serif}header,main{max-width:1800px;margin:auto;padding:18px 26px}h1{font-size:2rem;margin:0 0 8px}h2{margin:0;font-size:1.15rem}p{max-width:105ch}button,select,input{font:inherit}button,select{background:#fffdf7;color:var(--ink);border:1px solid #aebdb7;border-radius:6px;padding:6px 11px}button:hover{background:#e4eee6}button:focus-visible,select:focus-visible{outline:3px solid #739f9a}details{padding:9px 14px;background:#f0eee4;border:1px solid var(--line);border-radius:7px;margin:8px 0}summary{font-weight:650;cursor:pointer}.legend,.reference-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:9px;margin:10px 0}.legend-item{display:flex;align-items:center;gap:8px}.legend-item svg{width:65px;height:65px}.reference-card{background:#fffdf7;border:1px solid var(--line);padding:8px;border-radius:6px;overflow:auto}.reference-card svg{max-width:100%;height:auto;display:block;margin:auto}.reference-card p{text-align:center;margin:4px}.toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:14px 0}.toolbar label{display:flex;align-items:center;gap:5px}.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}.panel{min-width:0;border:1px solid var(--line);border-radius:8px;background:#fffdf7;overflow:hidden}.panel h2{padding:9px 12px;border-bottom:1px solid var(--line)}.viewport{height:65vh;min-height:350px;overflow:auto;background:#e9e6da;cursor:grab;padding:8px;touch-action:pan-x pan-y}.dragging{cursor:grabbing;user-select:none}.plan{display:block;max-width:none;flex:none;margin:0 auto}.tile-grid{display:none}.grid .tile-grid{display:block}[hidden]{display:none!important}.diagnostic{display:none}.symbols .graphical{display:none}.symbols .diagnostic{display:block}.single .pair{grid-template-columns:minmax(0,1fr)}.single .panel:not(.chosen){display:none}.muted{color:#536465}a{color:#365e5e}@media(max-width:760px){header,main{padding:12px}.pair{grid-template-columns:1fr}.viewport{height:48vh}}
'''
SCRIPT='''
<script>
(()=>{let pairs=[...document.querySelectorAll('.pair')], current=0,zoom=1,single=false,side=0;
const selector=document.getElementById('pair'),range=document.getElementById('zoom');
function resize(){for(let svg of pairs[current].querySelectorAll('svg.plan')){svg.style.width=Number(svg.getAttribute('width'))*zoom+'px';svg.style.height=Number(svg.getAttribute('height'))*zoom+'px'}range.value=Math.round(zoom*100);document.getElementById('zoom-value').textContent=Math.round(zoom*100)+'%'}
function choose(){pairs[current].querySelectorAll('.panel').forEach((p,i)=>p.classList.toggle('chosen',i===side));document.getElementById('side').textContent=side?'Show left':'Show right'}
function fit(){let views=[...pairs[current].querySelectorAll('.viewport')].filter(v=>v.clientWidth);let limits=views.map(v=>{let svg=v.querySelector('svg');return Math.min((v.clientWidth-16)/Number(svg.getAttribute('width')),(v.clientHeight-16)/Number(svg.getAttribute('height')))});zoom=Math.max(.1,Math.min(1,...limits));resize();for(let v of views)v.scrollLeft=v.scrollTop=0}
function show(i){if(i<0||i>=pairs.length)return;pairs[current].hidden=true;current=i;pairs[i].hidden=false;selector.value=i;choose();fit()}
selector.onchange=()=>show(Number(selector.value));document.getElementById('prev').onclick=()=>show(current-1);document.getElementById('next').onclick=()=>show(current+1);range.oninput=()=>{zoom=Number(range.value)/100;resize()};document.getElementById('fit').onclick=fit;document.getElementById('reset').onclick=()=>{zoom=1;resize()};document.getElementById('diagnostic').onchange=e=>document.body.classList.toggle('symbols',e.target.checked);document.getElementById('grid').onchange=e=>document.body.classList.toggle('grid',e.target.checked);document.getElementById('one').onchange=e=>{single=e.target.checked;document.body.classList.toggle('single',single);choose();fit()};
document.getElementById('side').onclick=()=>{let v=pairs[current].querySelectorAll('.viewport'),x=v[side].scrollLeft,y=v[side].scrollTop;side=1-side;choose();v[side].scrollLeft=x;v[side].scrollTop=y};
document.addEventListener('keydown',e=>{if(['INPUT','SELECT','BUTTON'].includes(document.activeElement.tagName))return;if(e.key==='ArrowLeft')show(current-1);if(e.key==='ArrowRight')show(current+1)});
for(let v of document.querySelectorAll('.viewport')){let drag=null;v.addEventListener('pointerdown',e=>{if(e.button!==0||e.pointerType==='touch')return;drag=[e.clientX,e.clientY,v.scrollLeft,v.scrollTop];v.classList.add('dragging');v.setPointerCapture(e.pointerId)});v.addEventListener('pointermove',e=>{if(!drag)return;v.scrollLeft=drag[2]+drag[0]-e.clientX;v.scrollTop=drag[3]+drag[1]-e.clientY});v.addEventListener('pointerup',()=>{drag=null;v.classList.remove('dragging')});v.addEventListener('pointercancel',()=>{drag=null;v.classList.remove('dragging')})}
show(0)})();
</script>
'''
def page(title: str, intro: str, body: str, script: str='') -> str:
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title><style>{CSS}</style></head><body><header><h1>{escape(title)}</h1>{intro}</header><main>{body}</main>{script}</body></html>'

def legend() -> str:
    pieces=[f'<div class="legend-item">{reference_svg(reference_items(k)[0])}{escape(k.value.title())}</div>' for k in Kind]
    for label,svg in (('Door',opening(1,1,'north','door')),('Passage',opening(1,1,'north','passage')),('Arrival',stair(1,1,False)),('Upward stair',stair(1,1,True))):
        pieces.append(f'<div class="legend-item">{svg_start(3,3,label)}{svg}</svg>{label}</div>')
    return '<details><summary>Furniture and architecture legend</summary><div class="legend">'+''.join(pieces)+'</div><p>Each shaded footprint occupies its full tile rectangle. Chair backs and door leaves use the same illustrative convention when orientation is unspecified.</p></details>'

def reference() -> str:
    parts=[legend()]
    for kind in Kind:
        parts.append(f'<h2>{escape(kind.value.title())}</h2><div class="reference-grid">')
        for item in reference_items(kind):
            pose=item.site.pose if isinstance(item.site,RectSite) else None
            dims=f'{pose.width}×{pose.height}' if pose else '1×1'
            orientation=pose.back if pose and pose.back else ''
            parts.append(f'<article class="reference-card">{reference_svg(item)}<p>{dims} {escape(orientation)}</p></article>')
        parts.append('</div>')
    return page('Furniture reference','<p>Safe to consult throughout the reviews. Supported sizes and orientations are illustrated independently of the generated plans.</p>',''.join(parts))

ROOM_GUIDE='<p>Compare each pair on its own merits. What happens here? Who might occupy it? Are furnishings related sensibly and adapted to the architecture? Is clearance comfortable? Which feels more convincing, peculiar, interesting or enjoyable to explore? Ties and separate judgments of coherence and character are welcome.</p>'
FLOOR_GUIDE='<p>Compare the whole floor. Does the castle feel comfortably furnished? Are room purposes distinct, circulation intelligible, and furnishing density pleasant for exploration? Which realization seems more convincing as a household or enjoyable to burgle? Record impressions and preferences by anonymous identifier, including ties.</p>'

def gallery(title: str, specs: Sequence[tuple[Architecture,int|None,list[tuple[dict[str,Any],list[Placement]]]]], seed: int, prefix: str, floor: bool=False) -> tuple[str,list[dict[str,Any]]]:
    rng=Random(seed);mapping=[];cards=[];used=set()
    order=list(range(len(specs)));rng.shuffle(order)
    for number,index in enumerate(order,1):
        arch,rid,versions=specs[index]
        order2=list(versions);rng.shuffle(order2)
        panels=[]
        for side,(meta,objects) in enumerate(order2):
            while True:
                identity=f'{prefix}-{rng.randrange(16**6):06X}'
                if identity not in used: break
            used.add(identity)
            mapping.append({'id':identity,'pair':number,'side':side,**meta})
            graphical=map_svg(arch,objects,rid,identity)
            diagnostic=map_svg(arch,objects,rid,identity,diagnostic=True)
            panels.append(f'<article class="panel"><h2>{identity}</h2><div class="viewport"><div class="graphical">{graphical}</div><div class="diagnostic">{diagnostic}</div></div></article>')
        cards.append(f'<section class="pair"{" hidden" if number>1 else ""}>{"".join(panels)}</section>')
    options=''.join(f'<option value="{i}">Pair {i+1:02d} of {len(cards)}</option>' for i in range(len(cards)))
    toolbar=f'''<div class="toolbar"><button id="prev">← Previous</button><select id="pair">{options}</select><button id="next">Next →</button><label>Zoom <input id="zoom" type="range" min="10" max="250" value="100"><span id="zoom-value"></span></label><button id="fit">Fit</button><button id="reset">Reset</button><label><input type="checkbox" id="diagnostic"> Diagnostic symbols</label><label><input type="checkbox" id="grid"> Grid</label><label><input type="checkbox" id="one"> Single view</label><button id="side">Show right</button></div>'''
    return page(title,FLOOR_GUIDE if floor else ROOM_GUIDE,legend()+toolbar+''.join(cards),SCRIPT),mapping

def render(root: Path) -> None:
    reveal=root/'reveal';records=load_records(reveal);selection=read(reveal/'selection.json')
    cache=GeometryCache();mapping={}
    def actual(seed: int,level: int,rid: int|None,variant: int=0) -> tuple[Architecture,int|None,list[tuple[dict[str,Any],list[Placement]]]]:
        arch=cache.tower(seed,level);versions=[]
        for method in 'AB':
            r=records[method,seed,level,variant]
            objects=[p for room in r['rooms'] if rid is None or room['rid']==rid for p in placements(room)]
            versions.append(({'method':method,'tower':seed,'level':level,'room':rid,'variant':variant},objects))
        return arch,rid,versions
    room_specs=[actual(*triple) for triple in selection['rooms']]
    floor_specs=[actual(seed,level,None) for seed,level in selection['floors']]
    stress: list[tuple[Architecture,int|None,list[tuple[dict[str,Any],list[Placement]]]]]=[]
    controlled=read(reveal/'synthetic.json.gz')
    for shape in ('neck','two-necks','alcove','pillar','long','junction','rect-21x21','rect-3x5'):
        variants=[r for r in controlled if r['shape']==shape and r['scaled']]
        assert len(variants)==2
        stress.append((cache.shape(shape),1,[({'method':r['method'],'shape':shape,'scaled':True,'seed':r['seed']},placements(r)) for r in variants]))
    stress.append(actual(257,2,11))
    replication: list[tuple[Architecture,int|None,list[tuple[dict[str,Any],list[Placement]]]]]=[]
    for seed,level in REPLICATION:
        rs=records['A',seed,level,1]['rooms']
        # Choose only immutable architecture and intention data.
        chosen=[]
        for key in (lambda r:r['area'],lambda r:r['degree'],lambda r:sum(r['intended'])):
            r=next(r for r in sorted(rs,key=key,reverse=True) if r['rid'] not in chosen)
            chosen.append(r['rid'])
        replication.extend(actual(seed,level,rid,1) for rid in chosen)
    (root/'graphical-reference.html').write_text(reference())
    for filename,title,specs,seed,prefix,floor in (
        ('blind-rooms.html','Blind individual rooms',room_specs,7721,'R',False),
        ('blind-floors.html','Blind complete floors',floor_specs,7722,'F',True),
        ('blind-stress.html','Blind architectural stress cases',stress,7723,'S',False),
        ('blind-replication.html','Optional independent room review',replication,7724,'X',False)):
        html,entries=gallery(title,specs,seed,prefix,floor)
        (root/filename).write_text(html);mapping[filename]=entries
    (reveal/'mapping.json').write_text(json.dumps(mapping,indent=2)+'\n')


if __name__=='__main__':
    render(Path('experiments/placement-1'))
