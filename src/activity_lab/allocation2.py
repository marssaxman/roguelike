"""Experiment two's five conditions; the original allocator remains the implementation."""

from collections.abc import Hashable, Mapping
from enum import Enum
from math import sqrt
from typing import TypeVar

from numpy.random import Generator

from activity_lab.allocation import Allocation, Condition, Parameters, allocate

Room = TypeVar("Room", bound=Hashable)
Activity = TypeVar("Activity", bound=Hashable)


class Method(str, Enum):
    A = "A"
    B = "B"
    E = "E"
    F = "F"
    G = "G"


def beta_fraction(quantile: float) -> float:
    """Inverse CDF for Beta(1, 2), computed stably at small quantiles."""
    return quantile / (1 + sqrt(1 - quantile))


def distribute(areas: Mapping[Room, int], totals: Mapping[Activity, float], method: Method,
               parameters: Parameters, rng: Generator) -> Allocation[Room, Activity]:
    if method is Method.G:
        return allocate(areas, totals, Condition.F, parameters, rng, stick_fraction=beta_fraction)
    return allocate(areas, totals, Condition(method.value), parameters, rng)
