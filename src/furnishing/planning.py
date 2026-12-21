"""Graph-level intended activities, independent of furnishing and presentation."""
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from math import fsum, isclose
from typing import cast

import numpy as np
from numpy.random import Generator
from numpy.typing import NDArray

from floor_analysis import FloorAnalysis
from furnishing.activities import ACTIVITIES, ActivityVector
from generation_seeds import GenerationSeeds, Stream

DENSITY = .03
# Each name declares its fraction of floor demand and architectural preference.
ACTIVITY_PREFERENCES = dict(zip(ACTIVITIES, zip(
    (.15,.15,.10,.10,.15,.10,.15,.10), (0.,.4,-.4,-.2,-.7,-1.,.2,0.))))
RELATIONSHIPS = (("cooking", "eating"), ("sleeping", "bathing"),
                 ("reading", "writing"), ("storage", "cooking"))


@dataclass(frozen=True)
class RoomGraph:
    areas: Mapping[int, int]
    neighbors: Mapping[int, tuple[int, ...]]
    arrival: int
    destination: int

    @classmethod
    def from_floor(cls, analysis: FloorAnalysis) -> "RoomGraph":
        return cls({r:len(room.tiles) for r,room in sorted(analysis.rooms.items())},
                   {r:tuple(sorted({o.neighbor for o in room.openings if o.neighbor is not None}))
                    for r,room in sorted(analysis.rooms.items())},
                   analysis.arrival_room, analysis.destination_room)


Array = NDArray[np.float64]


@dataclass(frozen=True)
class RoomExposure:
    rooms: tuple[int, ...]
    areas: Array
    adjacency: Array
    background: Array
    journey: Array
    exposure: Array


def analyze_exposure(graph: RoomGraph) -> RoomExposure:
    """Expected intermediate traffic and arrival-to-destination path probability.

    Tied shortest paths share probability uniformly. Endpoints contribute
    to the journey component only, including a virtual summit destination.
    Work one intermediate vertex at a time rather than retaining a transit tensor.
    """
    rooms = tuple(sorted(graph.areas))
    n = len(rooms)
    if not n or any(graph.areas[r] <= 0 for r in rooms) or set(graph.neighbors) != set(rooms):
        raise ValueError("Invalid room graph")
    index = {r:i for i,r in enumerate(rooms)}
    adjacency = np.zeros((n,n))
    for r in rooms:
        for s in graph.neighbors[r]:
            adjacency[index[r],index[s]] = 1
    if not np.array_equal(adjacency,adjacency.T) or np.any(np.diag(adjacency)):
        raise ValueError("Expected undirected graph without loops")
    distances = np.full((n,n), np.inf)
    paths = np.zeros((n,n))
    neighbors = [np.flatnonzero(row).tolist() for row in adjacency]
    for source in range(n):
        distances[source,source] = 0
        paths[source,source] = 1
        pending = deque([source])
        while pending:
            current = pending.popleft()
            for neighbor in neighbors[current]:
                if np.isinf(distances[source,neighbor]):
                    distances[source,neighbor] = distances[source,current]+1
                    pending.append(neighbor)
                if distances[source,neighbor] == distances[source,current]+1:
                    paths[source,neighbor] += paths[source,current]
    if not np.isfinite(distances).all():
        raise ValueError("Room graph must be connected")
    background = np.zeros(n)
    journey = np.zeros(n)
    a,b = index[graph.arrival],index[graph.destination]
    for vertex in range(n):
        on_path = distances[:,vertex,None]+distances[vertex,None,:] == distances
        through = np.where(on_path, paths[:,vertex,None]*paths[vertex,None,:]/paths, 0)
        through[vertex,:] = 0
        through[:,vertex] = 0
        # Match the historical strided tensor reduction's ordered addition.
        background[vertex] = np.cumsum(through.ravel())[-1]/max(1,n*(n-1))
        journey[vertex] = through[a,b]
    journey[a] = journey[b] = 1
    return RoomExposure(rooms,np.array([graph.areas[r] for r in rooms],dtype=float),adjacency,
                        background,journey,(background+journey)/2)


