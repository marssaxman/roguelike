#!/usr/bin/env python3
"""Independent descriptive comparisons and self-contained reveal charts."""
from collections import Counter
from collections.abc import Sequence
from html import escape
from math import log10, sqrt
from pathlib import Path
import csv
import json
import pstats
import statistics as st
from typing import Any
from placement_experiment import OUT,read,write,SEEDS
from placement_lab.cases import REPLICATION
from placement_lab.records import placements, GeometryCache
from furnishing import Kind, RectSite
from furnishing.geometry import aligned_ends

ACTIVITIES=('cooking','eating','reading','writing','sleeping','bathing','lounging','storage')
COLORS={'A':'#397d91','B':'#b36b3c','eager':'#397d91','lazy':'#b36b3c'}
def mean(values: Sequence[float]) -> float: return st.mean(values) if values else 0.
def med(values: Sequence[float]) -> float: return st.median(values) if values else 0.
def q95(values: Sequence[float]) -> float: return st.quantiles(values,n=100,method='inclusive')[94] if len(values)>1 else (values[0] if values else 0.)
def fmt(v: float) -> str: return f'{v:.4g}'
def distribution(values: Sequence[float]) -> str: return ' / '.join(fmt(x) for x in (med(values),q95(values),max(values,default=0.)))
def table(headers: Sequence[str],rows: Sequence[Sequence[Any]]) -> str:
    return '| '+' | '.join(headers)+' |\n| '+' | '.join('---' for _ in headers)+' |\n'+''.join('| '+' | '.join(str(v) for v in row)+' |\n' for row in rows)+'\n'
def html_table(headers: Sequence[str],rows: Sequence[Sequence[Any]]) -> str:
    return '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{escape(h)}</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{escape(str(v))}</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def cosine(a: Sequence[float],b: Sequence[float]) -> float:
    norm=sqrt(sum(x*x for x in a)*sum(x*x for x in b))
    return sum(x*y for x,y in zip(a,b))/norm if norm else 0.
def similarity(rows: list[dict[str,Any]],kind: str) -> float:
    vectors=[[r['kinds'].get(k.value,0) for k in Kind] if kind=='inventory' else r['capacities'] for r in rows]
    nonempty=[v for v in vectors if any(v)]
    return mean([cosine(a,b) for i,a in enumerate(nonempty) for b in nonempty[i+1:]])

def scatter(title: str,xlabel: str,ylabel: str,series: dict[str,list[tuple[float,float]]],logy: bool=False,logx: bool=False,lines: bool=False) -> str:
    # Compact deterministic SVG, with logarithmic axes for long-tail costs.
    def tx(x: float) -> float:return log10(max(x,1e-9)) if logx else x
    def ty(y: float) -> float:return log10(max(y,1e-9)) if logy else y
    allpoints=[(tx(x),ty(y)) for points in series.values() for x,y in points]
    if not allpoints:return ''
    xmin=min(x for x,y in allpoints);xmax=max(x for x,y in allpoints);ymin=min(y for x,y in allpoints);ymax=max(y for x,y in allpoints)
    if xmin==xmax:xmax+=1
    if ymin==ymax:ymax+=1
    def px(x:float)->float:return 78+(tx(x)-xmin)/(xmax-xmin)*620
    def py(y:float)->float:return 304-(ty(y)-ymin)/(ymax-ymin)*250
    parts=['<svg viewBox="0 0 760 370" role="img" aria-label="'+escape(title)+'"><rect width="760" height="370" fill="#fffdf8"/>',
           f'<text x="20" y="24" font-size="17" fill="#253d40">{escape(title)}</text>']
    for i in range(5):
        vx=xmin+(xmax-xmin)*i/4;vy=ymin+(ymax-ymin)*i/4
        x=78+i*155;y=304-i*62.5
        parts.append(f'<path d="M{x} 54V304 M78 {y}H698" stroke="#ddd" fill="none"/><text x="{x}" y="323" text-anchor="middle" font-size="11">{fmt(10**vx if logx else vx)}</text><text x="70" y="{y+4}" text-anchor="end" font-size="11">{fmt(10**vy if logy else vy)}</text>')
    for j,(name,points) in enumerate(series.items()):
        color=COLORS.get(name,['#397d91','#b36b3c','#6c9b62','#9d6da1'][j%4])
        if lines and points:
            parts.append('<polyline fill="none" stroke="'+color+'" stroke-width="2" points="'+' '.join(f'{px(x):.2f},{py(y):.2f}' for x,y in sorted(points))+'"/>')
        parts.extend(f'<circle cx="{px(x):.2f}" cy="{py(y):.2f}" r="{3 if lines else 1.8}" fill="{color}" opacity="{.9 if lines else .25}"/>' for x,y in points)
        parts.append(f'<rect x="{100+j*160}" y="34" width="11" height="11" fill="{color}"/><text x="{115+j*160}" y="44" font-size="12">{escape(name)}</text>')
    parts.append(f'<text x="388" y="352" font-size="13" text-anchor="middle">{escape(xlabel)}{" (log)" if logx else ""}</text><text transform="translate(16 179) rotate(-90)" text-anchor="middle" font-size="13">{escape(ylabel)}{" (log)" if logy else ""}</text></svg>')
    return ''.join(parts)

