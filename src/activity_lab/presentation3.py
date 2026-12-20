"""Anonymized review galleries and separate architectural reveal."""
from collections import defaultdict
from collections.abc import Mapping
from html import escape
from pathlib import Path
from statistics import mean, median, quantiles
from typing import Any
import json
import re

from numpy.random import default_rng

from activity_lab.experiment import ExperimentStream, json_bytes
from activity_lab.experiment2 import ALLOCATION_SEEDS, read_record
from activity_lab.experiment3 import REVIEW, ROOMS, PRESENTATION_SEED
from activity_lab.presentation import aliases, map_image, map_tag, page
from activity_lab.presentation2 import geometry_cache2, geometry_for, placements, layer_view, room_table, LAYER_SCRIPT
from activity_lab.reveal import table, fmt
from activity_lab.reveal2 import aggregate, case_table, vector_text
from activity_lab.vocabulary import ALL_ACTIVITIES
from maze.basemap import Tile
from activity_lab.report3 import selected_metrics


def mapping_for(records: Mapping[str,Any]) -> dict[str,Any]:
    rng = default_rng([int(ExperimentStream.PRESENTATION),PRESENTATION_SEED,1])
    first = {k:r for k,r in records.items() if r['case']['allocation_seed']==ALLOCATION_SEEDS[0] and not r['case']['furnishing_variant']}
    groups = [[(key,rid) for key,r in sorted(first.items()) if (r['case']['tower_seed'],r['case']['floor'])==(s,f)] for s,f,rid in ROOMS]
    assert all(len(g)==7 for g in groups)
    queues = [[g[int(i)] for i in rng.permutation(7)] for g in groups]
    ordered: list[tuple[str,int]] = []
    last = -1
    for _ in range(7):
        order = list(map(int,rng.permutation(len(groups))))
        if order[0]==last:
            order[0],order[1]=order[1],order[0]
        ordered.extend(queues[i].pop() for i in order)
        last = order[-1]
    rooms = [{'id':identity,'case':key,'room':rid} for identity,(key,rid) in zip(aliases('R3',len(ordered),rng),ordered)]
    def floors(architectures: tuple[tuple[int,int],...], seed: int, stream: int, prefix: str) -> list[dict[str,Any]]:
        rng = default_rng([int(ExperimentStream.PRESENTATION),PRESENTATION_SEED,stream])
        ids = iter(aliases(prefix,len(architectures)*7,rng))
        items: list[dict[str,Any]] = []
        for number,i in enumerate(rng.permutation(len(architectures)),1):
            arch = architectures[int(i)]
            keys = [k for k,r in sorted(records.items()) if (r['case']['tower_seed'],r['case']['floor'])==arch and r['case']['allocation_seed']==seed and not r['case']['furnishing_variant']]
            assert len(keys)==7
            items.extend({'id':next(ids),'case':keys[int(i)],'group':number} for i in rng.permutation(7))
        return items
    return {'rooms':rooms,'floors':floors(REVIEW,ALLOCATION_SEEDS[0],2,'F3'),
            'optional':floors((*REVIEW,(42,7)),ALLOCATION_SEEDS[1],3,'X3')}


ROOM_GUIDE = '''<p>Review 1 of 2. Maps share a consistent tile scale. Record impressions by anonymous room ID before opening the floor gallery.</p>
<section class="guide"><h2>Review prompts</h2><ul><li>What happens here, and who might occupy this room?</li><li>Does the arrangement suggest a convincing use? Is the architecture appropriate for it?</li><li>What social or physical difficulties are apparent?</li><li>Is it distinctive, surprising, repetitive or eccentric?</li></ul><p>Include vacant and repeated rooms in your impressions. Free-form judgments are encouraged.</p></section>'''
FLOOR_GUIDE = '''<p>Review 2 of 2. Compare the different furnished realizations of each shared architectural plan. Record impressions and preferences by anonymous ID. Use zoom and scroll to inspect the plans.</p>
<section class="guide"><h2>Review prompts</h2><ul><li>What sort of household might occupy this floor? Where are the public, domestic, working and secluded areas?</li><li>Which groups of rooms belong together?</li><li>Where might an inhabitant go to eat, bathe, rest, retrieve supplies or consult colleagues? Whose activities would those journeys interrupt?</li><li>Can people avoid interruption without unreasonable detours? Are inconvenient arrangements plausibly explained by history or habits?</li><li>Does the household seem to have adapted to the architecture?</li><li>What opportunities exist for stealth, deception, burglary and emergent comedy?</li><li>How distinguishable is the household from other realizations? Which are convincing, and which would be most interesting to explore?</li></ul><p>Judge household coherence, variety, eccentricity and gameplay interest independently. Record preferences before opening the reveal.</p></section>'''


