"""Descriptive reveal for the matched distance-affinity experiment."""
from collections import defaultdict
from html import escape
from pathlib import Path
from statistics import mean, median, quantiles
from typing import Any
import json

from activity_lab.experiment2 import read_record
from activity_lab.graphics4 import map_svg
from activity_lab.presentation2 import geometry_cache2, geometry_for, placements, room_table
from activity_lab.presentation3 import paired_table, social_tables
from activity_lab.presentation4 import page, legend
from activity_lab.reveal import table, fmt
from activity_lab.reveal2 import aggregate, case_table, vector_text
from activity_lab.vocabulary import ALL_ACTIVITIES, CAPACITY_FIELDS
from maze.basemap import Tile


def grouped(records: dict[str,Any],stats: dict[str,Any]) -> dict[str,list[dict[str,Any]]]:
    out: dict[str,list[dict[str,Any]]] = defaultdict(list)
    for k,r in records.items(): out[r['case']['method']].append(stats[k])
    return out


def affinity_tables(records: dict[str,Any],stats: dict[str,Any],matches: list[dict[str,Any]]) -> str:
    rows=[]
    for arch in [None,*sorted({(r['case']['tower_seed'],r['case']['floor']) for r in records.values()})]:
        for method in ('H2','H3'):
            vals=[stats[k]['affinity'] for k,r in records.items() if r['case']['method']==method and (arch is None or (r['case']['tower_seed'],r['case']['floor'])==arch)]
            rows.append([arch or 'all',method,len(vals),mean(x['bonus_mean'] for x in vals),vector_text([mean(x['candidate_bonus_quantiles'][i] for x in vals) for i in range(7)]),mean(x['range_mean'] for x in vals),vector_text([mean(x['range_quantiles'][i] for x in vals) for i in range(6)]),mean(x['saturated_fraction'] for x in vals),sum(x['changed_without_affinity'] for x in vals),sum(x['units'] for x in vals)])
    body=table(['Architecture','Method','Runs','Mean bonus','Bonus quantiles 0/25/50/75/90/95/100 (mean of floor quantiles)','Mean candidate max−min','Range quantiles 0/25/50/75/90/100','Fraction bonus ≥1.8','Choices differing from no affinity at same step','Concentrations'],rows)
    rows=[]
    for m in ('H','H2','J'):
        vals=[v for v in matches if v['control']==m]
        rows.append([m,len(vals),sum(x['units']-x['same_assignments'] for x in vals),sum(x['units'] for x in vals),sum(x['same_room_layouts'] for x in vals),sum(x['rooms'] for x in vals)])
    return body+table(['H3 compared with','Matched floors','Different destinations','Total unit choices','Exactly identical room layouts','Rooms'],rows)+ '<details><summary>Per-case destination and layout matches</summary>'+table(['Case','Control','Same destinations','Units','Same room layouts','Rooms'],[[r['case'],r['control'],r['same_assignments'],r['units'],r['same_room_layouts'],r['rooms']] for r in matches])+'</details>'


def spatial_tables(records: dict[str,Any],stats: dict[str,Any]) -> str:
    rows=[]
    for method,values in sorted(grouped(records,stats).items()):
        for i in range(4):
            relations=[v['relationship_bands'][i] for v in values]; journeys=[v['household_journeys'][i] for v in values]
            available=[x for x in relations if x['realized_all_pairs_bands'] is not None]
            reachable=[x for x in journeys if x['mean_steps'] is not None]
            rows.append([method,relations[0]['source']+' / '+relations[0]['target'],vector_text([mean(r['intended_bands'][n] for r in relations) for n in range(4)]),
                vector_text([mean(r['realized_all_pairs_bands'][n] for r in available) for n in range(4)]) if available else '—',
                vector_text([sum(r['realized_nearest_capacity_bands'][n] for r in relations) for n in range(4)]),
                sum(r['intended_coexistence_rooms'] for r in relations),sum(r['realized_coexistence_rooms'] for r in relations),sum(r['missing_source'] for r in relations),sum(r['missing_target'] for r in relations),sum(r['unreachable_capacity'] for r in relations),
                mean(r['mean_graph_steps'] for r in reachable) if reachable else None,mean(r['mean_steps'] for r in reachable) if reachable else None])
    return table(['Method','Relation','Intended mass shares 0/1/2/3+','Realized all-pairs shares 0/1/2/3+','Nearest reachable source capacity 0/1/2/3+','Intended shared rooms','Realized shared rooms','Missing source floors','Missing target floors','Unreachable capacity','Mean graph steps (available floors)','Mean tile steps (available floors)'],rows)


