"""Time-weighted observations of needs, activities and use of the floor."""

from collections import Counter
from dataclasses import dataclass, field

from household.decision import NEED_SCALE, NEEDS

SEVERE = 800_000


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

    def report(self, ticks: int) -> dict[str, object]:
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
                      for i, name in enumerate(NEEDS)},
        }