def blind(records: Mapping[str,Any], items: list[dict[str,Any]], room_review: bool, optional: bool = False) -> str:
    geoms = geometry_cache2(records)
    sections = []
    group = None
    for item in items:
        if not room_review and item['group']!=group:
            group = item['group']
            sections.append(f'<h2>Architecture {group}</h2>')
        record = records[item['case']]
        rid = item.get('room')
        image = map_image(geometry_for(record,geoms),placements(record,rid),rid)
        cls = 'card' if room_review else 'card full-card'
        sections.append(f'<article class="{cls}"><h3>{item["id"]}</h3><div class="scroll">{map_tag(image,item["id"])}</div></article>')
    title = 'Blind individual rooms' if room_review else 'Optional blind floor batch' if optional else 'Blind complete floors'
    intro = ROOM_GUIDE if room_review else FLOOR_GUIDE
    body = '<div class="grid">'+''.join(sections)+'</div>' if room_review else ''.join(sections)
    return page('Experiment 3 · '+title,intro,body,expanded=True)


def timing_table(data: Mapping[str,Any]) -> str:
    groups: dict[tuple[str,int],list[dict[str,Any]]] = defaultdict(list)
    for key,t in data['planning_timings'].items():
        r = data['cases'][key]
        groups[r['case']['method'],len(r['rooms'])].append({**t,'concentrations':sum(r['draws'].values())})
    def summary(values: list[float]) -> str:
        return f'{median(values)*1000:.3f} / {(quantiles(values,n=20,method="inclusive")[-1] if len(values)>1 else values[0])*1000:.3f}'
    return table(['Method','Rooms','n','Initial ms median/p95','Optimizer ms median/p95','Traffic ms median/p95','Total planner ms median/p95','Mean concentrations','Mean proposals','Mean accepted','Mean summed local seconds'],
        [[m,n,len(ts),*(summary([t[k] for t in ts]) for k in ('initial_seconds','optimization_seconds','traffic_seconds','planning_seconds')),
          mean(t['concentrations'] for t in ts),mean(t['proposals'] for t in ts),mean(t['accepted'] for t in ts),mean(t['local_seconds_sum'] for t in ts)] for (m,n),ts in sorted(groups.items())])


def allocation_table(data: Mapping[str,Any]) -> str:
    rows = []
    groups: dict[tuple[str,str],list[dict[str,Any]]] = defaultdict(list)
    for r in data['cases']:
        groups[r['settings'],r['method']].append(r)
    for (settings,method),group in sorted(groups.items()):
        rows.append([settings,method,len(group),vector_text([mean(r['weighted_exposure'][i] for r in group) for i in range(8)]),
            vector_text([mean(r['effective_rooms'][i] for r in group) for i in range(8)]),mean(mean(r['adjacent_mass']) for r in group),
            mean(r['max_density_ratio'] for r in group),mean(r['load_density_sd'] for r in group),mean(r['empty_rooms'] for r in group),
            median(r['seconds'] for r in group),max(r['seconds'] for r in group)])
    return table(['Settings','Method','n','Weighted exposure (8)','Effective rooms (8)','Adjacent related mass','Max density ratio','Density ratio SD','Vacant rooms','Median seconds','Max seconds'],rows)