def vacancy_tables(records: dict[str,Any],stats: dict[str,Any],local: list[dict[str,Any]]) -> str:
    rows=[];detail=[]
    categories=('no demand','negligible demand','appreciable immediate STOP','appreciable other termination')
    for m,values in sorted(grouped(records,stats).items()):
        rows.append([m,sum(len(s['vacancy']['rooms']) for s in values),sum(s['vacancy']['area'] for s in values),sum(s['area'] for s in values),*(sum(s['vacancy']['counts'].get(c,0) for s in values) for c in categories)])
    for key,s in stats.items():
        for r in s['vacancy']['rooms']: detail.append([key,r['room'],r['area'],', '.join(r['roles']),r['total'],vector_text(r['intended']),', '.join(r['principal']),r['termination'],r['placed_before_termination'],r['category']])
    transitions=[]
    for method in ('H','H2','H3','J'):
        values=[x for x in local if x['case'].endswith('-'+method)]
        transitions.append([method,len(values),sum(x['primary_empty'] for x in values),sum(x['replica_empty'] for x in values),sum(x['primary_empty'] and not x['replica_empty'] for x in values),sum(not x['primary_empty'] and x['replica_empty'] for x in values),sum(x['same_layout'] for x in values)])
    return table(['Method','Empty rooms','Vacant tiles','Total interior tiles',*categories],rows)+table(['Method','Matched room seeds','Initially empty','Replica empty','Empty → furnished','Furnished → empty','Exactly same layouts'],transitions)+ '<details><summary>Every vacant primary room</summary>'+table(['Case','Room','Area','Graph roles','Total intended intensity','Intended vector','Principal intentions','Termination','Objects placed','Category'],detail)+'</details>'


def benchmark_tables(root: Path) -> str:
    data=read_record(root/'reveal/benchmark.json.gz');groups: dict[tuple[int,str],list[dict[str,Any]]]=defaultdict(list)
    for r in data['cases']: groups[r['rooms'],r['method']].append(r)
    def ms(values: list[float]) -> str:
        return f'{1000*median(values):.3f} / {1000*(quantiles(values,n=20,method="inclusive")[-1] if len(values)>1 else values[0]):.3f}'
    rows=[[n,m,len(v),mean(x['units'] for x in v),ms([x['planning_seconds'] for x in v]),ms([x['initial_seconds'] for x in v]),ms([x['optimization_seconds'] for x in v])] for (n,m),v in sorted(groups.items())]
    graph: dict[int,list[dict[str,Any]]]=defaultdict(list)
    for v in data['graphs']: graph[v['rooms']].append(v)
    return '<h3>Repeated cold planner calls, without diagnostic capture or local generation</h3>'+table(['Rooms','Method','Calls','Mean concentrations','Planner ms median/p95','Initial ms median/p95','Optimizer ms median/p95'],rows)+table(['Rooms','Calls','Graph ms median/p95','Kernel ms median/p95'],[[n,len(v),ms([x['graph_seconds'] for x in v]),ms([x['kernel_seconds'] for x in v])] for n,v in sorted(graph.items())])


