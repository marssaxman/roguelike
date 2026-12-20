"""Independent metrics and matched descriptive analysis for experiment four."""
from collections import defaultdict, Counter
from statistics import mean, median, quantiles
from time import perf_counter
from typing import Any

import numpy as np

from activity_lab.calibration3 import CALIBRATION, GENERALITY, allocation_summary
from activity_lab.experiment import architecture, canonical
from activity_lab.experiment2 import ALLOCATION_SEEDS
from activity_lab.experiment4 import Case4, METHODS, case_from, plan
from activity_lab.experiment3 import graph_input, graph_record
from activity_lab.observations3 import independent
from activity_lab.observations2 import across_seed_variation
from activity_lab.planning3 import analyze, RELATIONSHIPS
from activity_lab.planning4 import distance_kernel
from activity_lab.report2 import density_bins, furnishing_replication
from activity_lab.report3 import add_distribution_metrics, selected_metrics
from activity_lab.vocabulary import ALL_ACTIVITIES, CAPACITY_FIELDS

COMPARISONS = (('H','H2'),('H','H3'),('H2','H3'),('J','H3'))


def affinity_summary(diag: dict[str,Any], assignments: list[int]) -> dict[str,Any]:
    m = np.asarray(diag['bonuses'],dtype=float)
    variation = np.ptp(m,axis=1)
    return {'candidate_bonus_quantiles':np.quantile(m,[0,.25,.5,.75,.9,.95,1]).tolist(),
            'range_quantiles':np.quantile(variation,[0,.25,.5,.75,.9,1]).tolist(),
            'bonus_mean':float(m.mean()),'range_mean':float(variation.mean()),
            'saturated_fraction':float((m>=1.8).mean()),'zero_fraction':float((m==0).mean()),
            'changed_without_affinity':sum(assignments[i]!=d for i,d in zip(diag['order'],diag['without_affinity'])),
            'units':len(assignments)}


def vacancy(record: dict[str,Any], graph: Any, a: Any) -> dict[str,Any]:
    rows = []
    for i,rid in enumerate(a.rooms):
        r = record['rooms'][str(rid)]
        if r['placements']:
            continue
        total = sum(r['intended']); stop = r['stop']
        role = []
        if rid==graph.arrival: role.append('arrival')
        if rid==graph.stair: role.append('stair')
        if len(graph.neighbors[rid])==1: role.append('dead end')
        if len(graph.neighbors[rid])>=2: role.append('through-capable')
        if a.stair_probability[i]==1 and rid not in (graph.arrival,graph.stair): role.append('mandatory through')
        if len(graph.neighbors[rid])>=3: role.append('junction')
        category = 'no demand' if total==0 else 'negligible demand' if total<.1 else 'appreciable immediate STOP' if 'stop' in stop.lower() and 'feasible' not in stop.lower() else 'appreciable other termination'
        rows.append({'room':rid,'area':graph.areas[rid],'roles':role,'total':total,'intended':r['intended'],
                     'principal':[name for name,value in zip(ALL_ACTIVITIES,r['intended']) if value==max(r['intended']) and value>0],
                     'termination':stop,'placed_before_termination':len(r['placements']),'category':category})
    return {'rooms':rows,'area':sum(r['area'] for r in rows),'counts':dict(Counter(r['category'] for r in rows))}


def relationships(record: dict[str,Any], analysis: Any, stats: dict[str,Any]) -> list[dict[str,Any]]:
    intent = np.array([record['rooms'][str(r)]['intended'] for r in analysis.rooms]); cap = np.array([[record['rooms'][str(r)]['realized'][f] for f in CAPACITY_FIELDS] for r in analysis.rooms])
    output = []
    for (a,b),journey in zip(RELATIONSHIPS,stats['household_journeys']):
        x,y = ALL_ACTIVITIES.index(a),ALL_ACTIVITIES.index(b)
        def bands(matrix: Any) -> list[float] | None:
            weights = matrix[:,x,None]*matrix[None,:,y]; total = weights.sum()
            if not total: return None
            d = analysis.distances
            return [float(weights[d==i].sum()/total) if i<3 else float(weights[d>=3].sum()/total) for i in range(4)]
        trips = journey['trips']
        output.append({'source':a,'target':b,'intended_bands':bands(intent),'realized_all_pairs_bands':bands(cap),
            'intended_coexistence_rooms':int(np.sum((intent[:,x]>0)&(intent[:,y]>0))),
            'realized_coexistence_rooms':int(np.sum((cap[:,x]>0)&(cap[:,y]>0))),
            'realized_nearest_capacity_bands':[sum(t['capacity'] for t in trips if (t['graph_steps']==i if i<3 else t['graph_steps']>=3)) for i in range(4)],
            'missing_source':journey['missing_source'],'missing_target':journey['missing_target'],
            'unreachable_capacity':journey['unreachable_capacity']})
    return output