def paired_table(rows: list[dict[str,Any]], overall: bool) -> str:
    return table(['Control','Method','Architecture','Metric','Available / matched','Mean delta','Median delta','IQR','Lower / equal / higher','Within .05 density pairs','Within .05 mean delta'],
        [[r['control'],r['method'],r['architecture'] or 'all',r['metric'],f'{r["present_pairs"]}/{r["matched"]}',r['mean_delta'],r['median_delta'],
        vector_text(r['iqr']),f'{r["lower"]} / {r["same"]} / {r["higher"]}',r['similar_density_pairs'],r['similar_density_mean_delta']] for r in rows if (r['architecture'] is None)==overall])


def social_tables(records: Mapping[str,Any], stats: Mapping[str,Any]) -> str:
    grouped: dict[str,list[dict[str,Any]]] = defaultdict(list)
    for k,r in records.items():
        grouped[r['case']['method']].append(stats[k])
    exposure_rows, group_rows, transit_rows, journey_rows = [],[],[],[]
    for method,values in sorted(grouped.items()):
        for i,a in enumerate(ALL_ACTIVITIES):
            exp = [x['architecture_exposure']['realized'][i] for x in values if x['architecture_exposure']['realized'][i] is not None]
            total = sum(x['capacities'][i] for x in values)
            exposure_rows.append([method,a,len(exp),len(values),total,mean(x['architecture_exposure']['intended'][i] for x in values),
                mean(exp) if exp else None,sum(x['capacities'][i]*x['architecture_exposure']['realized'][i] for x in values if x['capacities'][i])/total if total else None])
        for name in values[0]['architecture_exposure']['groups']:
            group = [x['architecture_exposure']['groups'][name] for x in values]
            for i,a in ((4,'sleeping'),(5,'bathing')):
                capacity = sum(g['capacities'][i] for g in group)
                total = sum(v['capacities'][i] for v in values)
                group_rows.append([method,name,a,sum(g['room_count'] for g in group),sum(g['rooms_with_capacity'][i] for g in group),
                    sum(g['intended'][i] for g in group),capacity,capacity/total if total else None,sum(g['tubs'] for g in group) if i==5 else None])
        interruptions = [s['interruption'] for s in values]
        stair = [x['stair'] for x in interruptions]
        detours = [x['detour'] for x in stair if x['detour'] is not None]
        transit_rows.append([method,len(values),sum(bool(v['capacities'][4] or v['capacities'][5]) for v in values),sum(x['required'] for x in interruptions),
            sum(len(x['destinations']) for x in interruptions),mean(x['required_fraction'] for x in interruptions),sum(x['shortest_crossings'] for x in interruptions),
            sum(bool(x['private_intermediate']) for x in stair),sum(bool(x['private_endpoints']) for x in stair),sum(bool(x['bed_rooms'] or x['tub_rooms']) for x in stair),
            sum(x['avoiding_steps'] is None for x in stair),mean(detours) if detours else None])
        for i in range(4):
            trips = [x['household_journeys'][i] for x in values]
            available = [t for t in trips if t['mean_steps'] is not None]
            journey_rows.append([method,trips[0]['source']+' to '+trips[0]['target'],sum(t['missing_source'] for t in trips),sum(t['missing_target'] for t in trips),
                sum(t['source_capacity'] for t in trips),sum(t['target_capacity'] for t in trips),sum(t['unreachable_capacity'] for t in trips),
                mean(t['mean_steps'] for t in available) if available else None,mean(t['mean_graph_steps'] for t in available) if available else None,
                vector_text([sum(t['relations'][j] for t in trips) for j in range(3)]),sum(t['intrusive_capacity'] for t in trips),sum(t['unavoidable_capacity'] for t in trips)])
    return '<h3>Activity exposure (conditional presence)</h3>'+table(['Method','Activity','Floors with capacity','Floors','Total capacity','Mean intended exposure','Mean realized exposure (present floors)','Pooled capacity-weighted exposure'],exposure_rows)+\
        '<h3>Private facilities by overlapping architectural groups</h3>'+table(['Method','Group','Activity','Rooms','Rooms with capacity','Intention','Capacity','Fraction of total capacity','Bathtubs'],group_rows)+\
        '<h3>Unrelated transit</h3>'+table(['Method','Floors','Floors with private capacities','Destinations requiring transit','Other destinations','Mean requiring fraction','Shortest destination crossings','Stair through private','Stair private endpoints','Stair bed/tub including ends','No alternative stair route','Mean available detour'],transit_rows)+\
        '<h3>Realized household relationships</h3>'+table(['Method','Relationship','Floors missing source','Floors missing target','Source capacity','Target capacity','Unreachable source capacity','Mean ordinary steps','Mean graph steps','Same / neighbor / remote source capacity','Intrusive source capacity','Unavoidable source capacity'],journey_rows)


