"""Six semantic-free allocation mechanisms for the first floor experiment."""

from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from math import fsum, isclose, isfinite
from typing import Generic, TypeVar

from numpy.random import Generator

Room = TypeVar("Room", bound=Hashable)
Activity = TypeVar("Activity", bound=Hashable)


class Condition(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"


@dataclass(frozen=True)
class Parameters:
    q: float = .25
    alpha: float = 2.
    crowding: float = 1 / .03

    def __post_init__(self) -> None:
        if not isfinite(self.q) or self.q <= 0:
            raise ValueError("Increment size must be finite and positive.")
        if any(not isfinite(x) or x < 0 for x in (self.alpha, self.crowding)):
            raise ValueError("Coefficients must be finite and nonnegative.")


@dataclass(frozen=True)
class Allocation(Generic[Room, Activity]):
    matrix: dict[Room, dict[Activity, float]]
    draws: dict[Activity, int]
    quantities: dict[Activity, tuple[float, ...]]


def weight(condition: Condition, area: int, intensity: float, load: float, p: Parameters) -> float:
    if condition is Condition.A:
        return 1.
    result = float(area)
    if condition in (Condition.D, Condition.E):
        result *= 1 + p.alpha * intensity
    if condition in (Condition.C, Condition.E):
        result /= 1 + p.crowding * load / area
    return result


def select(weights: Sequence[float], quantile: float) -> int:
    target = quantile * fsum(weights)
    accumulated = 0.
    for index, value in enumerate(weights):
        accumulated += value
        if target < accumulated:
            return index
    # Floating point summation can round a quantile at the very end.
    return len(weights) - 1


def incremental_sequence(totals: Sequence[float], q: float, rng: Generator) -> tuple[tuple[int, float, float], ...]:
    increments: list[tuple[int, float]] = []
    for activity, total in enumerate(totals):
        whole = int(total / q)
        # Guard against division rounding up to the next integer.
        if whole * q > total:
            whole -= 1
        increments.extend((activity, q) for _ in range(whole))
        remainder = total - whole * q
        if remainder > 0:
            increments.append((activity, remainder))
    order = rng.permutation(len(increments))
    quantiles = rng.random(len(increments))
    return tuple((*increments[int(index)], float(quantile)) for index, quantile in zip(order, quantiles))


def allocate(areas: Mapping[Room, int], totals: Mapping[Activity, float], condition: Condition,
             parameters: Parameters, rng: Generator, *,
             stick_fraction: Callable[[float], float] | None = None) -> Allocation[Room, Activity]:
    """Use caller-supplied stable room and activity order; identities are opaque.

    Restart the same RNG for matched A–E allocations. F uses its own stream.
    The allocator's only architectural observation is each room's tile area.
    """
    if any(area <= 0 for area in areas.values()):
        raise ValueError("Room areas must be positive.")
    if any(not isfinite(t) or t < 0 for t in totals.values()):
        raise ValueError("Activity demands must be finite and nonnegative.")
    if not areas and any(totals.values()):
        raise ValueError("Positive demand requires at least one room.")
    if stick_fraction is not None and condition is not Condition.F:
        raise ValueError("A stick fraction transform requires stick-breaking allocation.")
    rooms, activities = tuple(areas), tuple(totals)
    values = [[0. for _ in activities] for _ in rooms]
    loads = [0. for _ in rooms]
    amounts: list[list[float]] = [[] for _ in activities]

    def assign(activity: int, amount: float, quantile: float) -> None:
        weights = [weight(condition, areas[room], values[i][activity], loads[i], parameters)
                   for i, room in enumerate(rooms)]
        index = select(weights, quantile)
        values[index][activity] += amount
        loads[index] += amount
        amounts[activity].append(amount)

    if condition is Condition.F:
        for activity, total in enumerate(totals.values()):
            remaining = total
            for _ in range(127):
                if remaining <= parameters.q / 2:
                    break
                quantile = float(rng.random())
                fraction = stick_fraction(quantile) if stick_fraction else quantile
                if not 0 <= fraction < 1:
                    raise ValueError("Invalid stick fraction.")
                if fraction == 0:
                    continue
                amount = remaining * fraction
                if amount > 0:
                    assign(activity, amount, float(rng.random()))
                    remaining -= amount
            if remaining > 0:
                assign(activity, remaining, float(rng.random()))
    else:
        for activity, amount, quantile in incremental_sequence(tuple(totals.values()), parameters.q, rng):
            assign(activity, amount, quantile)

    for index, total in enumerate(totals.values()):
        assigned = fsum(row[index] for row in values)
        if not isclose(assigned, total, rel_tol=1e-12, abs_tol=1e-12):
            raise ArithmeticError("Allocated intensity differs from the supplied activity total.")
    return Allocation({room: dict(zip(activities, values[i])) for i, room in enumerate(rooms)},
                      {a: len(amounts[i]) for i, a in enumerate(activities)},
                      {a: tuple(amounts[i]) for i, a in enumerate(activities)})
