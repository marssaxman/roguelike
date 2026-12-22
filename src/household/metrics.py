"""Time-weighted observations of needs, activities and use of the floor."""

from collections import Counter
from dataclasses import dataclass, field
from math import exp, log
from statistics import median

from household.decision import NEED_SCALE, NEEDS
from household.habituation import ACTIVITIES, ACTIVITY_INDEX
from household.environment import Activity
from maze.basemap import Position

SEVERE = 800_000


@dataclass(frozen=True)
class Selection:
    tick: int
    activity: Activity
    destination: Position
    target: str
    needs: tuple[float, ...]
    habituation: tuple[float, ...]
    effectiveness: float
    utility: float
    baseline_utility: float

    def row(self) -> list[object]:
        return [self.tick, self.activity.value, self.destination, self.target, self.needs,
                tuple(round(value, 8) for value in self.habituation), round(self.effectiveness, 8),
                round(self.utility, 8), round(self.baseline_utility, 8)]


SELECTION_COLUMNS = ("tick", "activity", "destination", "target", "needs", "habituation",
                     "effectiveness", "utility", "baseline_utility")


def interval_summary(intervals: list[int]) -> dict[str, int | float]:
    ordered = sorted(intervals)
    if not ordered:
        return {"count": 0}
    return {"count": len(ordered), "min": ordered[0], "median": median(ordered),
            "p90": ordered[(len(ordered) * 9 - 1) // 10], "max": ordered[-1]}


def integrate_need(value: int, rate: int, ticks: int) -> tuple[int, float, float]:
    """Clamped linear need evolution, exact integral and time above threshold."""
    end = max(0, min(NEED_SCALE, value + rate * ticks))
    changing = (end - value) / rate if rate else 0.
    integral = (value + end) * .5 * changing + end * (ticks - changing)
    if rate > 0:
        severe = max(0., ticks - max(0., (SEVERE - value) / rate))
    elif rate < 0:
        severe = min(ticks, max(0., (value - SEVERE) / -rate))
    else:
        severe = float(ticks if value >= SEVERE else 0)
    return end, integral, severe


@dataclass
class PersonMetrics:
    mode_ticks: Counter[str] = field(default_factory=Counter)
    room_ticks: Counter[int] = field(default_factory=Counter)
    room_visits: Counter[int] = field(default_factory=Counter)
    selections: Counter[str] = field(default_factory=Counter)
    completions: Counter[str] = field(default_factory=Counter)
    abandonments: Counter[str] = field(default_factory=Counter)
    furnishing_ticks: Counter[str] = field(default_factory=Counter)
    need_integrals: list[float] = field(default_factory=lambda: [0.] * len(NEEDS))
    need_maxima: list[int] = field(default_factory=lambda: [0] * len(NEEDS))
    severe_ticks: list[float] = field(default_factory=lambda: [0.] * len(NEEDS))
    company_ticks: int = 0
    blocked_moves: int = 0
    unavailable_options: int = 0
    unreachable_options: int = 0
    failed_routes: int = 0
    decisions: int = 0
    selection_history: list[Selection] = field(default_factory=list)
    activity_starts: list[tuple[int, Activity]] = field(default_factory=list)
    changed_choices: int = 0
    changed_activity_choices: int = 0

    def report(self, ticks: int, names: tuple[str, ...] = NEEDS, present: tuple[bool, ...] = (True,)*4) -> dict[str, object]:
        return {
            "mode_ticks": dict(self.mode_ticks), "room_ticks": dict(self.room_ticks),
            "room_visits": dict(self.room_visits), "selections": dict(self.selections),
            "completions": dict(self.completions), "abandonments": dict(self.abandonments),
            "furnishing_ticks": dict(self.furnishing_ticks), "company_ticks": self.company_ticks,
            "blocked_moves": self.blocked_moves, "failed_routes": self.failed_routes,
            "unavailable_options": self.unavailable_options, "unreachable_options": self.unreachable_options,
            "decisions": self.decisions,
            "needs": {name: {"average": round(self.need_integrals[i] / max(1, ticks) / NEED_SCALE, 6),
                             "maximum": self.need_maxima[i] / NEED_SCALE,
                             "severe_ticks": round(self.severe_ticks[i], 3)}
                      for i, name in enumerate(names) if present[i]},
        }

    def variation_report(self) -> dict[str, object]:
        counts = Counter(activity for _, activity in self.activity_starts)
        total = len(self.activity_starts)
        repeats: Counter[str] = Counter()
        intervals: dict[Activity, list[int]] = {a: [] for a in ACTIVITIES}
        last_ticks: dict[Activity, int] = {}
        previous: Activity | None = None
        streak = longest = 0
        for tick, activity in self.activity_starts:
            if activity is previous:
                repeats[activity.value] += 1
                streak += 1
            else:
                streak = 1
            longest = max(longest, streak)
            if activity in last_ticks:
                intervals.setdefault(activity, []).append(tick - last_ticks[activity])
            last_ticks[activity] = tick
            previous = activity
        diversity = exp(-sum((count / total) * log(count / total) for count in counts.values())) if total else 0.
        mean_habituation = {}
        for activity in ACTIVITIES:
            selected = [s.habituation[ACTIVITY_INDEX[activity]] for s in self.selection_history if s.activity is activity]
            if selected:
                mean_habituation[activity.value] = round(sum(selected) / len(selected), 6)
        return {
            "starts": {activity.value: count for activity, count in counts.items()},
            "distinct_activities": len(counts), "effective_activities": round(diversity, 6),
            "consecutive_repetitions": dict(repeats), "activity_pairs": max(0, total - 1),
            "longest_repetition_streak": longest,
            "repeat_intervals_ticks": {activity.value: interval_summary(values) for activity, values in intervals.items()},
            "mean_habituation_at_selection": mean_habituation,
            "room_transitions": max(0, sum(self.room_visits.values()) - 1),
            "distinct_rooms_visited": sum(room != 0 for room in self.room_visits),
            "changed_choices": self.changed_choices, "changed_activity_choices": self.changed_activity_choices,
            "selection_trace": [selection.row() for selection in self.selection_history],
            "activity_start_trace": [[tick, activity.value] for tick, activity in self.activity_starts],
        }
