"""Independent cohort analysis, paired effects and historical F verification."""
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, quantiles
from time import perf_counter
from typing import Any

from activity_lab.experiment import architecture, canonical
from activity_lab.experiment2 import read_record, ALLOCATION_SEEDS
from activity_lab.experiment3 import graph_input, case_from, plan_case, REVIEW
from activity_lab.observations2 import across_seed_variation, entropy, audit_case
from activity_lab.vocabulary import ALL_ACTIVITIES, CAPACITY_FIELDS
from math import exp
from activity_lab.observations3 import independent
from activity_lab.planning3 import analyze, Method3
from activity_lab.report2 import density_bins, furnishing_replication

COMPARISONS = (('F','H'),('H','H2'),('H','I'),('H2','I2'),('I','I2'),('I2','J'),('J','K'))


def check_reference(records: dict[str,Any]) -> int:
    hist = read_record(Path('experiments/activity-2/reveal/primary.json.gz'))['cases']
    hist.update(read_record(Path('experiments/activity-2/reveal/replication.json.gz'))['cases'])
    matched = 0
    for key,record in records.items():
        if record['case']['method']!='F' or key not in hist:
            continue
        before = hist[key]
        for k in ('totals','floor_fingerprint','draws','quantities'):
            if before[k]!=record[k]:
                raise AssertionError('Historical F allocation differs')
        for rid,room in record['rooms'].items():
            if any(v!=before['rooms'][rid][k] for k,v in room.items() if k!='seconds'):
                raise AssertionError('Historical F room differs')
        matched += 1
    return matched


def verify_matching(primary: dict[str,Any], replica: dict[str,Any]) -> None:
    groups: dict[tuple[int,int,int,int],list[dict[str,Any]]] = defaultdict(list)
    records = {**primary['cases'],**replica['cases']}
    for record in records.values():
        c = record['case']
        group_key = (c['tower_seed'],c['floor'],c['allocation_seed'],c['furnishing_variant'])
        groups[group_key].append(record)
    for group in groups.values():
        if {r['case']['method'] for r in group} != {m.value for m in Method3}:
            raise AssertionError('Matched cohort incomplete')
        first = group[0]
        for record in group:
            if any(record[k]!=first[k] for k in ('totals','floor_fingerprint','draws','quantities')) or record['plan']['concentrations']!=first['plan']['concentrations']:
                raise AssertionError('Matched concentrations or architecture differ')
            if any(room['room_seed']!=first['rooms'][rid]['room_seed'] for rid,room in record['rooms'].items()):
                raise AssertionError('Matched local seeds differ')
    for r in replica['cases'].values():
        c = case_from(r)
        base = primary['cases'][type(c)(c.tower_seed,c.floor,c.method,c.allocation_seed).key]
        if r['plan']!=base['plan'] or any(room['intended']!=base['rooms'][rid]['intended'] or room['room_seed']==base['rooms'][rid]['room_seed'] for rid,room in r['rooms'].items()):
            raise AssertionError('Replication changed plan or retained local seed')


def observe(records: dict[str,Any]) -> dict[str,Any]:
    start = perf_counter()
    floors = {arch:architecture(*arch).floor for arch in sorted({(r['case']['tower_seed'],r['case']['floor']) for r in records.values()})}
    graphs = {arch:graph_input(f.analysis) for arch,f in floors.items()}
    analyses = {arch:analyze(g) for arch,g in graphs.items()}
    result = {}
    for i,(key,record) in enumerate(records.items(),1):
        c = case_from(record)
        arch = c.tower_seed,c.floor
        result[key] = independent(floors[arch],record,graphs[arch],analyses[arch],
                                  arch in REVIEW and c.allocation_seed==ALLOCATION_SEEDS[0] and not c.furnishing_variant)
        if i%20==0 or i==len(records):
            print(f'Independently measured {i}/{len(records)} floors ({perf_counter()-start:.1f}s)',flush=True)
    return {'cases':result,'across_seeds':across_seed_variation(floors,records,result),
            'density_bins':density_bins(records,result),'seconds':perf_counter()-start}


