"""Declarative needs and the no-habituation utility model from Household Lab."""
from dataclasses import dataclass
from enum import Enum
from math import expm1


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


class Capability(str, Enum):
    DINE = "dine"
    FEED = "feed"
    REST = "rest"
    SLEEP = "sleep"
    READ = "read"
    WALK = "walk"
    WATCH = "stand watch"
    SEEK = "seek protection"
    WARN = "warn"


@dataclass(frozen=True)
class Appetite:
    # Normalized need gained per production clock tick, in millionths.
    growth: int
    weight: float = 1.0


@dataclass(frozen=True)
class Characteristics:
    appetites: dict[Need, Appetite]
    capabilities: frozenset[Capability]


@dataclass(frozen=True)
class Personality:
    appetites: dict[Need, Appetite]
    curiosity: float
    closes_doors: bool = False


HUMANOID = Characteristics(
    {Need.HUNGER: Appetite(30), Need.FATIGUE: Appetite(20),
     Need.READING: Appetite(22), Need.COMFORT: Appetite(14), Need.EXERCISE: Appetite(30)},
    frozenset({Capability.DINE, Capability.REST, Capability.SLEEP, Capability.READ, Capability.WALK, Capability.WARN, Capability.SEEK}),
)
GUARD = Characteristics(
    {**HUMANOID.appetites, Need.DUTY: Appetite(45, 1.2)},
    (HUMANOID.capabilities - {Capability.SEEK}) | {Capability.WATCH},
)
CAT = Characteristics(
    {Need.HUNGER: Appetite(25), Need.FATIGUE: Appetite(35, 1.2),
     Need.COMFORT: Appetite(30, 1.4), Need.EXERCISE: Appetite(32)},
    frozenset({Capability.FEED, Capability.REST, Capability.SLEEP, Capability.WALK}),
)
# Ada, Basil, Celia, Dorian, Edith and Felix, with social motives removed.
# Absent recreational interests are omitted. Curiosity is half the lab value.
PROFILES = (
    Personality({Need.READING: Appetite(33, 1.35), Need.COMFORT: Appetite(10, .8), Need.EXERCISE: Appetite(12, .65)}, .09, closes_doors=True),
    Personality({Need.COMFORT: Appetite(14), Need.EXERCISE: Appetite(22, .85)}, .15),
    Personality({Need.READING: Appetite(11, .75), Need.EXERCISE: Appetite(48, 1.35)}, .325),
    Personality({Need.READING: Appetite(27, 1.15), Need.COMFORT: Appetite(14), Need.EXERCISE: Appetite(28)}, .21),
    Personality({Need.READING: Appetite(43, 1.5), Need.EXERCISE: Appetite(28)}, .30),
    Personality({Need.COMFORT: Appetite(27, 1.4), Need.EXERCISE: Appetite(9, .6)}, .06, closes_doors=True),
)
CAT_PERSONALITY = Personality({Need.COMFORT: Appetite(30, 1.4), Need.EXERCISE: Appetite(32)}, .42)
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