def allocation_tables(root: Path,name: str) -> str:
    data=read_record(root/'reveal'/(name+'.json.gz'));groups: dict[tuple[str,str],list[dict[str,Any]]]=defaultdict(list)
    for r in data['cases']: groups[r['settings'],r['method']].append(r)
    rows=[]
    for (setting,m),vals in sorted(groups.items()):
        diag=[v['affinity'] for v in vals if v['affinity'] is not None]
        rows.append([setting,m,len(vals),vector_text([mean(v['weighted_exposure'][i] for v in vals) for i in range(8)]),vector_text([mean(v['effective_rooms'][i] for v in vals) for i in range(8)]),mean(mean(v['adjacent_mass']) for v in vals),mean(v['empty_rooms'] for v in vals),mean(v['bonus_mean'] for v in diag) if diag else None,mean(v['range_mean'] for v in diag) if diag else None,mean(v['saturated_fraction'] for v in diag) if diag else None])
    return table(['Settings','Method','Runs','Exposure (8)','Effective rooms (8)','Related adjacent mass','Empty rooms','Mean bonus','Mean bonus range','Saturated fraction'],rows)


OVERLAY_SCRIPT='''<script>
document.querySelectorAll('.reveal-card').forEach(card=>{const select=card.querySelector('.layer-select'),svg=card.querySelector('svg.plan'),data=JSON.parse(card.querySelector('script[type="application/json"]').textContent),ns='http://www.w3.org/2000/svg';let layer=null;function el(name,attrs){const e=document.createElementNS(ns,name);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));return e;}select.onchange=()=>{if(layer)layer.remove();if(select.value==='layout')return;layer=el('g',{'pointer-events':'none'});const [mode,indexText]=select.value.split('-'),index=Number(indexText);for(const r of data.rooms){let value=mode==='intended'?r.intended[index]:mode==='realized'?r.realized[index]:mode==='exposure'?r.exposure:mode==='vacancy'?r.vacant:0;let peak=mode==='intended'?data.maximum:1;if(['intended','realized','exposure','vacancy'].includes(mode)){layer.append(el('path',{d:r.path,fill:'#45a3a5',opacity:.5*Math.min(1,value/peak)}));}let label=el('text',{x:r.x,y:r.y,'font-size':'.30','font-family':'sans-serif',fill:'#152a2b','paint-order':'stroke','stroke':'#fffdf7','stroke-width':'.08'});label.textContent=mode==='rooms'||mode==='relation'?r.id:mode==='vacancy'?(r.vacant?'empty':''):r.id+' · '+value.toFixed(2);layer.append(label);}if(mode==='relation'){const byId=new Map(data.rooms.map(r=>[r.id,r]));for(const t of data.trips[index]){const a=byId.get(t[0]),b=byId.get(t[1]);if(a.id===b.id)layer.append(el('circle',{cx:a.cx,cy:a.cy,r:.24,fill:'none',stroke:'#bd6650','stroke-width':'.08'}));else layer.append(el('line',{x1:a.cx,y1:a.cy,x2:b.cx,y2:b.cy,stroke:'#bd6650','stroke-width':'.06','stroke-dasharray':'.18 .10'}));}}svg.append(layer);};card.querySelector('.reveal-zoom').oninput=e=>svg.style.width=Number(svg.getAttribute('width'))*Number(e.target.value)/100+'px';});
</script>'''