def observe(data: dict[str,Any]) -> dict[str,Any]:
    records = data['cases']; floors = {arch:architecture(*arch).floor for arch in sorted({(r['case']['tower_seed'],r['case']['floor']) for r in records.values()})}
    graphs = {arch:graph_input(f.analysis) for arch,f in floors.items()}; analyses = {arch:analyze(g) for arch,g in graphs.items()}; kernels = {arch:distance_kernel(a) for arch,a in analyses.items()}
    stats = {}
    for key,record in records.items():
        c = case_from(record); arch = c.tower_seed,c.floor; g,a = graphs[arch],analyses[arch]
        allocation,evidence,_,diag = plan(g,a,kernels[arch],c)
        assert canonical(evidence)==record['plan'] and canonical(diag)==data['diagnostics'][key]
        s = independent(floors[arch],record,g,a,c.allocation_seed==ALLOCATION_SEEDS[0] and not c.furnishing_variant,verified_allocation=(c.base.base,allocation))
        s['vacancy'] = vacancy(record,g,a); s['relationship_bands'] = relationships(record,a,s)
        if diag:
            s['affinity'] = affinity_summary(canonical(diag),record['plan']['assignments'])
        stats[key]=s
    return {'cases':stats,'across_seeds':across_seed_variation(floors,records,stats),'density_bins':density_bins(records,stats),
            'repeated_room_presence':add_distribution_metrics(records,stats)}


def metrics(s: dict[str,Any]) -> dict[str,float|None]:
    m = selected_metrics(s)
    m['vacant area fraction'] = s['vacancy']['area']/s['area']
    m['appreciable immediate STOP rooms'] = s['vacancy']['counts'].get('appreciable immediate STOP',0)
    m['stair alternative available'] = float(s['interruption']['stair']['avoiding_steps'] is not None)
    for r in s['relationship_bands']:
        name = r['source']+' to '+r['target']
        m[name+' realized coexistence rooms'] = r['realized_coexistence_rooms']
        m[name+' intended coexistence rooms'] = r['intended_coexistence_rooms']
        for i,v in enumerate(r['realized_nearest_capacity_bands']):
            m[f'{name} nearest share {i}'+('+' if i==3 else '')] = v/sum(r['realized_nearest_capacity_bands']) if sum(r['realized_nearest_capacity_bands']) else None
    return m


def paired(records: dict[str,Any], stats: dict[str,Any]) -> list[dict[str,Any]]:
    groups: dict[tuple[int,int,int,int],dict[str,str]] = defaultdict(dict)
    for key,r in records.items():
        c = r['case']; groups[c['tower_seed'],c['floor'],c['allocation_seed'],c['furnishing_variant']][c['method']]=key
    out=[]
    for a,b in COMPARISONS:
        for arch in [None,*sorted({g[:2] for g in groups})]:
            values: dict[str,list[float]] = defaultdict(list); same_density: dict[str,list[float]] = defaultdict(list); count=0
            for g,keys in groups.items():
                if arch is not None and g[:2]!=arch: continue
                assert set(keys)==set(METHODS)
                x,y=stats[keys[a]],stats[keys[b]]; count+=1
                xm,ym=metrics(x),metrics(y)
                for k,v in xm.items():
                    w=ym[k]
                    if v is None or w is None: continue
                    values[k].append(w-v)
                    if abs(x['coverage']-y['coverage'])<=.05: same_density[k].append(w-v)
            for k,ds in values.items():
                q=quantiles(ds,n=4,method='inclusive') if len(ds)>=4 else [min(ds),median(ds),max(ds)]
                out.append({'control':a,'method':b,'architecture':arch,'metric':k,'matched':count,'present_pairs':len(ds),'mean_delta':mean(ds),'median_delta':median(ds),'iqr':[q[0],q[2]],'lower':sum(d<-1e-12 for d in ds),'same':sum(abs(d)<=1e-12 for d in ds),'higher':sum(d>1e-12 for d in ds),'similar_density_pairs':len(same_density[k]),'similar_density_mean_delta':mean(same_density[k]) if same_density[k] else None})
    return out