@dataclass(frozen=True)
class Concentration:
    activity: str
    amount: float
    quantile: float


def concentrations(totals: Mapping[str,float], rng: Generator) -> tuple[Concentration, ...]:
    units = []
    for activity,total in totals.items():
        remaining = total
        if not np.isfinite(total) or total < 0:
            raise ValueError("Invalid demand")
        for _ in range(127):
            if remaining <= .25/2:
                break
            amount = remaining*float(rng.random())
            if amount > 0:
                units.append(Concentration(activity,amount,float(rng.random())))
                remaining -= amount
        if remaining > 0:
            units.append(Concentration(activity,remaining,float(rng.random())))
    return tuple(units)


def select_room(weights: Sequence[float], quantile: float) -> int:
    target = quantile*fsum(weights)
    accumulated = 0.
    for index,weight in enumerate(weights):
        accumulated += weight
        if target < accumulated:
            return index
    return len(weights)-1


@dataclass(frozen=True)
class AllocationDraw:
    index: int
    concentration: Concentration
    room: int


def allocate_activities(analysis: FloorAnalysis | RoomExposure, seeds: GenerationSeeds, floor: int, *,
                        allocation_seed: int | None = None,
                        observer: Callable[[AllocationDraw],None] | None = None) -> dict[int,ActivityVector]:
    """Allocate floor demand by the selected exposure/adjacency lottery.

    An optional explicit allocation seed reproduces historical research cases.
    The ordinary path derives streams from the master seed and floor identity.
    The observer sees assignment processing order without retaining diagnostics.
    """
    graph = analyze_exposure(RoomGraph.from_floor(analysis)) if isinstance(analysis,FloorAnalysis) else analysis
    names = ACTIVITIES
    # Python integer area summation matches the experiment's demand derivation.
    total_demand = sum(map(int,graph.areas))*DENSITY
    totals = {name:total_demand*ACTIVITY_PREFERENCES[name][0] for name in names}
    key = () if allocation_seed is None else (allocation_seed,)
    units = concentrations(totals,seeds.rng(Stream.ACTIVITY_CONCENTRATIONS,floor=floor,key=key))
    order_rng = seeds.rng(Stream.ACTIVITY_ORDER,floor=floor,key=key)
    n = len(graph.rooms)
    activity_indices = np.array([names.index(u.activity) for u in units],dtype=int)
    mass = np.array([u.amount for u in units],dtype=float)
    total = float(mass.sum())
    typical = total/n if total else 1.
    prefs = np.array([ACTIVITY_PREFERENCES[name][1] for name in names])
    pairs = [(names.index(x),names.index(y)) for x,y in RELATIONSHIPS]
    related = [[j if i==k else k for k,j in pairs if i in (k,j)] for i in range(len(names))]
    base = graph.areas[:,None]*np.exp(4.*graph.exposure[:,None]*prefs[None,:])
    loads = np.zeros((n,len(names)))
    chosen = np.zeros(len(units),dtype=int)
    for i in map(int,order_rng.permutation(len(units))):
        activity_index = activity_indices[i]
        weight = base[:,activity_index]
        if related[activity_index]:
            adjacent = graph.adjacency @ loads[:,related[activity_index]].sum(axis=1)
            weight = weight*np.exp(2.*adjacent/(typical+adjacent))
        chosen[i] = select_room(weight.tolist(),units[i].quantile)
        loads[chosen[i],activity_index] += mass[i]
        if observer:
            observer(AllocationDraw(i,units[i],graph.rooms[chosen[i]]))
    # Final accumulation in original concentration order is part of the
    # deterministic specification, independent of the shuffled draw order.
    matrix = {r:{name:0. for name in names} for r in graph.rooms}
    for unit,destination in zip(units,chosen):
        matrix[graph.rooms[destination]][unit.activity] += unit.amount
    for name,quantity in totals.items():
        if not isclose(sum(row[name] for row in matrix.values()),quantity,rel_tol=1e-12,abs_tol=1e-12):
            raise ArithmeticError("Demand conservation failed")
    return {r:cast(ActivityVector,tuple(row.values())) for r,row in matrix.items()}