def diagnostic_view(record: dict[str,Any], geometry: Any, graph: dict[str,Any], stats: dict[str,Any], maximum: float) -> str:
    exposure = dict(zip(graph['room_order'],graph['exposure']))
    html = layer_view(record,geometry,exposure,maximum).replace('Room graph betweenness','Architectural exposure')
    html = html.replace('</select>','<option value="traffic-0">Expected household transit (0–1)</option><option value="route-0">Actual stair route</option><option value="private-0">Realized sleeping or bathing rooms</option></select>')
    match = re.search(r'<script type="application/json">(.*?)</script>',html)
    assert match
    data = json.loads(match.group(1))
    traffic = dict(zip(graph['room_order'],record['plan']['traffic']))
    visible = {(x,y) for x in range(geometry.base.shape[0]) for y in range(geometry.base.shape[1]) if geometry.base.tiles[x,y] is not Tile.VOID} | {o.position for r in geometry.floor.analysis.rooms.values() for o in r.openings}
    left,top = min(x for x,y in visible)-1,min(y for x,y in visible)-1
    data['stair_path'] = [[x-left,y-top] for x,y in stats['interruption']['stair']['path']]
    for room in data['rooms']:
        evidence = record['rooms'][str(room['id'])]['realized']
        room['private'] = float(bool(evidence['sleeping_places'] or evidence['bathing_facilities']))
        room['traffic'] = traffic[room['id']]
        room['route'] = float(room['id'] in stats['interruption']['stair']['rooms'])
    return html[:match.start(1)]+json.dumps(data,separators=(',',':'))+html[match.end(1):]


