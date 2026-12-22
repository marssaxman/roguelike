"""Activity-specific habituation, evaluated at absolute simulation ticks."""

from dataclasses import dataclass
from math import exp, expm1

from household.environment import Activity

ACTIVITIES: tuple[Activity, ...] = tuple(a for a in Activity if a is not Activity.WALK)
ACTIVITY_INDEX: dict[Activity, int] = {activity: i for i, activity in enumerate(ACTIVITIES)}


@dataclass(frozen=True)
class HabituationConfig:
    name: str
    strengths: tuple[float, ...]
    rise_ticks: int = 2000
    recovery_ticks: int = 20_000

    def __post_init__(self) -> None:
        if len(self.strengths) != len(ACTIVITIES) or any(not 0 <= s <= 1 for s in self.strengths):
            raise ValueError("Supply a strength between zero and one for every activity.")
        if self.rise_ticks <= 0 or self.recovery_ticks <= 0:
            raise ValueError("Habituation time constants must be positive.")

    @property
    def enabled(self) -> bool:
        return any(self.strengths)

    def strength(self, activity: Activity) -> float:
        return self.strengths[ACTIVITY_INDEX[activity]] if activity in ACTIVITY_INDEX else 0.


BASELINE = HabituationConfig("baseline", (0.,) * len(ACTIVITIES))
CONFIGURATIONS = {
    config.name: config for config in (
        BASELINE,
        HabituationConfig("moderate", (.5,) * len(ACTIVITIES)),
        HabituationConfig("strong", (.95,) * len(ACTIVITIES)),
        HabituationConfig("social", tuple(.95 if a in (Activity.READ, Activity.COMPANY) else 0. for a in ACTIVITIES)),
        HabituationConfig("strong-short", (.95,) * len(ACTIVITIES), recovery_ticks=5000),
        HabituationConfig("strong-long", (.95,) * len(ACTIVITIES), recovery_ticks=60_000),
    )
}


def mean_effectiveness(initial: float, duration: int, strength: float, rise_ticks: int) -> float:
    """Average effectiveness during an uninterrupted exponential rise."""
    if duration == 0:
        return 1 - strength * initial
    ratio = duration / rise_ticks
    mean_habituation = 1 - (1 - initial) * -expm1(-ratio) / ratio
    return max(0., min(1., 1 - strength * mean_habituation))


@dataclass
class Habituation:
    """Anchor the analytic curve only when the performed activity changes.

    Inspection, unrelated actor events and partial frame advances never
    re-anchor the curve. Thus values at a tick depend on actual activity history.
    """

    anchor_tick: int = 0
    anchor_values: tuple[float, ...] = (0.,) * len(ACTIVITIES)
    active: Activity | None = None

    def values_at(self, tick: int, config: HabituationConfig) -> tuple[float, ...]:
        if not config.enabled or tick == self.anchor_tick:
            return self.anchor_values
        elapsed = tick - self.anchor_tick
        if elapsed < 0:
            raise ValueError("Habituation cannot be evaluated before its anchor.")
        recovery = exp(-elapsed / config.recovery_ticks)
        rise = -expm1(-elapsed / config.rise_ticks)
        return tuple(value + (1 - value) * rise if activity is self.active else value * recovery
                     for activity, value in zip(ACTIVITIES, self.anchor_values))

    def transition(self, activity: Activity | None, tick: int, config: HabituationConfig) -> None:
        if not config.enabled or activity is self.active:
            return
        self.anchor_values = self.values_at(tick, config)
        self.anchor_tick = tick
        self.active = activity

    def predicted(self, activity: Activity, tick: int, travel_ticks: int, duration: int,
                  config: HabituationConfig) -> float:
        strength = config.strength(activity)
        if not strength:
            return 1.
        initial = self.values_at(tick, config)[ACTIVITY_INDEX[activity]]
        recovered = initial * exp(-travel_ticks / config.recovery_ticks)
        return mean_effectiveness(recovered, duration, strength, config.rise_ticks)

    def relief_factors(self, activity: Activity, tick: int, duration: int, block_ticks: int,
                       config: HabituationConfig) -> tuple[float, ...]:
        """Mean effectiveness in fixed activity-relative integration blocks."""
        strength = config.strength(activity)
        initial = self.values_at(tick, config)[ACTIVITY_INDEX[activity]]
        factors = []
        for offset in range(0, duration, block_ticks):
            at_block = initial + (1 - initial) * -expm1(-offset / config.rise_ticks)
            factors.append(mean_effectiveness(at_block, min(block_ticks, duration - offset), strength, config.rise_ticks))
        return tuple(factors)