def enrich(primary: dict[str,list[dict[str,Any]]]) -> None:
    cache=GeometryCache()
    for method,towers in primary.items():
        for tower in towers:
            for floor in tower['floors']:
                arch=cache.tower(tower['tower'],floor['level'])
                for r in floor['rooms']:
                    items=placements(r);room=arch.floor.analysis.rooms[r['rid']]
                    shelves=[p for p in items if p.offering.kind is Kind.BOOKCASE]
                    r['shelf_runs']=sum(aligned_ends(a.site,b.site) for i,a in enumerate(shelves) for b in shelves[i+1:])
                    tables=[p for p in items if p.offering.kind is Kind.WORKTABLE]
                    ranges=[p for p in items if p.offering.kind is Kind.RANGE]
                    r['range_distances']=[min(abs(x-u)+abs(y-v) for x,y in p.site.occupied for t in tables for u,v in t.site.occupied) for p in ranges if tables]
                    heads=feet=ties=0
                    for stand in (p for p in items if p.offering.kind is Kind.BEDSIDE_STAND):
                        beds=[b for b in items if b.offering.kind is Kind.BED and isinstance(b.site,RectSite)]
                        if not beds:continue
                        x,y=stand.site.position
                        bed=min(beds,key=lambda b:min(abs(x-u)+abs(y-v) for u,v in b.site.occupied))
                        assert isinstance(bed.site,RectSite)
                        back=bed.site.pose.back
                        dx,dy={'north':(0,-1),'south':(0,1),'west':(-1,0),'east':(1,0)}[back]
                        end=max(u*dx+v*dy for u,v in bed.site.occupied)
                        foot=min(u*dx+v*dy for u,v in bed.site.occupied)
                        d1=min(abs(x-u)+abs(y-v) for u,v in bed.site.occupied if u*dx+v*dy==end)
                        d2=min(abs(x-u)+abs(y-v) for u,v in bed.site.occupied if u*dx+v*dy==foot)
                        heads+=d1<d2;feet+=d2<d1;ties+=d1==d2
                    r['stand_end']=[heads,feet,ties]
                    (left,top),(right,bottom)=room.bounds
                    quadrants=Counter((2*x>=left+right,2*y>=top+bottom) for p in items for x,y in p.site.occupied)
                    r['densest_quadrant']=max(quadrants.values(),default=0)/max(1,r['occupied'])

