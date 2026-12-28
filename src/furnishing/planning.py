"""Graph-level intended activities, independent of furnishing and presentation."""
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from random import Random
from typing import cast

import numpy as np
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


class _DemandExchange:
    """Condition A demand and neighborhood gradient for one floor."""

    def __init__(self, graph: RoomExposure) -> None:
        fractions, preferences = np.array([ACTIVITY_PREFERENCES[name] for name in ACTIVITIES]).T
        capacity = DENSITY * graph.areas
        self.capacity: list[float] = capacity.tolist()
        self.demand: list[list[float]] = (capacity[:, None] * fractions).tolist()
        self.suitability: list[list[float]] = (4 * graph.exposure[:, None] * preferences).tolist()

        relations = np.zeros((len(ACTIVITIES), len(ACTIVITIES)))
        for first, second in RELATIONSHIPS:
            i, j = ACTIVITIES.index(first), ACTIVITIES.index(second)
            relations[i, j] = relations[j, i] = 1
        self.relations: list[list[float]] = relations.tolist()
        # Only nonzero entries of R[j] - R[i] affect a neighbor's gradient.
        self.changes = [
            [tuple((a, y - x) for a, (x, y) in enumerate(zip(row_i, row_j)) if x != y)
             for row_j in self.relations]
            for row_i in self.relations
        ]

        degree = graph.adjacency.sum(axis=1)
        share = np.divide(capacity, degree, out=np.zeros_like(capacity), where=degree > 0)
        weights = graph.adjacency * (share[:, None] + share) * 0.5
        self.neighbors = [
            {int(k): float(row[k]) for k in np.flatnonzero(row)} for row in weights
        ]
        # Every initial proportion row is the same vector of floor fractions.
        proportions = np.broadcast_to(fractions, (len(graph.rooms), len(ACTIVITIES)))
        self.gradient: list[list[float]] = (weights @ proportions @ relations).tolist()

    def exchange(self, r: int, t: int, i: int, j: int, q: float) -> float:
        """Score a feasible proposal and commit it only if the objective improves."""
        demand_r, demand_t = self.demand[r], self.demand[t]
        dr, dt = q / self.capacity[r], q / self.capacity[t]
        delta_s = 2 * (dr * (demand_r[j] - demand_r[i] + q)
                       + dt * (demand_t[i] - demand_t[j] + q))

        x_r, x_t = self.suitability[r], self.suitability[t]
        delta_a = q * (x_r[j] - x_r[i] + x_t[i] - x_t[j])

        gradient = self.gradient
        g_r, g_t = gradient[r], gradient[t]
        # The shared edge also sees the product of both proportion changes.
        delta_n = (dr * (g_r[j] - g_r[i]) + dt * (g_t[i] - g_t[j])
                   + 2 * dr * dt * self.neighbors[r].get(t, 0.0) * self.relations[i][j])
        delta = delta_s + delta_a + delta_n
        if delta <= 1e-11:
            return delta

        demand_r[i] -= q
        demand_r[j] += q
        demand_t[i] += q
        demand_t[j] -= q

        changes = self.changes[i][j]
        for k, weight in self.neighbors[r].items():
            scale = weight * dr
            for a, change in changes:
                gradient[k][a] += scale * change
        for k, weight in self.neighbors[t].items():
            scale = weight * dt
            for a, change in changes:
                gradient[k][a] -= scale * change
        return delta

    def run(self, rng: Random) -> None:
        rooms = len(self.capacity)
        activities = len(ACTIVITIES)
        get_bits = rng.getrandbits
        room_bits = (rooms - 1).bit_length()
        activity_bits = (activities - 1).bit_length()

        # Reject out-of-range bit patterns to keep each index uniform
        # when the count is not a power of two.
        for _ in range(600 * rooms):
            r = get_bits(room_bits)
            while r >= rooms:
                r = get_bits(room_bits)
            t = get_bits(room_bits)
            while t >= rooms:
                t = get_bits(room_bits)
            i = get_bits(activity_bits)
            while i >= activities:
                i = get_bits(activity_bits)
            j = get_bits(activity_bits)
            while j >= activities:
                j = get_bits(activity_bits)
            if r == t or i == j:
                continue
            limit = min(self.demand[r][i], self.demand[t][j],
                        0.25 * min(self.capacity[r], self.capacity[t]))
            if limit < 1e-10:
                continue
            self.exchange(r, t, i, j, limit * rng.uniform(0.25, 1.0))


def allocate_activities(analysis: FloorAnalysis | RoomExposure, seeds: GenerationSeeds, floor: int, *,
                        allocation_seed: int | None = None) -> dict[int, ActivityVector]:
    """Distribute intended activities by reciprocal exchanges on the room graph."""
    graph = analyze_exposure(RoomGraph.from_floor(analysis)) if isinstance(analysis, FloorAnalysis) else analysis
    plan = _DemandExchange(graph)
    if len(graph.rooms) > 1:
        key = () if allocation_seed is None else (allocation_seed,)
        stream = seeds.rng(Stream.ACTIVITY_EXCHANGE, floor=floor, key=key)
        plan.run(Random(int(stream.bit_generator.random_raw())))
    return {room: cast(ActivityVector, tuple(row)) for room, row in zip(graph.rooms, plan.demand)}
