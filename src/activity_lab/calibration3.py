"""Allocation-only calibration and generality sample; no furnishing."""
from dataclasses import asdict, replace
from math import exp, log
from statistics import mean
from time import perf_counter
from typing import Any

import numpy as np

from activity_lab.experiment import architecture
from activity_lab.experiment3 import Case3, graph_input, plan_case, graph_record, SETTINGS
from activity_lab.planning3 import analyze, Method3
from activity_lab.vocabulary import ALL_ACTIVITIES

CALIBRATION = ((7,8),(17,5),(53,3),(83,7))
GENERALITY = ((3,8),(13,7),(23,6),(33,5),(43,4),(53,2),(63,8),(73,6),(83,5),(93,3),(103,2),(113,7))


def allocation_summary(matrix: dict[int,dict[str,float]], exposure: list[float], areas: list[int],
                       adjacency: Any) -> dict[str,Any]:
    m = np.array([[row[a] for a in ALL_ACTIVITIES] for row in matrix.values()])
    totals = m.sum(axis=0)
    norm = m/totals
    loads = m.sum(axis=1)
    expected = sum(loads)*np.array(areas)/sum(areas)
    pairs = ((0,1),(4,5),(2,3),(7,0))
    return {'weighted_exposure':(norm.T@exposure).tolist(),
            'effective_rooms':[exp(-sum(float(p)*log(float(p)) for p in v if p>0)) for v in norm.T],
            'adjacent_mass':[float(norm[:,i]@adjacency@norm[:,j]) for i,j in pairs],
            'empty_rooms':int(sum(loads==0)), 'max_density_ratio':float(max(loads/expected)),
            'load_density_sd':float(np.std(loads/expected))}


def run(calibrate: bool) -> dict[str,Any]:
    rows: list[dict[str,Any]] = []
    graphs = {}
    options = {'default':SETTINGS}
    if calibrate:
        options.update({'weak_exposure':replace(SETTINGS,beta=2.),'weak_adjacency':replace(SETTINGS,adjacency=1.),
                        'no_crowding':replace(SETTINGS,crowding=0.),'short':replace(SETTINGS,sweeps=8),
                        'long':replace(SETTINGS,sweeps=48),'warm':replace(SETTINGS,final_temperature=1.),
                        'weak_traffic':replace(SETTINGS,traffic=1.5)})
    for s,f in (CALIBRATION if calibrate else GENERALITY):
        g = graph_input(architecture(s,f).floor.analysis)
        analysis = analyze(g)
        graphs[f'{s}-{f}'] = graph_record(g,analysis)
        for seed in range(710,713) if calibrate else range(810,813):
            for label,settings in options.items():
                for method in Method3:
                    if label!='default' and method not in {'weak_exposure':(Method3.H,), 'weak_adjacency':(Method3.H2,Method3.I2),
                        'no_crowding':(Method3.I,), 'short':(Method3.I,Method3.K), 'long':(Method3.I,Method3.K), 'warm':(Method3.I,Method3.K),'weak_traffic':(Method3.K,)}[label]:
                        continue
                    start = perf_counter()
                    result,evidence,plan = plan_case(g,analysis,Case3(s,f,method,seed),settings)
                    rows.append({'architecture':f'{s}-{f}','seed':seed,'settings':label,'method':method.value,
                        'seconds':perf_counter()-start,'initial_seconds':plan.initial_seconds,'optimization_seconds':plan.optimization_seconds,
                        'traffic_seconds':plan.traffic_seconds,'accepted':plan.accepted,'proposals':plan.proposals,
                        'concentrations':len(evidence['concentrations']), 'matrix':result.matrix,
                        **allocation_summary(result.matrix,analysis.exposure.tolist(),analysis.areas.tolist(),analysis.adjacency)})
    return {'settings':{k:asdict(v) for k,v in options.items()},'graphs':graphs,'cases':rows}
