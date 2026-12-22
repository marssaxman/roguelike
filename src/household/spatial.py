"""Spatial measurements from actual movement and elapsed occupancy."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from household.metrics import interval_summary
from household.decision import TRAVEL_COST
from maze.basemap import Position

if TYPE_CHECKING:
    from household.simulation import Inhabitant


@dataclass
class SpatialMetrics:
    occupancy: Counter[Position] = field(default_factory=Counter)
    traffic: Counter[Position] = field(default_factory=Counter)
    # Tick, room, purpose, whether this room was the intended destination.
    entries: list[tuple[int, int, str, bool]] = field(default_factory=list)
    movement: Counter[str] = field(default_factory=Counter)
    exploration_choices: Counter[str] = field(default_factory=Counter)
    score_totals: dict[str, float] = field(default_factory=dict)
    near: set[int] = field(default_factory=set)
    encounters: Counter[int] = field(default_factory=Counter)
    exercise_relief: int = 0
    curiosity_realized: float = 0.

    def decision(self, person: "Inhabitant") -> None:
        if person.decision is None:
            return
        candidate = person.decision.chosen
        goal = candidate.opportunity
        if goal is None:
            return
        for name, value in (("activity", candidate.utility + candidate.steps*TRAVEL_COST - candidate.exercise - candidate.curiosity),
                            ("exercise", candidate.exercise), ("curiosity", candidate.curiosity),
                            ("travel_cost", candidate.steps*TRAVEL_COST)):
            self.score_totals[name] = self.score_totals.get(name, 0.) + value
        if goal.activity.value == "Walk":
            self.exploration_choices["exercise" if candidate.exercise >= candidate.curiosity else "curiosity"] += 1

    def observe(self, position: Position, elapsed: int, nearby: set[int]) -> None:
        self.occupancy[position] += elapsed
        self.encounters.update(nearby - self.near)
        self.near = nearby

    def report(self, horizon: int, reachable: set[int]) -> dict[str, object]:
        previous: dict[int, int] = {}
        intervals: list[int] = []
        visits: Counter[int] = Counter()
        substantial: Counter[int] = Counter()
        transitions: Counter[tuple[int, int]] = Counter()
        deliberate: Counter[int] = Counter()
        last_room = 0
        for index, (tick, room, purpose, target) in enumerate(self.entries):
            if not room:
                continue
            if room in previous:
                intervals.append(tick - previous[room])
            previous[room] = tick
            visits[room] += 1
            if purpose == "Walk" and target:
                deliberate[room] += 1
            end = self.entries[index+1][0] if index+1 < len(self.entries) else horizon
            if end - tick >= 500:
                substantial[room] += 1
            if last_room and room != last_room:
                transitions[last_room, room] += 1
            last_room = room
        return {
            "occupancy": [[x,y,t] for (x,y),t in sorted(self.occupancy.items())],
            "traffic": [[x,y,n] for (x,y),n in sorted(self.traffic.items())],
            "room_entries": self.entries,
            "visits": dict(visits), "substantial_visits": dict(substantial),
            "deliberate_visits": dict(deliberate), "unvisited": sorted(reachable - visits.keys()),
            "coverage": len(reachable & visits.keys()) / max(1,len(reachable)),
            "visit_intervals_ticks": interval_summary(intervals),
            "room_transitions": [[a,b,n] for (a,b),n in transitions.most_common()],
            "movement": dict(self.movement), "score_totals": {k: round(v,6) for k,v in self.score_totals.items()},
            "exploration_choices": dict(self.exploration_choices), "near_encounters": dict(self.encounters),
            "exercise_relief": self.exercise_relief / 1_000_000, "curiosity_realized": round(self.curiosity_realized,6),
        }


def location_grid(shape: tuple[int, int], samples: Iterable[Iterable[tuple[int, int, int]]],
                  divisor: int = 1) -> NDArray[np.float64]:
    """Rasterize tile measurements with rows in y and columns in x."""
    width, height = shape
    values = np.zeros((height, width), dtype=float)
    for person in samples:
        for x, y, count in person:
            values[y, x] += count / divisor
    return values
