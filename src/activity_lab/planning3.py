"""Graph-only concentration allocation. No architecture or furnishing imports."""
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from math import isclose, log
from time import perf_counter

import numpy as np
from numpy.typing import NDArray
from numpy.random import Generator

from activity_lab.allocation import select

Array = NDArray[np.float64]
PREFERENCES = dict(zip(('cooking','eating','reading','writing','sleeping','bathing','lounging','storage'),
                       (0., .4, -.4, -.2, -.7, -1., .2, 0.)))
PRIVACY_ACTIVITIES = ('sleeping','bathing')
RELATIONSHIPS = (('cooking','eating'), ('sleeping','bathing'), ('reading','writing'), ('storage','cooking'))


class Method3(str, Enum):
    F = 'F'
    H = 'H'
    H2 = 'H2'
    I = 'I'
    I2 = 'I2'
    J = 'J'
    K = 'K'


@dataclass(frozen=True)
class RoomGraph:
    areas: Mapping[int, int]
    neighbors: Mapping[int, tuple[int, ...]]
    arrival: int
    stair: int


@dataclass(frozen=True)
class GraphAnalysis:
    rooms: tuple[int, ...]
    areas: Array
    adjacency: Array
    distances: Array
    transit: Array  # source, destination, intermediate vertex probability
    betweenness: Array
    stair_probability: Array
    exposure: Array
    seconds: float


def analyze(graph: RoomGraph) -> GraphAnalysis:
    start = perf_counter()
    rooms = tuple(sorted(graph.areas))
    n = len(rooms)
    if not n or any(graph.areas[r] <= 0 for r in rooms) or set(graph.neighbors) != set(rooms):
        raise ValueError('Invalid room graph')
    index = {r:i for i,r in enumerate(rooms)}
    adj = np.zeros((n,n))
    for r in rooms:
        for s in graph.neighbors[r]:
            adj[index[r],index[s]] = 1
    if not np.array_equal(adj, adj.T) or np.any(np.diag(adj)):
        raise ValueError('Expected undirected graph without loops')
    distances = np.full((n,n), np.inf)
    paths = np.zeros((n,n))
    neighbors = [np.flatnonzero(row).tolist() for row in adj]
    for s in range(n):
        distances[s,s] = 0
        paths[s,s] = 1
        pending = deque([s])
        while pending:
            u = pending.popleft()
            for v in neighbors[u]:
                if np.isinf(distances[s,v]):
                    distances[s,v] = distances[s,u]+1
                    pending.append(v)
                if distances[s,v] == distances[s,u]+1:
                    paths[s,v] += paths[s,u]
    if not np.isfinite(distances).all():
        raise ValueError('Room graph must be connected')
    # A shortest path through v factors into shortest paths to/from v.
    transit = np.zeros((n,n,n))
    for v in range(n):
        on_path = distances[:,v,None]+distances[v,None,:] == distances
        transit[:,:,v] = np.where(on_path, paths[:,v,None]*paths[v,None,:]/paths, 0)
        transit[v,:,v] = 0
        transit[:,v,v] = 0
    between = transit.sum(axis=(0,1))/max(1,n*(n-1))
    a,b = index[graph.arrival],index[graph.stair]
    stair = transit[a,b].copy()
    stair[a] = stair[b] = 1
    return GraphAnalysis(rooms,np.array([graph.areas[r] for r in rooms],dtype=float),adj,distances,transit,
                         between,stair,(between+stair)/2,perf_counter()-start)


@dataclass(frozen=True)
class Concentration:
    activity: str
    amount: float
    quantile: float


def concentrations(totals: Mapping[str,float], rng: Generator, q: float = .25) -> tuple[Concentration,...]:
    """Capture F's interleaved fraction and room-selection stream exactly."""
    if not np.isfinite(q) or q <= 0:
        raise ValueError('Invalid remainder threshold increment')
    units = []
    for activity,total in totals.items():
        remaining = total
        if not np.isfinite(total) or total < 0:
            raise ValueError('Invalid demand')
        for _ in range(127):
            if remaining <= q/2:
                break
            amount = remaining*float(rng.random())
            if amount > 0:
                units.append(Concentration(activity,amount,float(rng.random())))
                remaining -= amount
        if remaining > 0:
            units.append(Concentration(activity,remaining,float(rng.random())))
    return tuple(units)


@dataclass(frozen=True)
class Settings:
    beta: float = 4.
    adjacency: float = 2.
    crowding: float = .45
    journey_scale: float = 2.
    traffic: float = 8.
    sweeps: int = 24
    start_temperature: float = 1.2
    final_temperature: float = .65


@dataclass(frozen=True)
class Plan:
    matrix: dict[int,dict[str,float]]
    assignments: tuple[int,...]
    initial_seconds: float
    optimization_seconds: float
    traffic_seconds: float
    proposals: int
    accepted: int
    traffic: tuple[float,...]