def map_card(key: str,record: dict[str,Any],geom: Any,graph: dict[str,Any],s: dict[str,Any],aliases: list[str]) -> str:
    svg=map_svg(geom,placements(record),label=key)
    floor=geom.floor.analysis; visible={(x,y) for x in range(geom.base.shape[0]) for y in range(geom.base.shape[1]) if geom.base.tiles[x,y] is not Tile.VOID}|{o.position for r in floor.rooms.values() for o in r.openings}
    left=min(x for x,y in visible)-1;top=min(y for x,y in visible)-1
    exposure=dict(zip(graph['room_order'],graph['exposure']));rooms=[]
    for rid,r in sorted(floor.rooms.items()):
        saved=record['rooms'][str(rid)];x,y=min(r.tiles,key=lambda p:(p[1],p[0]));cx=mean(p[0] for p in r.tiles);cy=mean(p[1] for p in r.tiles)
        rooms.append({'id':rid,'path':''.join(f'M{x-left} {y-top}h1v1h-1z' for x,y in sorted(r.tiles)), 'x':x-left+.1,'y':y-top+.4,'cx':cx-left+.5,'cy':cy-top+.5,'intended':saved['intended'],'realized':saved['realized']['scores'],'exposure':exposure[rid],'vacant':int(not saved['placements'])})
    data={'rooms':rooms,'maximum':max(1e-9,max(v for r in rooms for v in r['intended'])),'trips':[sorted({(t['source_room'],t['destination_room']) for t in j['trips']}) for j in s['household_journeys']]}
    options=['<option value="layout">Physical layout</option>','<option value="rooms">Room identities</option>','<option value="exposure">Architectural exposure</option>','<option value="vacancy">Vacancy</option>']
    for i,a in enumerate(ALL_ACTIVITIES): options += [f'<option value="intended-{i}">Intended {a}</option>',f'<option value="realized-{i}">Realized {a} score</option>']
    for i,j in enumerate(s['household_journeys']): options.append(f'<option value="relation-{i}">{j["source"]} → {j["target"]} links</option>')
    label=' · '.join(aliases) if aliases else key
    vacancy=table(['Room','Total intended','Stop reason','Placed objects'],[[rid,sum(r['intended']),r['stop'],len(r['placements'])] for rid,r in record['rooms'].items()])
    return f'<details class="reveal-card"><summary>{escape(label)} — {escape(key)}</summary><label>Layer <select class="layer-select">{"".join(options)}</select> Zoom <input class="reveal-zoom" type="range" min="10" max="200" value="100"></label><div class="scroll">{svg}</div><script type="application/json">{json.dumps(data,separators=(",",":"))}</script>'+room_table(record,geom,exposure,{}).replace('Betweenness','Exposure')+vacancy+'</details>'


