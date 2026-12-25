"""Declarative needs and the no-habituation utility model from Household Lab."""
from dataclasses import dataclass
from enum import Enum
from math import expm1

from numpy.random import Generator


class Need(str, Enum):
    HUNGER = "hunger"
    FATIGUE = "fatigue"
    READING = "reading"
    COMFORT = "comfort"
    EXERCISE = "exercise"
    DUTY = "duty"


class Activity(str, Enum):
    EAT = "eating"
    REST = "resting"
    SLEEP = "asleep"
    READ = "reading"
    WALK = "strolling"
    WATCH = "standing watch"
    SEEK = "seeking protection"
    FLEE = "fleeing"


class Capability(str, Enum):
    DINE = "dine"
    FEED = "feed"
    REST = "rest"
    SLEEP = "sleep"
    READ = "read"
    WALK = "walk"
    WATCH = "stand watch"
    SEEK = "seek protection"
    FLEE = "flee"
    WARN = "warn"


@dataclass(frozen=True)
class Appetite:
    # Normalized need gained per production clock tick, in millionths.
    growth: int
    weight: float = 1.0


@dataclass(frozen=True)
class Personality:
    appetites: dict[Need, Appetite]
    curiosity: float
    closes_doors: bool = False


def _draw(rng: Generator, bounds: tuple[float, float] | tuple[float, float, float]) -> float:
    """Uniform between two bounds, or triangular with an intermediate mode."""
    if len(bounds) == 2:
        return float(rng.uniform(*bounds))
    return float(rng.triangular(*bounds))


@dataclass(frozen=True)
class AppetiteDistribution:
    growth: tuple[int, int] | tuple[int, int, int]
    weight: tuple[float, float] | tuple[float, float, float]
    probability: float = 1.


@dataclass(frozen=True)
class Characteristics:
    appetites: dict[Need, AppetiteDistribution]
    capabilities: frozenset[Capability]
    curiosity: tuple[float, float]
    closing_probability: float

    def sample(self, rng: Generator) -> Personality:
        appetites = {}
        for need, distribution in self.appetites.items():
            if distribution.probability < 1 and rng.random() >= distribution.probability:
                continue
            growth = round(_draw(rng, distribution.growth))
            weight = round(_draw(rng, distribution.weight), 3)
            appetites[need] = Appetite(growth, weight)
        return Personality(appetites, _draw(rng, self.curiosity), rng.random() < self.closing_probability)


HUMANOID = Characteristics(
    {Need.HUNGER: AppetiteDistribution((24, 36), (.8, 1.2)),
     Need.FATIGUE: AppetiteDistribution((16, 24), (.8, 1.2)),
     Need.READING: AppetiteDistribution((9, 49), (.6, 1.78), 2/3),
     Need.COMFORT: AppetiteDistribution((8, 9, 32), (.64, .82, 1.68), 2/3),
     Need.EXERCISE: AppetiteDistribution((7, 9, 58), (.48, .63, 1.62))},
    frozenset({Capability.DINE, Capability.REST, Capability.SLEEP, Capability.READ, Capability.WALK,
               Capability.WARN, Capability.SEEK, Capability.FLEE}),
    curiosity=(.06, .325), closing_probability=.5,
)
GUARD = Characteristics(
    {**HUMANOID.appetites, Need.DUTY: AppetiteDistribution((36, 54), (.96, 1.44))},
    (HUMANOID.capabilities - {Capability.SEEK, Capability.FLEE}) | {Capability.WATCH},
    HUMANOID.curiosity, HUMANOID.closing_probability,
)
CAT = Characteristics(
    {Need.HUNGER: AppetiteDistribution((20, 30), (.8, 1.2)),
     Need.FATIGUE: AppetiteDistribution((28, 42), (.96, 1.44)),
     Need.COMFORT: AppetiteDistribution((18, 42), (.95, 1.85)),
     Need.EXERCISE: AppetiteDistribution((18, 46), (.65, 1.35))},
    frozenset({Capability.FEED, Capability.REST, Capability.SLEEP, Capability.WALK, Capability.FLEE}),
    curiosity=(.25, .59), closing_probability=0.,
)
ESSENTIAL = (Need.HUNGER, Need.FATIGUE)


@dataclass(frozen=True)
class ActivityRule:
    duration: int
    relief: dict[Need, float]


RULES = {
    Activity.EAT: ActivityRule(900, {Need.HUNGER: .80, Need.FATIGUE: .04}),
    Activity.REST: ActivityRule(1800, {Need.FATIGUE: .48, Need.COMFORT: .50}),
    Activity.SLEEP: ActivityRule(3200, {Need.FATIGUE: .90}),
    Activity.READ: ActivityRule(1500, {Need.FATIGUE: .12, Need.READING: .75}),
    Activity.WALK: ActivityRule(100, {}),
    Activity.WATCH: ActivityRule(2000, {Need.DUTY: .85}),
    Activity.SEEK: ActivityRule(600, {}),
    Activity.FLEE: ActivityRule(0, {}),  # The journey itself is the activity.
}
NEED_SCALE = 1_000_000
EXERCISE_RATE = 350
TRAVEL_COST = .012
IDLE_UTILITY = .10
NOVELTY_RECOVERY = 30_000


def discomfort(need: Need, level: float) -> float:
    if need is Need.HUNGER:
        return .8 * level**2 + 2 * level**6
    if need is Need.FATIGUE:
        return .9 * level**2 + 1.25 * level**6
    if need is Need.DUTY:
        return 1.8 * level**2
    return (1.0 if need is Need.EXERCISE else .8) * level**2


def benefit(need: Need, level: float, weight: float, relief: float) -> float:
    return weight * (discomfort(need, level) - discomfort(need, max(0., level - relief)))


def novelty(last_visit: int | None, age: int) -> float:
    return 1. if last_visit is None else -expm1(-max(0, age - last_visit) / NOVELTY_RECOVERY)
