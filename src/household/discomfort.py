"""Experiment 3 scoring curves, on the normalized need domain [0, 1]."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Curve:
    linear: float = 0.
    quadratic: float = 1.
    high: float = 0.
    power: int = 6

    def __post_init__(self) -> None:
        if self.power < 2 or any(not isfinite(c) or c < 0 for c in (self.linear, self.quadratic, self.high)):
            raise ValueError("Discomfort requires nonnegative finite coefficients and a power of at least two.")

    def value(self, need: float) -> float:
        return self.linear * need + self.quadratic * need * need + self.high * need ** self.power

    def marginal(self, need: float) -> float:
        return self.linear + 2 * self.quadratic * need + self.high * self.power * need ** (self.power - 1)


@dataclass(frozen=True)
class Scoring:
    name: str
    curves: tuple[Curve, ...]

    def benefit(self, index: int, need: float, weight: float, relief: float) -> float:
        if self.name == "original":
            return need * weight * min(need, relief)
        curve = self.curves[index]
        return weight * (curve.value(need) - curve.value(max(0., need - relief)))

    def pressures(self, needs: tuple[float, ...], weights: tuple[float, ...]) -> tuple[float, ...]:
        # In the original utility the coefficient of uncapped relief is w*n.
        return tuple(w * (n if self.name == "original" else curve.marginal(n))
                     for n, w, curve in zip(needs, weights, self.curves))


ORIGINAL = Scoring("original", (Curve(0., .5),) * 4)
UNIFORM = Scoring("uniform", (Curve(),) * 4)
URGENCY = Scoring("urgency", (
    Curve(0., .8, 2.),
    Curve(0., .9, 1.25),
    Curve(0., .8),
    Curve(.25, .75),
))
SCORING = {model.name: model for model in (ORIGINAL, UNIFORM, URGENCY)}