def reveal_body(root: Path, primary: dict[str,Any], replica: dict[str,Any], observations: dict[str,Any], mapping: dict[str,Any]) -> str:
    p,r = primary['cases'],replica['cases']
    ps,rs = observations['primary']['cases'],observations['replication']['cases']
    body = '<section class="guide"><h2>Interpretation and conventions</h2><p>These are matched exploratory observations. Positive changes are not inherently desirable. Exposure averages condition on presence, missing facilities are explicitly counted, and capacity units differ between activities. The objectives are not an independent quality measure. Interpret differences in exposure alongside capacities, density, interruption, diversity and human review. Architecture is shared within each set of seeds, so these are descriptive distributions rather than independent significance tests. A floor with absent sleeping or bathing is not evidence of successful seclusion.</p><p>Pair tables show method minus control, median, interquartile range (range for fewer than four observations), directions and available pairs. Similar density means absolute coverage difference no greater than .05, a descriptive stratification only. Ordinary paths block all furniture and allow architectural doors; endpoints are exempt from unrelated transit. Related opportunity paths select the nearest reachable usable target and weight by source capacity. Detours retain that target room. The actual stair overlay highlights encountered rooms and the ordinary tile route. Expected household transit is graph-level fractional intended traffic, not observed people.</p><p><a href="design.md">Locked design and calibration rationale</a> · <a href="mapping.json">All anonymous mappings</a> · <a href="primary.json.gz">Primary records</a> · <a href="replication.json.gz">Furnishing replications</a> · <a href="observations.json.gz">Raw observations</a> · <a href="generality.json.gz">Generality</a> · <a href="calibration.json.gz">Calibration</a></p></section>'
    analysis = (root/'reveal/analysis.md').read_text()
    # The standalone reveal embeds the narrative as well as linked supporting data.
    narrative = []
    for paragraph in analysis.split('\n\n'):
        if paragraph.startswith('## '):
            narrative.append('<h3>'+escape(paragraph[3:].strip())+'</h3>')
        elif not paragraph.startswith('# '):
            narrative.append('<p>'+escape(paragraph.replace('**','').strip())+'</p>')
    body += '<details><summary>Locked experimental design and parameters</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+escape((root/'reveal/design.md').read_text())+'</pre></details>'
    body += '<h2>Quantitative interpretation</h2>'+''.join(narrative)
    body += '<h2>Primary physical realization and variety</h2>'+aggregate(p,ps)+social_tables(p,ps)
    body += '<h2>Matched primary effects</h2>'+paired_table(observations['paired_primary'],True)
    body += '<details><summary>Architecture-stratified matched effects</summary>'+paired_table(observations['paired_primary'],False)+'</details>'
    body += '<h2>Independent local-seed replication</h2>'+social_tables(r,rs)+paired_table(observations['paired_replication'],True)
    body += table(['Primary','Replica','Changed rooms','Room count','Coverage primary','Coverage replica','Capacity primary','Capacity replica','Mean room profile similarity'],
        [[x['primary'],x['replica'],x['changed_room_layouts'],x['room_count'],x['coverage_primary'],x['coverage_replica'],vector_text(x['capacity_primary']),vector_text(x['capacity_replica']),x['mean_room_profile_similarity']] for x in observations['furnishing_replications']])
    body += '<h2>Across-seed variation</h2>'+table(['Architecture','Method','Coverage SD','Empty room range','Mean distinct supported sets per room','Mean distinct dominant sets per room','Same-geometry exact duplicates','Capacity ranges (8)'],
        [[f'{x["seed"]}/{x["floor"]}',x['method'],x['coverage_sd'],vector_text(x['empty_room_range']),x['mean_distinct_supported_activity_sets_per_room'],x['mean_distinct_leading_scores_per_room'],x['same_room_arrangements']['exact_duplicates'],str(x['capacity_ranges'])] for x in observations['primary']['across_seeds']])
    body += '<details><summary>Repeated activity provision at each architectural room identity</summary>'+table(['Architecture','Method','Room','Seeds','Intended presence (8)','Realized presence (8)'],[[x['architecture'],x['method'],x['room'],x['runs'],vector_text(x['intended_presence']),vector_text(x['realized_presence'])] for x in observations['primary']['repeated_room_presence']])+'</details>'
    body += '<details><summary>Comparable physical density bins</summary>'+table(['Architecture','Method','Coverage bin','n','Mean coverage','Capacity / 100 tiles (8)','Activity similarity'],[[f'{x["seed"]}/{x["floor"]}',x['method'],vector_text(x['coverage_bin']),x['n'],x['mean_coverage'],vector_text(x['mean_capacities_per_100_tiles']),x['full_activity_similarity']] for x in observations['primary']['density_bins']])+'</details>'
    body += '<h2>Computational cost</h2><p>Planning excludes local furnishing. Graph analysis is measured once per architecture. Initial and optimization timings exclude final serialization; traffic includes final descriptive field computation. Summed local time includes original generation times for reused cache entries, so it represents work before cache reuse, not current wall time.</p>'+timing_table(primary)+table(['Architecture','Graph ms','Rooms','Edges'],[[k,g['seconds']*1000,len(g['room_order']),sum(g['degree'])/2] for k,g in primary['graphs'].items()])
    body += '<p>Primary wall seconds '+fmt(primary['timing']['wall_seconds'])+'; replication wall seconds '+fmt(replica['timing']['wall_seconds'])+'.</p>'
    body += '<h2>Separate allocation-only calibration</h2>'+allocation_table(read_record(root/'reveal/calibration.json.gz'))
    generality = read_record(root/'reveal/generality.json.gz')
    body += '<h2>Generality across additional floors</h2>'+allocation_table(generality)
    scale: dict[tuple[int,str],list[dict[str,Any]]] = defaultdict(list)
    for row in generality['cases']:
        scale[len(generality['graphs'][row['architecture']]['room_order']),row['method']].append(row)
    body += table(['Room count','Method','Runs','Mean concentrations','Median planner ms','Max planner ms','Mean accepted moves'],[[n,m,len(rows),mean(x['concentrations'] for x in rows),1000*median(x['seconds'] for x in rows),1000*max(x['seconds'] for x in rows),mean(x['accepted'] for x in rows)] for (n,m),rows in sorted(scale.items())])
    body += '<h2>Anonymous identifiers</h2>'+table(['Gallery','ID','Case','Room'],[[name,item['id'],item['case'],item.get('room')] for name,items in mapping.items() for item in items])
    geoms = geometry_cache2(p)
    room_ids: dict[str,dict[int,str]] = defaultdict(dict)
    for item in mapping['rooms']:
        room_ids[item['case']][item['room']] = item['id']
    selected = mapping['floors']+mapping['optional']
    maximum = max(v for item in selected for room in p[item['case']]['rooms'].values() for v in room['intended'])
    body += '<h2>Physical plans and diagnostic overlays</h2>'
    for item in selected:
        key = item['case']
        record = p[key]
        c = record['case']
        graph = primary['graphs'][f'{c["tower_seed"]}-{c["floor"]}']
        geometry = geometry_for(record,geoms)
        body += f'<article class="card"><h3>{escape(item["id"])} · {escape(key)}</h3>'+diagnostic_view(record,geometry,graph,ps[key],maximum)
        body += room_table(record,geometry,dict(zip(graph['room_order'],graph['exposure'])),room_ids[key]).replace('Betweenness','Exposure')
        body += table(['Room','Degree','Depth','Pair transit','Stair probability','Exposure','Expected household traffic'],[[rid,graph['degree'][i],graph['depth'][i],graph['betweenness'][i],graph['stair_probability'][i],graph['exposure'][i],record['plan']['traffic'][i]] for i,rid in enumerate(graph['room_order'])])
        body += '<p>Stair sequence '+escape(str(ps[key]['interruption']['stair']['rooms']))+'; avoiding distance '+fmt(ps[key]['interruption']['stair']['avoiding_steps'])+'.</p>'
        body += '<details><summary>Concentration quantities and room choices</summary>'+table(['Activity','Intensity','Quantile','Assigned room'],[[u['activity'],repr(u['amount']),repr(u['quantile']),rid] for u,rid in zip(record['plan']['concentrations'],record['plan']['assignments'])])+'</details></article>'
    body += '<details><summary>All primary physical measurements</summary>'+case_table(p,ps)+'</details>'
    body += '<details><summary>All furnishing replica physical measurements</summary>'+case_table(r,rs)+'</details>'
    body += '<h2>Assessment pending human review</h2><p>Use the paired observations to assess whether the additional graph machinery pays for itself. Retain unusual arrangements and counterexamples in the interpretation. No aggregate score or winner is declared.</p>'
    return body