def allocate(graph: GraphAnalysis, totals: Mapping[str,float], units: tuple[Concentration,...], method: Method3,
             order_rng: Generator, optimization_rng: Generator, settings: Settings = Settings(),
             preferences: Mapping[str,float] = PREFERENCES,
             relationships: tuple[tuple[str,str],...] = RELATIONSHIPS,
             privacy_activities: tuple[str,...] = PRIVACY_ACTIVITIES) -> Plan:
    start = perf_counter()
    names = tuple(totals)
    n = len(graph.rooms)
    a = np.array([names.index(u.activity) for u in units],dtype=int)
    mass = np.array([u.amount for u in units],dtype=float)
    total = float(mass.sum())
    typical = total/n if total else 1.
    unit_scale = total/len(units) if units else 1.
    prefs = np.array([preferences.get(name,0.) for name in names])
    pairs = [(names.index(x),names.index(y)) for x,y in relationships if x in names and y in names]
    related = [[j if i==k else k for k,j in pairs if i in (k,j)] for i in range(len(names))]
    area_prob = graph.areas/graph.areas.sum()
    base = graph.areas[:,None]*np.exp(settings.beta*graph.exposure[:,None]*prefs[None,:])
    loads = np.zeros((n,len(names)))
    chosen = np.zeros(len(units),dtype=int)
    order = tuple(map(int,order_rng.permutation(len(units)))) if method is Method3.H2 else tuple(range(len(units)))
    for i in order:
        weight = graph.areas if method is Method3.F else base[:,a[i]]
        if method is Method3.H2 and related[a[i]]:
            adjacent = graph.adjacency @ loads[:,related[a[i]]].sum(axis=1)
            weight = weight*np.exp(settings.adjacency*adjacent/(typical+adjacent))
        chosen[i] = select(weight.tolist(),units[i].quantile)
        loads[chosen[i],a[i]] += mass[i]
    initial_seconds = perf_counter()-start
    start = perf_counter()
    traffic_seconds = 0.
    kernel = np.exp(-graph.distances/settings.journey_scale)
    private = np.maximum(0,-prefs)
    private = np.array([private[i] if name in privacy_activities else 0. for i,name in enumerate(names)])
    def expected_traffic(matrix: Array) -> Array:
        nonlocal traffic_seconds
        t = perf_counter()
        flow = np.zeros((n,n))
        for i,j in pairs:
            target = kernel*matrix[:,j][None,:]
            denominator = target.sum(axis=1)
            if denominator.any():
                flow += matrix[:,i,None]*target/np.maximum(denominator[:,None],1e-300)
        traffic = np.einsum('ij,ijv->v',flow,graph.transit)/max(total,1e-300)
        traffic_seconds += perf_counter()-t
        return np.asarray(traffic,dtype=float)

    def objective(matrix: Array) -> float:
        # Log density relative to the independent area prior, per mean-sized unit.
        result = settings.beta*float((matrix*graph.exposure[:,None]*prefs).sum())
        expected = np.maximum(total*area_prob,1e-300)
        excess = np.maximum(matrix.sum(axis=1)/expected-1.5,0.)
        result -= settings.crowding*float((expected*excess**2).sum())/2
        if method is Method3.I2:
            for i,j in pairs:
                for source,target in ((i,j),(j,i)):
                    nearby = graph.adjacency @ matrix[:,target]
                    result += settings.adjacency*.5*float(matrix[:,source] @ (nearby/(typical+nearby)))
        elif method in (Method3.J,Method3.K):
            for i,j in pairs:
                for source,target in ((i,j),(j,i)):
                    target_mass = float(matrix[:,target].sum())
                    if target_mass > 0:
                        accessibility = kernel @ matrix[:,target]/target_mass
                        result += settings.adjacency*.5*float(matrix[:,source] @ np.log(np.maximum(accessibility,1e-300)))
            if method is Method3.K:
                result -= settings.traffic*float((matrix@private) @ expected_traffic(matrix))
        return result/unit_scale

    proposals = accepted = 0
    if method in (Method3.I,Method3.I2,Method3.J,Method3.K) and units:
        score = objective(loads)
        budget = settings.sweeps*len(units)
        for step in range(budget):
            i = int(optimization_rng.integers(len(units)))
            old = int(chosen[i])
            new = select(graph.areas.tolist(),float(optimization_rng.random()))
            quantile = float(optimization_rng.random())
            proposals += 1
            if new == old:
                continue
            # Drawing an independent area-prior destination cancels the prior
            # in the Hastings ratio. Recompute rather than accumulating drift.
            candidate = chosen.copy()
            candidate[i] = new
            next_loads = np.zeros_like(loads)
            np.add.at(next_loads,(candidate,a),mass)
            next_score = objective(next_loads)
            temperature = settings.start_temperature+(settings.final_temperature-settings.start_temperature)*step/max(1,budget-1)
            if log(max(quantile,1e-300)) < (next_score-score)/temperature:
                chosen,loads,score = candidate,next_loads,next_score
                accepted += 1
    optimization_seconds = perf_counter()-start
    # Aggregate in original concentration order, including H2, for exact coupled
    # H recovery and F compatibility regardless of assignment order.
    matrix = {r:{name:0. for name in names} for r in graph.rooms}
    for unit,destination in zip(units,chosen):
        matrix[graph.rooms[destination]][unit.activity] += unit.amount
    for name,quantity in totals.items():
        if not isclose(sum(row[name] for row in matrix.values()),quantity,rel_tol=1e-12,abs_tol=1e-12):
            raise ArithmeticError('Demand conservation failed')
    flow = expected_traffic(loads)
    return Plan(matrix,tuple(graph.rooms[i] for i in chosen),initial_seconds,optimization_seconds,traffic_seconds,
                proposals,accepted,tuple(map(float,flow)))