def add_distribution_metrics(records: dict[str,Any], stats: dict[str,Any]) -> list[dict[str,Any]]:
    """Capacity concentration and repeated room identity, without naming room types."""
    groups: dict[tuple[int,int,str,int],list[dict[str,Any]]] = defaultdict(list)
    for key,record in records.items():
        rows = record['rooms']
        vectors = [[float(room['realized'][f]) for f in CAPACITY_FIELDS] for room in rows.values()]
        intents = [room['intended'] for room in rows.values()]
        stats[key]['realized_distribution'] = {
            'effective_rooms':[exp(entropy(v)) if sum(v) else 0. for v in zip(*vectors)],
            'mean_dominance':mean(max(v)/sum(v) for v in vectors if sum(v)) if any(map(sum,vectors)) else None,
            'mean_intended_dominance':mean(max(v)/sum(v) for v in intents if sum(v)) if any(map(sum,intents)) else None,
        }
        c = record['case']
        if not c['furnishing_variant']:
            for rid,room in rows.items():
                groups[c['tower_seed'],c['floor'],c['method'],int(rid)].append(room)
    return [{'architecture':[s,f],'method':m,'room':rid,'runs':len(values),
             'intended_presence':[sum(r['intended'][i]>0 for r in values) for i in range(8)],
             'realized_presence':[sum(r['realized'][field]>0 for r in values) for field in CAPACITY_FIELDS]}
            for (s,f,m,rid),values in sorted(groups.items())]


def selected_metrics(s: dict[str,Any]) -> dict[str,float|None]:
    m: dict[str,float|None] = {'coverage':s['coverage'],'empty room fraction':s['empty_rooms']/s['rooms'],
        'inventory similarity':s['variety']['full_inventory']['similarity'] if s['variety']['full_inventory']['pairs'] else None,
        'activity similarity':s['variety']['full_activity']['similarity'] if s['variety']['full_activity']['pairs'] else None,
        'destinations requiring private transit':s['interruption']['required_fraction'],
        'private intermediate stair rooms':len(s['interruption']['stair']['private_intermediate']),
        'private stair endpoints':len(s['interruption']['stair']['private_endpoints']),
        'stair detour (if available)':s['interruption']['stair']['detour']}
    from activity_lab.vocabulary import ALL_ACTIVITIES
    for i,a in enumerate(ALL_ACTIVITIES):
        m[f'{a} intended exposure'] = s['architecture_exposure']['intended'][i]
        m[f'{a} realized exposure'] = s['architecture_exposure']['realized'][i]
        m[f'{a} capacity per 100 tiles'] = 100*s['capacities'][i]/s['area']
        m[f'{a} effective rooms'] = s['allocation']['per_activity'][a]['effective_rooms']
        m[f'{a} realized effective rooms'] = s['realized_distribution']['effective_rooms'][i] if s['capacities'][i] else None
    m['mean realized dominance'] = s['realized_distribution']['mean_dominance']
    m['mean intended dominance'] = s['realized_distribution']['mean_intended_dominance']
    for j in s['household_journeys']:
        name = j['source']+' to '+j['target']
        m[name+' tile steps'] = j['mean_steps']
        m[name+' graph steps'] = j['mean_graph_steps']
        m[name+' intrusive capacity fraction'] = j['intrusive_capacity']/max(1,j['source_capacity']) if j['mean_steps'] is not None else None
    for j in s['planned_relationships']:
        m[j['source']+' to '+j['target']+' planned all-pairs graph distance'] = j['mean_graph_distance']
    return m