def render(root: Path, primary: dict[str,Any], replica: dict[str,Any], observations: dict[str,Any]) -> None:
    records = primary['cases']
    mapping = mapping_for(records)
    (root/'blind-rooms.html').write_text(blind(records,mapping['rooms'],True))
    (root/'blind-floors.html').write_text(blind(records,mapping['floors'],False))
    (root/'blind-replication.html').write_text(blind(records,mapping['optional'],False,True))
    (root/'reveal/mapping.json').write_bytes(json_bytes(mapping)+b'\n')
    script = LAYER_SCRIPT.replace("mode==='exposure'?", "['exposure','traffic','route','private'].includes(mode)?").replace('room.exposure:room[mode][index]','room[mode]:room[mode][index]')
    script = script.replace('img.hidden=true;canvas.hidden=false;resizeLayers();', "if(mode==='route'){ctx.beginPath();ctx.strokeStyle='#ffdd68';ctx.lineWidth=3;data.stair_path.forEach(([x,y],i)=>{const px=(x+.5)*size,py=(y+.5)*size;if(i===0)ctx.moveTo(px,py);else ctx.lineTo(px,py);});ctx.stroke();} img.hidden=true;canvas.hidden=false;resizeLayers();")
    body = reveal_body(root,primary,replica,observations,mapping)
    (root/'reveal/index.html').write_text(page('Experiment 3 · Separate reveal','<p><strong>DO NOT OPEN UNTIL AFTER BOTH REVIEWS.</strong></p>',
        body+'<style>[hidden]{display:none!important}canvas.map{display:block;max-width:none;height:auto}</style>'+script,expanded=True))
