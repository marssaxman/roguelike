"""Observations of severe episodes, effective relief and decisions.

All thresholds here are measurement definitions, independent of the policy.
"""

from collections import Counter
from dataclasses import dataclass, field

from household.decision import NEED_SCALE, NEEDS, RULES, Decision
from household.environment import Opportunity
from household.metrics import SEVERE, interval_summary

SUBSTANTIAL = .1


def net_relief(goal: Opportunity | None, growth: tuple[int, ...], index: int, effect: float = 1.) -> float:
    if goal is None:
        return 0.
    rule = RULES[goal.activity]
    return rule.satisfaction[index] * goal.quality * effect - growth[index] * rule.duration / NEED_SCALE


@dataclass
class Episode:
    start: float
    end: float
    first_relief: float | None = None


@dataclass
class UrgencyMetrics:
    maximum_ticks: list[float] = field(default_factory=lambda: [0.] * 4)
    episodes: list[list[Episode]] = field(default_factory=lambda: [[], []])
    severe_modes: list[dict[str, float]] = field(default_factory=lambda: [{}, {}])
    severe_choices: list[Counter[str]] = field(default_factory=lambda: [Counter(), Counter()])
    choice_reasons: list[Counter[str]] = field(default_factory=lambda: [Counter(), Counter()])
    ineffective_completions: list[Counter[str]] = field(default_factory=lambda: [Counter(), Counter()])
    ineffective_streak: list[int] = field(default_factory=lambda: [0, 0])
    longest_ineffective_streak: list[int] = field(default_factory=lambda: [0, 0])
    started_levels: tuple[float, ...] = ()
    activity_histograms: dict[str, list[list[int]]] = field(default_factory=dict)

    def integrate(self, index: int, value: int, rate: int, now: int, elapsed: int,
                  severe: float, mode: str, capable: bool) -> None:
        if rate > 0:
            self.maximum_ticks[index] += max(0., elapsed - (NEED_SCALE - value) / rate)
        elif rate == 0 and value == NEED_SCALE:
            self.maximum_ticks[index] += elapsed
        if index >= 2 or severe <= 0:
            return
        start = now + (elapsed - severe if rate > 0 else 0.)
        end = start + severe
        episodes = self.episodes[index]
        if episodes and abs(episodes[-1].end - start) < 1e-6:
            episode = episodes[-1]
            episode.end = end
        else:
            episode = Episode(start, end)
            episodes.append(episode)
        if capable and episode.first_relief is None:
            episode.first_relief = start
        self.severe_modes[index][mode] = self.severe_modes[index].get(mode, 0.) + severe

    def decision(self, decision: Decision, growth: tuple[int, ...]) -> None:
        chosen = decision.chosen
        goal = chosen.opportunity
        name = goal.activity.value if goal else "Idle"
        if goal:
            histograms = self.activity_histograms.setdefault(name, [[0] * 10 for _ in decision.needs])
            for histogram, need in zip(histograms, decision.needs):
                histogram[min(9, int(need * 10))] += 1
        for i in range(2):
            if decision.needs[i] < SEVERE / NEED_SCALE:
                continue
            self.severe_choices[i][name] += 1
            nominal, reachable, effective = decision.relief_options[i]
            if net_relief(goal, growth, i, 1. if decision.selective else chosen.effectiveness) >= SUBSTANTIAL:
                reason = "selected_effective"
            elif net_relief(goal, growth, i) >= SUBSTANTIAL:
                reason = "selected_habituated"
            elif nominal < SUBSTANTIAL:
                reason = "no_substantial_affordance"
            elif reachable < SUBSTANTIAL:
                reason = "occupied_or_unreachable"
            elif effective < SUBSTANTIAL:
                reason = "habituated_options"
            else:
                reason = "effective_option_lost"
            self.choice_reasons[i][reason] += 1

    def start(self, needs: tuple[float, ...]) -> None:
        self.started_levels = needs

    def complete(self, mode: str, needs: tuple[float, ...], goal: Opportunity,
                 growth: tuple[int, ...]) -> None:
        if not self.started_levels:
            return
        for i in range(2):
            if self.started_levels[i] >= .8 and self.started_levels[i] - needs[i] < SUBSTANTIAL:
                self.ineffective_streak[i] += 1
                self.longest_ineffective_streak[i] = max(self.longest_ineffective_streak[i], self.ineffective_streak[i])
                label = "relieving" if net_relief(goal, growth, i) >= SUBSTANTIAL else "other"
                self.ineffective_completions[i][f"{mode} ({label})"] += 1
            else:
                self.ineffective_streak[i] = 0

    def report(self, horizon: int, names: tuple[str, ...] = NEEDS, present: tuple[bool, ...] = (True,)*4) -> dict[str, object]:
        physiological = {}
        for i, name in enumerate(NEEDS[:2]):
            episodes = self.episodes[i]
            durations = [e.end - e.start for e in episodes]
            waits = [round(e.first_relief - e.start) for e in episodes if e.first_relief is not None]
            physiological[name] = {
                "episodes": len(episodes),
                "longest_severe_ticks": round(max(durations, default=0.), 3),
                "ongoing_at_horizon": bool(episodes and episodes[-1].end == horizon),
                "wait_to_nominal_relief_ticks": interval_summary(waits),
                "episodes_without_relief_start": sum(e.first_relief is None for e in episodes),
                "episode_trace": [[round(e.start, 3), round(e.end, 3),
                                   round(e.first_relief, 3) if e.first_relief is not None else None] for e in episodes],
                "severe_mode_ticks": {k: round(v, 3) for k, v in self.severe_modes[i].items()},
                "severe_selections": dict(self.severe_choices[i]),
                "severe_decision_reasons": dict(self.choice_reasons[i]),
                "ineffective_completions": dict(self.ineffective_completions[i]),
                "longest_ineffective_streak": self.longest_ineffective_streak[i],
            }
        return {"maximum_ticks": {name: round(t, 3) for name, t in zip(names, self.maximum_ticks) if present[names.index(name)]},
                "selection_need_histograms": self.activity_histograms, "physiological": physiological}