def render_reveal(root: Path,primary: dict[str,Any],replica: dict[str,Any],obs: dict[str,Any],mapping: dict[str,Any]) -> None:
    p,r=primary['cases'],replica['cases'];ps,rs=obs['primary']['cases'],obs['replication']['cases']
    body='<p><strong>DO NOT OPEN UNTIL AFTER BOTH BLIND REVIEWS.</strong> All comparative evidence and anonymous mappings are below. No human judgment has been performed.</p>'
    body+='<p><a href="design.md">Locked design</a> · <a href="analysis.md">Interpretation</a> · <a href="mapping.json">Mapping</a> · <a href="primary.json.gz">Primary records</a> · <a href="replication.json.gz">Furnishing replications</a> · <a href="observations.json.gz">Observations</a> · <a href="benchmark.json.gz">Benchmarks</a> · <a href="calibration.json.gz">Calibration</a> · <a href="generality.json.gz">Generality</a></p>'
    for name,label in (('design.md','Locked design and conventions'),('analysis.md','Written interpretation')):
        body+=f'<details{" open" if name=="analysis.md" else ""}><summary>{label}</summary><pre>{escape((root/"reveal"/name).read_text())}</pre></details>'
    body+='<h2>Physical realization and independent exposure</h2>'+aggregate(p,ps)+social_tables(p,ps)
    body+='<h2>Detailed spatial convenience</h2><p>Nearest reachable source capacities use actual tile distance, with recorded graph distance split into four bands. Mass shares across every pair of rooms are a separate description of intended or realized distribution. Absent facilities are excluded from conditional shares and counted explicitly.</p>'+spatial_tables(p,ps)
    body+='<h2>Sequential spatial affinity</h2><p>Bonuses are in log-weight units. A saturated bonus is at least 1.8 of a maximum 2. Candidate ranges measure discriminating variation within a single draw. The no-affinity counterfactual applies the same quantile to exposure weights at that step; actual paired destination differences also include prior assignment history.</p>'+affinity_tables(p,ps,obs['planner_matches'])
    body+='<h2>Vacancy and independent local seeds</h2>'+vacancy_tables(p,ps,obs['local_seed_rooms'])
    body+='<h2>Paired effects</h2><p>Method minus control, matched by architecture and allocation seed. Lower/equal/higher are directions, not quality labels. Conditional comparisons omit missing facilities. Quartiles are descriptive; similar density pairs differ by no more than .05 footprint coverage.</p>'+paired_table(obs['paired_primary'],True)+'<details><summary>Architecture-stratified paired effects</summary>'+paired_table(obs['paired_primary'],False)+'</details>'
    body+='<h2>Furnishing replication</h2>'+aggregate(r,rs)+spatial_tables(r,rs)+paired_table(obs['paired_replication'],True)+table(['Primary','Replica','Changed rooms','Rooms','Primary coverage','Replica coverage','Primary capacity','Replica capacity','Mean room profile similarity'],[[x['primary'],x['replica'],x['changed_room_layouts'],x['room_count'],x['coverage_primary'],x['coverage_replica'],vector_text(x['capacity_primary']),vector_text(x['capacity_replica']),x['mean_room_profile_similarity']] for x in obs['furnishing_replications']])
    body+='<h2>Across-seed variety</h2>'+table(['Architecture','Method','Coverage SD','Empty room range','Mean distinct supported sets','Mean distinct dominant sets','Exact same-geometry layouts','Capacity ranges'],[[f'{x["seed"]}/{x["floor"]}',x['method'],x['coverage_sd'],vector_text(x['empty_room_range']),x['mean_distinct_supported_activity_sets_per_room'],x['mean_distinct_leading_scores_per_room'],x['same_room_arrangements']['exact_duplicates'],str(x['capacity_ranges'])] for x in obs['primary']['across_seeds']])
    body+='<details><summary>Per-room repeated activity provision</summary>'+table(['Architecture','Method','Room','Runs','Intended presence (8)','Realized presence (8)'],[[x['architecture'],x['method'],x['room'],x['runs'],vector_text(x['intended_presence']),vector_text(x['realized_presence'])] for x in obs['primary']['repeated_room_presence']])+'</details>'
    body+='<h2>Allocation-only calibration and generality</h2>'+allocation_tables(root,'calibration')+allocation_tables(root,'generality')
    body+='<h2>Computation and provenance</h2>'+benchmark_tables(root)+table(['Cohort','Floors','Wall seconds','Unique local inputs','Cached inputs','Historical controls'],[[n,len(d['cases']),d['timing']['wall_seconds'],d['timing']['unique_rooms'],d['timing']['cached_rooms'],d['timing']['verified_controls']] for n,d in (('primary',primary),('replication',replica))])+table(['Case','Local seconds (original)','New local seconds','Fresh planner seconds'],[[k,t['local_seconds_sum'],t['new_local_seconds_sum'],t['planning_seconds']] for k,t in primary['planning_timings'].items()])+table(['Source','SHA256'],list(primary['source_fingerprints'].items()))
    body+='<h2>Anonymous mappings</h2>'+table(['Gallery','Identifier','Case','Room'],[[name,x['id'],x['case'],x.get('room')] for name,items in mapping.items() for x in items])
    body+='<h2>All physical records and overlays</h2><p>Relationship links connect room centers diagrammatically and are not walking paths. Vacancy details give the actual stop reasons. Rooms retain exact physical footprints. Intended overlay intensities are scaled to the maximum on that floor.</p>'
    aliases: dict[str,list[str]]=defaultdict(list)
    for name,items in mapping.items():
        for item in items: aliases[item['case']].append(item['id'])
    records={**p,**r}; geoms=geometry_cache2(records)
    for key in sorted(records,key=lambda k:(k not in aliases,k)):
        record=records[key];c=record['case'];graph=primary['graphs'][f'{c["tower_seed"]}-{c["floor"]}'];body+=map_card(key,record,geometry_for(record,geoms),graph,(ps if key in ps else rs)[key],aliases[key])
    body+='<details><summary>Per-seed primary physical summary</summary>'+case_table(p,ps)+'</details><details><summary>All independent seed replica summaries</summary>'+case_table(r,rs)+'</details>'
    (root/'reveal/index.html').write_text(page('Experiment 4 · Separate reveal','<p>Graph-only activity planning and independent physical evidence.</p>',body,OVERLAY_SCRIPT))
