"""Experiment 4 motivation vocabulary and paired profile presets."""

from dataclasses import dataclass
from math import expm1
from typing import TYPE_CHECKING

import numpy as np

from household.discomfort import Curve, Scoring
from household.environment import Activity, Environment, Opportunity

if TYPE_CHECKING:
    from household.simulation import Inhabitant

LEGACY_NEEDS = ("Hunger", "Fatigue", "Boredom", "Loneliness")
SPECIFIC_NEEDS = ("Hunger", "Fatigue", "Boredom", "Social", "Reading", "Comfort", "Exercise")
EXERCISE = 6
EXERCISE_RATE = 350  # millionths per tick of actual movement
NOVELTY_RECOVERY = 30_000
COMMON_CURIOSITY = .42


@dataclass(frozen=True)
class Variant:
    name: str
    specific: bool = False
    selective: bool = False
    exercise: bool = False
    curiosity: bool = False
    personal: bool = False
    habituation: str = "strong"
    curiosity_multiplier: float = 1.


VARIANTS = {v.name: v for v in (
    Variant("reference"),
    Variant("selective", selective=True),
    Variant("appetites", specific=True, selective=True),
    Variant("appetites-nohab", specific=True, selective=True, habituation="baseline"),
    Variant("exercise", specific=True, selective=True, exercise=True),
    Variant("curiosity", specific=True, selective=True, curiosity=True),
    Variant("combined", specific=True, selective=True, exercise=True, curiosity=True),
    Variant("personalities", specific=True, selective=True, exercise=True, curiosity=True, personal=True),
    Variant("curiosity-low", specific=True, selective=True, curiosity=True, curiosity_multiplier=.5),
    Variant("personalities-nohab", specific=True, selective=True, exercise=True, curiosity=True, personal=True, habituation="baseline"),
)}


PRIMARY_VARIANTS = tuple(VARIANTS)[:8]


@dataclass(frozen=True)
class Appetite:
    growth: int
    weight: float


@dataclass(frozen=True)
class Profile:
    reading: Appetite | None
    social: Appetite | None
    comfort: Appetite | None
    exercise: Appetite | None
    curiosity: float


COMMON = Profile(Appetite(22, 1.), Appetite(25, 1.), Appetite(14, 1.),
                 Appetite(30, 1.), COMMON_CURIOSITY)
# None means the motivation is absent. Growth is millionths per clock tick.
PROFILES = (
    Profile(Appetite(33, 1.35), Appetite(10, .65), Appetite(10, .8), Appetite(12, .65), .18),
    Profile(None, Appetite(42, 1.45), Appetite(14, 1.), Appetite(22, .85), .30),
    Profile(Appetite(11, .75), Appetite(24, .95), None, Appetite(48, 1.35), .65),
    Profile(Appetite(27, 1.15), Appetite(32, 1.2), Appetite(14, 1.), Appetite(28, 1.), .42),
    Profile(Appetite(43, 1.5), Appetite(16, .85), None, Appetite(28, 1.), .60),
    Profile(None, Appetite(34, 1.2), Appetite(27, 1.4), Appetite(9, .6), .12),
)

# Hunger, fatigue, retired boredom, social connection, reading, comfort, exercise.
SPECIFIC_RELIEF = {
    Activity.EAT: (.80, .04, 0., 0., 0., 0., 0.),
    Activity.REST: (0., .48, 0., 0., 0., .50, 0.),
    Activity.SLEEP: (0., .90, 0., 0., 0., 0., 0.),
    Activity.READ: (0., .12, 0., 0., .75, 0., 0.),
    Activity.COMPANY: (0., 0., 0., .75, 0., 0., 0.),
    Activity.WALK: (0.,) * 7,
}


def configure_people(people: list["Inhabitant"], variant: Variant, seed: int, floor: int) -> None:
    rng = np.random.default_rng(np.random.SeedSequence([seed, floor, 0x4D4F5449]))
    for person in people:
        person.variant = variant
        if not variant.specific:
            continue
        profile = PROFILES[person.id % len(PROFILES)] if variant.personal else COMMON
        appetites = (profile.social, profile.reading, profile.comfort,
                     profile.exercise if variant.exercise else None)
        # Preserve original physiology and draw the same supplemental random
        # values in every paired profile, even for an absent motivation.
        levels = [person.levels[3], *[int(v) for v in rng.integers(120_000, 780_001, size=3)]]
        rates = [float(v) for v in rng.uniform(.8, 1.2, size=4)]
        weights = [float(v) for v in rng.uniform(.8, 1.2, size=4)]
        person.present = (True, True, False, *(a is not None for a in appetites))
        person.levels = [*person.levels[:2], 0, *(n if a else 0 for n, a in zip(levels, appetites))]
        person.growth = (*person.growth[:2], 0, *(round(a.growth*r) if a else 0 for a,r in zip(appetites,rates)))
        person.weights = (*person.weights[:2], 0., *(round(a.weight*w,3) if a else 0. for a,w in zip(appetites,weights)))
        person.curiosity_strength = profile.curiosity * variant.curiosity_multiplier if variant.curiosity else 0.


def scoring_for(scoring: Scoring, specific: bool) -> Scoring:
    if not specific:
        return scoring
    extra = Curve() if scoring.name == "uniform" else Curve(0., .8)
    return Scoring(scoring.name, (*scoring.curves[:4], extra, extra, Curve()))


def novelty(last_visit: int | None, tick: int) -> float:
    return 1. if last_visit is None else -expm1(-max(0, tick - last_visit) / NOVELTY_RECOVERY)


def room_novelty(person: "Inhabitant", room: int, tick: int, environment: Environment) -> float:
    if room == 0 or room == environment.room_at.get(person.position, 0):
        return 0.
    return novelty(person.last_visits.get(room), tick)


def activity_relief(person: "Inhabitant", opportunity: Opportunity, nominal: tuple[float, ...],
                    effect: float) -> tuple[float, ...]:
    selective = person.variant is not None and person.variant.selective
    amounts = SPECIFIC_RELIEF[opportunity.activity] if person.variant and person.variant.specific else nominal
    return tuple(amount * opportunity.quality * (1. if selective and i < 2 else effect) if person.present[i] else 0.
                 for i, amount in enumerate(amounts))