def compare_layouts(primary: dict[str,Any], replica: dict[str,Any]) -> dict[str,Any]:
    matches=[]; local=[]
    for key,r in primary['cases'].items():
        c=case_from(r)
        if c.method!='H3': continue
        for m in ('H','H2','J'):
            other=primary['cases'][key.rsplit('-',1)[0]+'-'+m]
            assert r['plan']['concentrations']==other['plan']['concentrations']
            assert all(room['room_seed']==other['rooms'][rid]['room_seed'] for rid,room in r['rooms'].items())
            if m=='H2':
                assert primary['diagnostics'][key]['order']==primary['diagnostics'][key.rsplit('-',1)[0]+'-H2']['order']
            matches.append({'case':key,'control':m,'same_assignments':sum(a==b for a,b in zip(r['plan']['assignments'],other['plan']['assignments'])),
                'units':len(r['plan']['assignments']),'same_room_layouts':sum(v['placements']==other['rooms'][rid]['placements'] for rid,v in r['rooms'].items()),'rooms':len(r['rooms'])})
    for key,r in replica['cases'].items():
        c=case_from(r); base=primary['cases'][Case4(c.tower_seed,c.floor,c.method,c.allocation_seed).key]
        assert r['plan']==base['plan']
        for rid,v in r['rooms'].items():
            u=base['rooms'][rid]; assert u['intended']==v['intended'] and u['room_seed']!=v['room_seed']
            local.append({'case':key,'room':rid,'total':sum(v['intended']),'primary_empty':not u['placements'],'replica_empty':not v['placements'],'primary_stop':u['stop'],'replica_stop':v['stop'],'same_layout':u['placements']==v['placements']})
    return {'planner_matches':matches,'local_seed_rooms':local}


def analyze_all(primary: dict[str,Any], replica: dict[str,Any]) -> dict[str,Any]:
    first,second=observe(primary),observe(replica)
    return {'primary':first,'replication':second,'paired_primary':paired(primary['cases'],first['cases']),
            'paired_replication':paired(replica['cases'],second['cases']),**compare_layouts(primary,replica),
            'furnishing_replications':furnishing_replication(primary['cases'],replica['cases'],first['cases'],second['cases'])}


def allocation_runs(calibration: bool) -> dict[str,Any]:
    results=[]; graphs={}
    for s,f in (CALIBRATION if calibration else GENERALITY):
        graph=graph_input(architecture(s,f).floor.analysis); a=analyze(graph); graphs[f'{s}-{f}']=graph_record(graph,a)
        for seed in (range(710,713) if calibration else range(810,813)):
            options=[('default',m,2.,1.) for m in METHODS]
            if calibration: options += [('lambda1','H3',1.,1.),('lambda4','H3',4.,1.),('double saturation','H3',2.,2.)]
            for label,method,scale,saturation in options:
                kernel=distance_kernel(a,scale); c=Case4(s,f,method,seed)
                result,evidence,timing,diag=plan(graph,a,kernel,c,saturation=saturation)
                results.append({'architecture':f'{s}-{f}','seed':seed,'settings':label,'method':method,'concentrations':len(evidence['assignments']),
                    'matrix':result.matrix,'assignments':evidence['assignments'],'seconds':timing['planning_seconds'],
                    'affinity':affinity_summary(canonical(diag),list(evidence['assignments'])) if diag else None,
                    **allocation_summary(result.matrix,a.exposure.tolist(),a.areas.tolist(),a.adjacency)})
    return {'cases':results,'graphs':graphs}


def benchmark() -> dict[str,Any]:
    from activity_lab.experiment2 import ARCHITECTURES
    rows=[]; graph_rows=[]
    for s,f in (*ARCHITECTURES,*GENERALITY):
        graph=graph_input(architecture(s,f).floor.analysis); a=analyze(graph); kernel=distance_kernel(a)
        for repeat in range(10):
            start=perf_counter(); a=analyze(graph); graph_seconds=perf_counter()-start
            start=perf_counter(); kernel=distance_kernel(a); kernel_seconds=perf_counter()-start
            graph_rows.append({'architecture':[s,f],'rooms':len(a.rooms),'graph_seconds':graph_seconds,'kernel_seconds':kernel_seconds})
        for seed in ALLOCATION_SEEDS:
            for m in METHODS:
                c=Case4(s,f,m,seed)
                for repeat in range(3 if m=='J' else 12):
                    _,e,t,_=plan(graph,a,kernel,c,diagnostics=False)
                    rows.append({'architecture':[s,f],'rooms':len(a.rooms),'seed':seed,'method':m,'units':len(e['assignments']),**t})
    return {'cases':rows,'graphs':graph_rows}