def main()->None:
    primary={method:[read(OUT/'records'/f'{method}-{seed}-0.json.gz') for seed in SEEDS] for method in 'AB'}
    enrich(primary)
    floors={m:[f for t in ts for f in t['floors']] for m,ts in primary.items()}
    rooms={m:[r for f in fs for r in f['rooms']] for m,fs in floors.items()}
    pairs=list(zip(rooms['A'],rooms['B']))
    for a,b in pairs:assert a['rid']==b['rid'] and a['seed']==b['seed'] and a['intended']==b['intended']
    sections=[];chart_parts=[];blocks=[]
    def add(title:str,headers:list[str],rows:list[list[Any]],intro:str='')->None:
        sections.append('## '+title+'\n\n'+(intro+'\n\n' if intro else '')+table(headers,rows))
        blocks.append(f'<h2>{escape(title)}</h2><p>{escape(intro)}</p>'+html_table(headers,rows))
    tower_rows=[]
    for a,b in zip(primary['A'],primary['B']):
        tower_rows.append([a['tower'],fmt(a['seconds']),fmt(b['seconds']),fmt(a['seconds']/b['seconds']),
                           fmt(a['first_floor_seconds']),fmt(b['first_floor_seconds']),fmt(a['peak_rss_kib']/1024),fmt(b['peak_rss_kib']/1024)])
    add('Matched complete towers',['Seed','A seconds','B seconds','A/B','A first floor','B first floor','A peak MiB','B peak MiB'],tower_rows,
        'One fresh process per tower and condition, alternating order. Each process warms on the same separate synthetic case. Timing includes architecture, analysis, exposure, allocation, local generation and compact record construction. Independent evaluation, serialization, rendering and audit are outside the timer. Peak RSS is the process high-water mark at the end of timed generation.')
    headers=['Observation (median / p95 / max)','A','B']
    perf=[]
    for title,source,key in [('Tower seconds',primary,'seconds'),('Floor seconds',floors,'seconds'),('Room seconds',rooms,'seconds')]:
        perf.append([title,*[distribution([r[key] for r in source[m]]) for m in 'AB']])
    for title,filterfn in [('Empty rooms',lambda r:not r['objects']),('Nonempty rooms',lambda r:r['objects']>0)]:
        perf.append([title,*[distribution([r['seconds'] for r in rooms[m] if filterfn(r)]) for m in 'AB']])
    for key,label in [('objects','Seconds/object'),('acquisitions','Seconds/acquisition'),('area','Seconds/interior tile')]:
        perf.append([label+' (aggregate)',*[fmt(sum(r['seconds'] for r in rooms[m])/sum(r[key] for r in rooms[m])) for m in 'AB']])
    add('Generation distributions',headers,perf,'Ten towers, 100 floors and 2,115 rooms per condition. Times use inclusive p95 and retain all empty rooms.')
    stage=[]
    for key,label in [('architecture_seconds','Architecture'),('analysis','Floor analysis'),('exposure','Exposure'),('allocation','Allocation'),('local','Local generation')]:
        stage.append([label,*[fmt(med([t[key] if key in t else sum(f[key] for f in t['floors']) for t in primary[m]])) for m in 'AB']])
    add('Median complete-tower stage times',['Stage','A seconds','B seconds'],stage)
    phase: Counter[str]=Counter()
    for r in rooms['B']:phase.update(r['phases'])
    add('B measured search stages',['Stage','All ten towers (seconds)'],[[k,fmt(v)] for k,v in sorted(phase.items())],
        'Compilation combines intrinsic geometry, static preferences and reverse index construction. Assembly inclusive overlaps validation and related work and must be read separately. Context construction and other uninstrumented overhead are included in local wall time.')
    strata=[]
    for label,pred in [('≤25 tiles',lambda a,b:a['area']<=25),('26–60',lambda a,b:25<a['area']<=60),('61–100',lambda a,b:60<a['area']<=100),('>100',lambda a,b:a['area']>100),
                       ('Irregular',lambda a,b:a['area']<a['bounds'][0]*a['bounds'][1]),('Rectangular',lambda a,b:a['area']==a['bounds'][0]*a['bounds'][1]),
                       ('Similar coverage',lambda a,b:abs(a['occupied']-b['occupied'])/a['area']<=.05),
                       ('Similar object count',lambda a,b:abs(a['objects']-b['objects'])<=1)]:
        group=[(a,b) for a,b in pairs if pred(a,b)]
        strata.append([label,len(group),fmt(med([a['seconds']/b['seconds'] for a,b in group])),
                       fmt(sum(a['seconds'] for a,b in group)/sum(b['seconds'] for a,b in group)) if group else '—',
                       fmt(mean([a['occupied']/a['area'] for a,b in group])),fmt(mean([b['occupied']/b['area'] for a,b in group])),
                       fmt(mean([sum(a['capacities']) for a,b in group])),fmt(mean([sum(b['capacities']) for a,b in group]))])
    add('Paired stratified comparisons',['Subset','Pairs','Median A/B','Aggregate A/B','A coverage','B coverage','A capacity/room','B capacity/room'],strata,
        'Coverage conditioning is descriptive and uses outcomes after the primary design was locked. Comparable rooms can differ in actual size, inventory and activity capacity. Speedups include avoided work, cheaper work and differences in generated content.')
    quality=[]
    for label,fun in [
        ('Objects',lambda r:r['objects']),('Acquisitions',lambda r:r['acquisitions']),('Occupied cells',lambda r:r['occupied']),
        ('Vacant rooms',lambda r:int(r['objects']==0)),('Vacant room area',lambda r:r['area'] if not r['objects'] else 0),
        ('Ordinary reachable floor tiles',lambda r:r['ordinary']),('Missing positive intended activities',lambda r:r['missing']),
        ('Secondary capacities present without intent',lambda r:r['secondary']),('Unassociated chairs',lambda r:r['unassociated_chairs']),
        ('Aligned bookcase pairs',lambda r:r['shelf_runs']),('Large unrelated touching pairs',lambda r:sum(all(k in ('worktable','bed','bathtub','settee') for k in c) and c[0]!=c[1] for c in r['contacts'])),
        ('All touching pairs',lambda r:len(r['contacts'])),('Assembly member chairs',lambda r:sum(x[1] for x in r['assembly_seats'])),
        ('Assembly chairs with final ordinary approach',lambda r:sum(x[2] for x in r['assembly_seats']))]:
        quality.append([label,*[sum(fun(r) for r in rooms[m]) for m in 'AB']])
    add('Physical and affordance quantities',['Measure (all primary rooms)','A','B'],quality,'Every final layout passes the same independent coordinate-based mechanical and ordinary connectivity audit. Assembly membership is verified. Later objects may change ordinary seat approaches, which are measured separately from original assembly construction.')
    asm=[]
    for k in ('dining set','writing station'):
        assembly_row: list[Any]=[k]
        for m in 'AB':
            groups=[g for r in rooms[m] for g in r['assembly_seats'] if g[0]==k]
            assembly_row.extend([len(groups),fmt(mean([g[1] for g in groups])),fmt(mean([g[2] for g in groups])),sum(g[2]==0 for g in groups)])
        asm.append(assembly_row)
    add('Assembly provision',['Kind','A groups','A chairs/group','A reachable/group','A zero final approach','B groups','B chairs/group','B reachable/group','B zero final approach'],asm,
        'Every generated assembly has at least one initially approachable chair. The independent final evaluation may record a lost approach after later acquisitions, in either engine.')
    access_path=OUT/'access-audit.json.gz'
    if access_path.exists():
        access=[r for r in read(access_path) if r['variant']==0]
        add('Independently accessible interaction positions',['Measure','A','B'],[[key,*[fmt(sum(r[key] for r in access if r['method']==m)/sum(r['objects'] for r in access if r['method']==m)) for m in 'AB']] for key in ('accessible_standing_positions','accessible_seated_positions')], 'Mean accessible positions per physical object, independently re-evaluated from serialized arrangements.')

    arrangement=[]
    for label,key in [('Table perimeter clear fraction','table_clear'),('Table side clearance imbalance','table_imbalance'),('Range-to-nearest-table footprint distance (tiles)','range_distances'),('Stand-to-nearest-bed footprint distance (tiles)','bedside_distance')]:
        arrangement.append([label,*[f'{fmt(mean([v for r in rooms[m] for v in r[key]]))} (n={sum(len(r[key]) for r in rooms[m])})' for m in 'AB']])
    for label,fun in [('Mean footprint coverage',lambda r:r['occupied']/r['area']),('Largest ordinary empty component / room area',lambda r:r['largest_empty']/r['area']),('Densest quadrant / total occupied cells (nonempty)',lambda r:r['densest_quadrant'])]:
        arrangement.append([label,*[fmt(mean([fun(r) for r in rooms[m] if label!='Densest quadrant / total occupied cells (nonempty)' or r['objects']])) for m in 'AB']])
    for i,label in enumerate(('Bedside stands nearer head','Bedside stands nearer foot','Bedside stands equidistant')):
        arrangement.append([label,*[sum(r['stand_end'][i] for r in rooms[m]) for m in 'AB']])
    add('Arrangement descriptors',['Measurement','A','B'],arrangement,'Distances are cardinal footprint separations, with missing partners omitted and sample counts explicit. Clear table perimeter excludes all occupied cells. No desirability score enters evaluation.')
    activity=[]
    for i,name in enumerate(ACTIVITIES):
        activity.append([name,fmt(sum(r['intended'][i] for r in rooms['A'])),
                         *[sum(r['capacities'][i] for r in rooms[m]) for m in 'AB'],
                         *[fmt(mean([r['scores'][i] for r in rooms[m]])) for m in 'AB'],
                         *[sum(r['intended'][i]>0 and r['capacities'][i]==0 for r in rooms[m]) for m in 'AB']])
    add('Intended and realized activity',['Activity','Identical intended total','A capacity','B capacity','A mean score','B mean score','A missing','B missing'],activity,'Activity intensity is a demand input and cannot be interpreted as a count of physical facilities. Realized scores and capacities have independent meanings.')
    kinds=[]
    for k in Kind:
        kinds.append([k.value,*[sum(r['kinds'].get(k.value,0) for r in rooms[m]) for m in 'AB']])
    add('Physical vocabulary',['Kind','A count','B count'],kinds)
    sizekeys=sorted({k for rs in rooms.values() for r in rs for k in r['sizes']})
    add('Physical size distribution',['Kind and catalogue dimensions','A','B'],[[k,*[sum(r['sizes'].get(k,0) for r in rooms[m]) for m in 'AB']] for k in sizekeys])
    variety=[]
    for label,key in [('Inventory','inventory'),('Realized capacity','capacity')]:
        variety.append([label,*[fmt(mean([similarity(f['rooms'],key) for f in floors[m]])) for m in 'AB']])
    variety.append(['Across-tower capacity composition cosine',*[fmt(mean([cosine(a,b) for i,a in enumerate([[sum(r['capacities'][j] for f in t['floors'] for r in f['rooms']) for j in range(8)] for t in primary[m]]) for b in [[sum(r['capacities'][j] for f in t['floors'] for r in f['rooms']) for j in range(8)] for t in primary[m]][i+1:]])) for m in 'AB']])
    add('Variety',['Measure','A','B'],variety,'Mean pairwise cosine within floors excludes zero vectors, then weights each floor equally. Across-tower profiles measure capacity composition rather than exact geometry.')
    rep_rows=[]
    for seed,level in REPLICATION:
        for method in 'AB':
            original=next(f for t in primary[method] if t['tower']==seed for f in t['floors'] if f['level']==level)['rooms']
            variant=read(OUT/'records'/f'{method}-{seed}-{level}-1.json.gz')['floors'][0]['rooms']
            rs=list(zip(original,variant))
            rep_rows.append([seed,level,method,len(rs),sum(a['placements']==b['placements'] for a,b in rs),
                             fmt(mean([abs(a['occupied']-b['occupied'])/a['area'] for a,b in rs])),
                             fmt(mean([cosine(a['capacities'],b['capacities']) for a,b in rs])),
                             sum(sum(a['capacities']) for a,b in rs),sum(sum(b['capacities']) for a,b in rs)])
    add('Independent furnishing replication',['Tower','Floor','Method','Rooms','Identical physical records','Mean absolute coverage change','Capacity cosine','Primary capacity','Replication capacity'],rep_rows)
    controlled=read(OUT/'synthetic.json.gz')
    controlled_rows=[]
    for shape in dict.fromkeys(r['shape'] for r in controlled):
        for scaled in sorted({r['scaled'] for r in controlled if r['shape']==shape}):
            a,b=[next(r for r in controlled if r['shape']==shape and r['scaled']==scaled and r['method']==m) for m in 'AB']
            controlled_rows.append([shape,'scaled' if scaled else 'fixed',a['area'],a['bounds'][0]*a['bounds'][1],a['wall_frontage'],a['degree'],fmt(a['seconds']),fmt(b['seconds']),a['objects'],b['objects'],b['counts'].get('compiled',0),b['counts'].get('validations',0)])
    add('Controlled architecture scaling',['Shape','Demand','Tiles','Bounding area','Wall frontage','Degree','A seconds','B seconds','A objects','B objects','B compiled','B validations'],controlled_rows,
        'One matched seed per geometry/demand pair. Rectangles have both fixed total 3 and realistic density .03, irregular stress cases use realistic density. The junction uses 12 separate neighboring rooms with protected openings. These are deliberately demanding diagnostic inputs, not a representative population sample.')
    operations=read(OUT/'operation-counts.json')
    operationkeys=sorted({k for r in operations for k in r['counts']})
    add('Instrumented seed-42 operations',['Operation','A','B'],[[k,*[next(r for r in operations if r['method']==m)['counts'].get(k,0) for m in 'AB']] for k in operationkeys],
        'Separate untimed instrumentation wraps the production candidate inspector, score function, component method and potential-seat function. Component call sites distinguish mechanical inspection, ordinary and other queries. The inspector includes early geometry rejection, so the component count measures actual floods more closely.')
    cohort_rejects: Counter[str]=Counter()
    for r in rooms['B']:cohort_rejects.update(r['rejects'])
    reasons=sorted(set(cohort_rejects)|{k for r in operations for k in r['rejects']})
    add('Exact inspector rejection reasons',['Reason','A seed 42','B seed 42','B all primary rooms'],[[reason,*[next(r for r in operations if r['method']==m)['rejects'].get(reason,0) for m in 'AB'],cohort_rejects[reason]] for reason in reasons],
        'B counts include rejected provisional chairs. An exact illegal primary is removed monotonically; we count such removals separately. The experiment does not revalidate discarded candidates to determine how many would subsequently become legal.')
    bc: Counter[str]=Counter()
    for r in rooms['B']:bc.update(r['counts'])
    nonempty=[r for r in rooms['B'] if r['objects']]
    add('B catalogue operation totals',['Counter','Value'],[[k,v] for k,v in sorted(bc.items()) if k not in ('max_partition','catalogue_peak','field_bytes')]+[
        ['Largest partition',max(r['counts'].get('max_partition',0) for r in rooms['B'])],
        ['Largest room catalogue',max(r['counts'].get('catalogue_peak',0) for r in rooms['B'])],
        ['Mean compiled kinds/room',fmt(mean([r['counts'].get('compiled_kinds',0) for r in rooms['B']]))],
        ['Exact validations/physical object',fmt(bc['validations']/bc['objects'])],['Excluded candidate IDs/acquisition',fmt(bc['excluded']/bc['acquisitions'])]],
        'A single exclusion bit operation can remove many candidates. Counts of IDs excluded and operations sampled are different measures. Monotonic rejections count only exact primary rejection; failed assemblies retain the primary and reject it for the current attempt.')
    mem=[]
    for path in sorted((OUT/'memory').glob('*.json')):
        if path.name.startswith('sequential-'):continue
        r=read(path);mem.append([r['method'],r['shape'],r['objects'],fmt(r['baseline_rss_bytes']/2**20),fmt(r['peak_rss_kib']/1024),fmt(r['traced_peak_bytes']/2**20),fmt(r['traced_retained_bytes']/2**20)])
    add('Isolated memory probes',['Method','Room','Objects','Baseline RSS MiB','Peak RSS MiB','Traced peak MiB','Traced retained MiB'],mem,'tracemalloc runs separately from timing. Retained Python allocations include the returned room and statistics and residual interpreter allocations. Primary RSS uses untraced generation; B candidate/index byte estimates omit shared coordinate objects.')
    release=[]
    for method in 'AB':
        path=OUT/'memory'/f'sequential-{method}.json'
        if path.exists():
            r=read(path)
            for row in r['rows']:
                release.append([method,row['seed'],fmt(r['baseline_rss_bytes']/2**20),
                                fmt(row['rss_after_generation']/2**20),fmt(row['rss_after_release']/2**20),
                                fmt(row['process_peak_kib']/1024)])
    if release:
        add('Sequential process memory',['Method','Seed','Initial RSS MiB','With result MiB','After release MiB','Lifetime peak MiB'],release,
            'Separately run three successive towers in each process and discard complete results before the next. Python allocator arenas may retain high-water memory after room and record objects are released.')
    vocab=read(OUT/'vocabulary.json')
    vocrows=[]
    for row in vocab:
        samples=row['repetitions'];vocrows.append([row['registered'],row['eligible'],row['distinct_shapes'],fmt(med([r['inventory_seconds'] for r in samples])*1000),fmt(med([r['eager_seconds'] for r in samples])*1000),fmt(med([r['lazy_seconds'] for r in samples])*1000),fmt(med([r['eager_partitions'] for r in samples])),fmt(med([r['lazy_partitions'] for r in samples]))])
    add('Synthetic vocabulary scaling',['Registered','Eligible','Distinct shapes','Inventory ms','Eager geometry ms','Lazy geometry ms','Eager partitions','Lazy partitions'],vocrows,
        'An isolated 21×21 room benchmark using 13 fixed offering draws and five deterministic repetitions. Inactive variants have zero demand; eligible variants split unit total selection weight. Physically identical variants share shape geometry and distinct variants introduce new rectangular shape families. Eager builds all eligible geometry, lazy builds elected geometry. This benchmark exercises mask erosion, reverse indices and inventory iteration only. It does not emulate complete A or B engines with artificial enum extensions.')
    diag=read(OUT/'diagnostics.json')
    diagnostics=[]
    for seed,level,rid in dict.fromkeys((r['tower'],r['floor'],r['room']) for r in diag):
        diagnostics.append([seed,level,rid or 'all',*[fmt(med([r['seconds'] for r in diag if (r['tower'],r['floor'],r['room'],r['method'])==(seed,level,rid,m)])) for m in 'AB']])
    add('Repeated diagnostic workloads',['Tower','Floor','Room','A median seconds','B median seconds'],diagnostics)
    profile_summary=OUT/'profile-summary.json'
    if all(Path(f'/tmp/placement-{m}-{w}.prof').exists() for m in 'AB' for w in ('tower','room')):
        profiles=[]
        for method in 'AB':
            for workload in ('tower','room'):
                p=Path(f'/tmp/placement-{method}-{workload}.prof')
                stat=pstats.Stats(str(p)).strip_dirs()
                for (file,line,name),(cc,nc,tt,ct,_) in sorted(getattr(stat,"stats").items(),key=lambda kv:kv[1][3],reverse=True):
                    if name in ('furnish_room','furnish','inspect','score','component','potential_seats','compile','commit','sample','demand_weights','grow_assembly','room_affordances','acquire','evaluate_poses','floor_run','decision_weights','_influence'):
                        profiles.append([method,workload,f'{file}:{name}',nc,fmt(tt),fmt(ct)])
        write(profile_summary,profiles)
    else:
        profiles=read(profile_summary)
    add('Profile call attribution',['Method','Workload','Function','Calls','Self seconds','Cumulative seconds'],profiles,
        'cProfile is separate from wall-time benchmarks. Tower profile covers the complete runner; floor_run and furnishing functions isolate generation from independent evaluation. Cumulative times overlap nested calls.')
    cal=read(OUT/'calibration.json.gz')
    add('Separate calibration records',['Method','Rooms','Objects','Capacities','Seconds'],[[m,len([r for r in cal if r['method']==m]),sum(r['objects'] for r in cal if r['method']==m),sum(sum(r['capacities']) for r in cal if r['method']==m),fmt(sum(r['seconds'] for r in cal if r['method']==m))] for m in 'AB'],
        'Calibration used independent synthetic geometry/seed combinations. All cases audited and settings were frozen before primary generation.')
    # Charts with consistent conditions.
    for xkey,xlabel in [('area','Interior tiles'),('objects','Objects')]:
        chart_parts.append(scatter(f'Room time versus {xlabel.lower()}',xlabel,'Seconds',{m:[(r[xkey],r['seconds']) for r in rooms[m]] for m in 'AB'},logy=True))
    chart_parts.append(scatter('B catalogue size versus room area','Tiles','Candidate records',{'B':[(r['area'],r['counts'].get('compiled',0)) for r in rooms['B'] if r['counts'].get('compiled',0)]},logy=True))
    chart_parts.append(scatter('B estimated catalogue storage','Candidate records','Shallow bytes',{'B':[(r['counts']['compiled'],r['counts'].get('candidate_bytes',0)+r['counts'].get('index_bytes',0)) for r in rooms['B'] if r['counts'].get('compiled',0)]},logx=True,logy=True))
    chart_parts.append(scatter('Eligible distinct-shape vocabulary scaling','Registered types','Geometry seconds',{mode:[(r['registered'],med([v[mode+'_seconds'] for v in r['repetitions']])) for r in vocab if r['distinct_shapes'] and r['eligible']==r['registered']] for mode in ('eager','lazy')},logy=True,lines=True))
    chart_parts.append(scatter('Exact inspector calls / committed object','Condition (A=1, B=2)','Inspections/object',{r['method']:[(i+1,r['counts']['inspections']/r['objects'])] for i,r in enumerate(operations)}))
    chart_parts.append(scatter('Rejection rate by occupied fraction','Occupied decile','Rejected fraction',{r['method']:[(i/10,r['occupancy'].get(f'reject_{i}',0)/r['occupancy'][f'attempt_{i}']) for i in range(10) if r['occupancy'].get(f'attempt_{i}',0)] for r in operations},lines=True))
    chart_parts.append(scatter('Paired tower generation','Seed index in locked order','Seconds',{m:[(i+1,t['seconds']) for i,t in enumerate(primary[m])] for m in 'AB'},lines=True))
    # Export a flat quantitative room record independent of graphics.
    with (OUT/'room-measurements.csv').open('w',newline='') as file:
        base_fields=['method','tower','level','rid','seed','area','degree','seconds','objects','acquisitions','occupied','ordinary','largest_empty','missing','secondary','unassociated_chairs','shelf_runs','densest_quadrant','compiled','validations']
        fields=base_fields+[f'{measure}_{activity}' for measure in ('intended','capacities','scores') for activity in ACTIVITIES]
        writer=csv.DictWriter(file,fieldnames=fields);writer.writeheader()
        for m,ts in primary.items():
            for t in ts:
                for f in t['floors']:
                    for r in f['rooms']:
                        csv_row={'method':m,'tower':t['tower'],'level':f['level'],**{k:r[k] for k in base_fields[3:-2]},'compiled':r['counts'].get('compiled',''),'validations':r['counts'].get('validations','')}
                        csv_row.update({f'{measure}_{activity}':r[measure][i] for measure in ('intended','capacities','scores') for i,activity in enumerate(ACTIVITIES)})
                        writer.writerow(csv_row)
    with (OUT/'floor-measurements.csv').open('w',newline='') as file:
        floor_writer=csv.writer(file)
        floor_writer.writerow(['method','tower','floor','seconds','room_count','tiles','objects','occupied','empty']+[f'capacity_{a}' for a in ACTIVITIES])
        for m,ts in primary.items():
            for t in ts:
                for f in t['floors']:
                    rs=f['rooms']
                    floor_writer.writerow([m,t['tower'],f['level'],f['seconds'],len(rs),sum(r['area'] for r in rs),sum(r['objects'] for r in rs),sum(r['occupied'] for r in rs),sum(not r['objects'] for r in rs)]+[sum(r['capacities'][i] for r in rs) for i in range(8)])
    # Compact interpretation, based on measured descriptive outcomes.
    a_total=sum(t['seconds'] for t in primary['A']);b_total=sum(t['seconds'] for t in primary['B'])
    a_objects=sum(r['objects'] for r in rooms['A']);b_objects=sum(r['objects'] for r in rooms['B'])
    a_coverage=sum(r['occupied'] for r in rooms['A'])/sum(r['area'] for r in rooms['A'])
    b_coverage=sum(r['occupied'] for r in rooms['B'])/sum(r['area'] for r in rooms['B'])
    a_cap=sum(sum(r['capacities']) for r in rooms['A']);b_cap=sum(sum(r['capacities']) for r in rooms['B'])
    interpretation=f'''## Interpretation and limitations

Across the matched towers, aggregate timed generation A/B is {a_total/b_total:.2f}×.
The measured complete medians are {med([t['seconds'] for t in primary['A']]):.3f} s and
{med([t['seconds'] for t in primary['B']]):.3f} s. A generates {a_objects:,} objects
and B generates {b_objects:,}, with aggregate footprint coverage {a_coverage:.1%}
and {b_coverage:.1%}. Across individual matched rooms, B takes less elapsed time in {sum(b['seconds']<a['seconds'] for a,b in pairs):,} of {len(pairs):,} cases. The number of physical objects differs in {sum(a['objects']!=b['objects'] for a,b in pairs):,} room pairs. Aggregate summed capacities are {a_cap:,} and {b_cap:,}.
These describe different physical layouts. The time per placed object
and comparable coverage/count strata help separate reduced local work from
changes in the amount of content. The matched rooms within five percentage points of equal coverage have an aggregate A/B local time ratio of {sum(a['seconds'] for a,b in pairs if abs(a['occupied']-b['occupied'])/a['area']<=.05)/sum(b['seconds'] for a,b in pairs if abs(a['occupied']-b['occupied'])/a['area']<=.05):.2f}. The inspector and component counters
measure actual search work on a matched tower independently of those timings.

B pays catalogue compilation and influence costs only for considered
kinds/sizes, retains reverse indices until room completion, and replaces
full hypothetical clearance scoring with bounded local fields. Its
monotonic policy sacrifices occasionally recoverable candidates. Size
selection, geometric preferences and assembly growth alter the physical
distribution as well as performance. Read the activity-specific capacities,
spatial descriptors and independent replications alongside the timing
tables. Neither the influence field nor aggregate capacity constitutes an
aesthetic objective. The human paired reviews must inform any production
decision. This is a small deterministic sample with architecture-level
dependence. The synthetic vocabulary results isolate mechanisms and cannot
predict full-engine performance with actual future furniture definitions.

The instrumented seed-42 run performs {operations[0]['counts'].get('inspections',0):,} A inspections and {operations[1]['counts'].get('inspections',0):,} B inspections, with {operations[0]['counts'].get('components',0):,} and {operations[1]['counts'].get('components',0):,} bitboard component calls. A's full hypothetical candidate scores number {operations[0]['counts'].get('complete_scores',0):,}; B's field sampling has a different meaning and its sampled weights are counted separately. At whole-cohort scale, B compiles on average {mean([r['counts'].get('compiled_kinds',0) for r in rooms['B']]):.2f} distinct physical kinds per room and excludes {bc['excluded']/max(1,bc['acquisitions']):.1f} candidate IDs per successful acquisition on average (including late-partition exclusions). This directly tests avoided work. The capacity changes by activity are shown separately in the activity table. Aggregate capacity can obscure changes in provision of particular facilities.

The mean clear-table-edge fraction is {mean([v for r in rooms['A'] for v in r['table_clear']]):.3f} in A and {mean([v for r in rooms['B'] for v in r['table_clear']]):.3f} in B; the largest ordinary empty component as a fraction of room area averages {mean([r['largest_empty']/r['area'] for r in rooms['A']]):.3f} and {mean([r['largest_empty']/r['area'] for r in rooms['B']]):.3f}. These quantities depend on the entire arrangement and physical density. Clear space, empty components and table-edge imbalance cannot distinguish intentional vacancy from incidental unused space. The paired density strata and graphical reviews are essential for interpreting these results.

The phase measurements include lightweight counters and clocks for B,
while detailed A search counts are captured in a separate instrumented
run. Python object memory estimates are shallow; traced allocation and
process RSS are complementary. Profiles and benchmarks use single-process,
single-threaded ordinary Python and the project dependency versions.
'''
    sections.append(interpretation)
    blocks.append('<h2>Interpretation and limitations</h2><p>'+escape(interpretation.split('\n\n',1)[1]).replace('\n\n','</p><p>')+'</p>')
    mapping=read(OUT/'mapping.json')
    mapping_rows=[]
    controlled=read(OUT/'synthetic.json.gz')
    for gallery,entries in mapping.items():
        for entry in entries:
            meta={k:v for k,v in entry.items() if k not in ('id','pair','side','method')}
            if 'shape' in entry:
                review_rooms=[next(r for r in controlled if r['shape']==entry['shape'] and r['scaled']==entry['scaled'] and r['method']==entry['method'])]
            else:
                t=read(OUT/'records'/f"{entry['method']}-{entry['tower']}-0.json.gz") if entry['variant']==0 else read(OUT/'records'/f"{entry['method']}-{entry['tower']}-{entry['level']}-1.json.gz")
                review_rooms=[r for f in t['floors'] if f['level']==entry['level'] for r in f['rooms'] if entry['room'] is None or r['rid']==entry['room']]
            mapping_rows.append([gallery,entry['pair'],entry['id'],entry['method'],json.dumps(meta,separators=(',',':')),
                                 '/'.join(fmt(sum(r['intended'][i] for r in review_rooms)) for i in range(8)),
                                 '/'.join(str(sum(r['capacities'][i] for r in review_rooms)) for i in range(8)),
                                 sum(r['objects'] for r in review_rooms),fmt(sum(r['seconds'] for r in review_rooms))])
    add('Reveal mapping and local measurements',['Gallery','Pair','Anonymous ID','Method','Case provenance','Intended (C/E/R/W/S/B/L/St)','Capacity (same order)','Objects','Local seconds'],mapping_rows)
    (OUT/'analysis.md').write_text('# Placement catalogue experiment — comparative analysis\n\n'+ '\n'.join(sections))
    css='body{font:15px/1.55 system-ui;background:#f7f5ed;color:#263d40;max-width:1500px;margin:auto;padding:25px}h1,h2{color:#274f51}p{max-width:110ch}.scroll{overflow:auto}table{border-collapse:collapse;background:#fffdf8;font-size:13px}td,th{border:1px solid #c9d0c9;padding:5px 8px;text-align:left}th{background:#dce6de}svg{width:100%;height:auto;max-width:760px;border:1px solid #c9d0c9}.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(450px,1fr));gap:12px}a{color:#286263}'
    (OUT/'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>Placement experiment reveal</title><style>'+css+'</style><h1>Placement catalogue experiment — reveal</h1><p>Open after all blind reviews. A is optimized incumbent; B is the placement catalogue engine.</p><p><a href="design.md">Locked design</a> · <a href="analysis.md">Written analysis</a> · <a href="room-measurements.csv">Room measurements CSV</a> · <a href="floor-measurements.csv">Floor measurements CSV</a> · <a href="mapping.json">Anonymous mapping JSON</a> · <a href="records/">Raw tower records</a> · <a href="synthetic.json.gz">Controlled cases</a> · <a href="vocabulary.json">Vocabulary scaling</a></p><div class="charts">'+''.join(chart_parts)+'</div>'+''.join(blocks)+'</html>')

if __name__=='__main__':main()
