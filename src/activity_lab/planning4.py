"""Distance affinity lottery. Inputs are exclusively experiment-three graph data."""
from collections.abc import Mapping
from dataclasses import dataclass
from math import isclose
from time import perf_counter

import numpy as np
from numpy.random import Generator

from activity_lab.allocation import select
from activity_lab.planning3 import Array, Concentration, GraphAnalysis, PREFERENCES, RELATIONSHIPS, Settings


@dataclass(frozen=True)
class SequentialResult:
    matrix: dict[int,dict[str,float]]
    assignments: tuple[int,...]
    order: tuple[int,...]
    bonuses: tuple[tuple[float,...],...]
    without_affinity: tuple[int,...]
    seconds: float


def distance_kernel(graph: GraphAnalysis, scale: float = 2.) -> Array:
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError('Distance scale must be positive')
    return np.asarray(np.exp(-graph.distances/scale),dtype=float)


def sequential(graph: GraphAnalysis, totals: Mapping[str,float], units: tuple[Concentration,...],
               order_rng: Generator, kernel: Array, settings: Settings = Settings(),
               saturation: float = 1., diagnostics: bool = True) -> SequentialResult:
    """H2's exact sequential lottery with its adjacency operator supplied by caller.

    H2 uses graph.adjacency; H3 uses exp(-distance/2), including the diagonal.
    Aggregate final assignments in original concentration order as before.
    """
    start = perf_counter()
    if saturation <= 0 or not np.isfinite(saturation):
        raise ValueError('Saturation scale must be positive')
    names = tuple(totals)
    n = len(graph.rooms)
    a = np.array([names.index(u.activity) for u in units],dtype=int)
    mass = np.array([u.amount for u in units],dtype=float)
    total = float(mass.sum())
    typical = (total/n if total else 1.)*saturation
    prefs = np.array([PREFERENCES.get(name,0.) for name in names])
    pairs = [(names.index(x),names.index(y)) for x,y in RELATIONSHIPS if x in names and y in names]
    related = [[j if i==k else k for k,j in pairs if i in (k,j)] for i in range(len(names))]
    base = graph.areas[:,None]*np.exp(settings.beta*graph.exposure[:,None]*prefs[None,:])
    loads = np.zeros((n,len(names)))
    chosen = np.zeros(len(units),dtype=int)
    order = tuple(map(int,order_rng.permutation(len(units))))
    bonuses = []
    without = []
    for i in order:
        weights = base[:,a[i]]
        bonus = np.zeros(n)
        if related[a[i]]:
            nearby = kernel @ loads[:,related[a[i]]].sum(axis=1)
            bonus = settings.adjacency*nearby/(typical+nearby)
            weights = weights*np.exp(bonus)
        chosen[i] = select(weights.tolist(),units[i].quantile)
        if diagnostics:
            bonuses.append(tuple(map(float,bonus)))
            without.append(graph.rooms[select(base[:,a[i]].tolist(),units[i].quantile)])
        loads[chosen[i],a[i]] += mass[i]
    matrix = {r:{name:0. for name in names} for r in graph.rooms}
    for unit,destination in zip(units,chosen):
        matrix[graph.rooms[destination]][unit.activity] += unit.amount
    for name,quantity in totals.items():
        if not isclose(sum(row[name] for row in matrix.values()),quantity,rel_tol=1e-12,abs_tol=1e-12):
            raise ArithmeticError('Demand conservation failed')
    return SequentialResult(matrix,tuple(graph.rooms[i] for i in chosen),order,tuple(bonuses),tuple(without),perf_counter()-start)