def paired(records: dict[str,Any], stats: dict[str,Any]) -> list[dict[str,Any]]:
    groups: dict[tuple[int,int,int,int],dict[str,str]] = defaultdict(dict)
    for key,r in records.items():
        c = r['case']
        groups[c['tower_seed'],c['floor'],c['allocation_seed'],c['furnishing_variant']][c['method']] = key
    out = []
    for a,b in COMPARISONS:
        for arch in [None,*sorted({g[:2] for g in groups})]:
            values: dict[str,list[float]] = defaultdict(list)
            stable_density: dict[str,list[float]] = defaultdict(list)
            counts = 0
            for g,keys in groups.items():
                if arch is not None and g[:2]!=arch:
                    continue
                x,y = stats[keys[a]],stats[keys[b]]
                counts += 1
                xm,ym = selected_metrics(x),selected_metrics(y)
                for name,first in xm.items():
                    second = ym[name]
                    if first is not None and second is not None:
                        difference = second-first
                        values[name].append(difference)
                        if abs(x['coverage']-y['coverage'])<=.05:
                            stable_density[name].append(difference)
            for name,deltas in values.items():
                lo,hi = (min(deltas),max(deltas)) if len(deltas)<4 else (quantiles(deltas,n=4,method='inclusive')[0],quantiles(deltas,n=4,method='inclusive')[2])
                out.append({'control':a,'method':b,'architecture':arch,'metric':name,'matched':counts,'present_pairs':len(deltas),
                            'mean_delta':mean(deltas),'median_delta':median(deltas),'iqr':[lo,hi],
                            'lower':sum(d<-1e-12 for d in deltas),'same':sum(abs(d)<=1e-12 for d in deltas),'higher':sum(d>1e-12 for d in deltas),
                            'similar_density_pairs':len(stable_density[name]),'similar_density_mean_delta':mean(stable_density[name]) if stable_density[name] else None})
    return out


def analyze_all(primary: dict[str,Any], replica: dict[str,Any]) -> dict[str,Any]:
    verify_matching(primary,replica)
    matched = check_reference({**primary['cases'],**replica['cases']})
    first,second = observe(primary['cases']),observe(replica['cases'])
    first['repeated_room_presence'] = add_distribution_metrics(primary['cases'],first['cases'])
    second['repeated_room_presence'] = add_distribution_metrics(replica['cases'],second['cases'])
    return {'primary':first,'replication':second,'historical_exact':matched,
        'paired_primary':paired(primary['cases'],first['cases']),'paired_replication':paired(replica['cases'],second['cases']),
        'furnishing_replications':furnishing_replication(primary['cases'],replica['cases'],first['cases'],second['cases'])}


def verify_all(primary: dict[str,Any], replica: dict[str,Any]) -> None:
    verify_matching(primary,replica)
    matched = check_reference({**primary['cases'],**replica['cases']})
    # Re-run the planner for every matched case independent of saved furnishing.
    from activity_lab.experiment import canonical
    records = {**primary['cases'],**replica['cases']}
    floors = {arch:architecture(*arch).floor for arch in sorted({(r['case']['tower_seed'],r['case']['floor']) for r in records.values()})}
    graphs = {arch:graph_input(floor.analysis) for arch,floor in floors.items()}
    analyses = {arch:analyze(g) for arch,g in graphs.items()}
    for record in records.values():
        c = case_from(record)
        arch = c.tower_seed,c.floor
        allocation,evidence,_ = plan_case(graphs[arch],analyses[arch],c)
        if canonical(evidence)!=record['plan'] or any(list(row.values())!=record['rooms'][str(r)]['intended'] for r,row in allocation.matrix.items()):
            raise AssertionError('Deterministic planner replay differs')
        audit = audit_case(floors[arch],record,case=c.base,allocation=allocation)
        if any(audit[k] for k in ('local_failures','isolated_unoccupied','floor_isolated_unoccupied','floor_missing_endpoints')):
            raise AssertionError('Independent physical audit failed')
    print(f'All {len(records)} plans replayed and physical floors audited; {matched} historical F cases matched.',flush=True)
