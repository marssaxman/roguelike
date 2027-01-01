"""Derive craftsmanship from room prestige and physical acquisition identities."""
from enum import Enum
from random import Random

from furnishing.assemblies import groups_for
from furnishing.floor import FurnishedRoom


class Craftsmanship(str, Enum):
    PLAIN = "plain"
    COMFORTABLE = "comfortable"
    EXTRAVAGANT = "extravagant"


# Plain, comfortable and extravagant, at equal prestige intervals from 0 to 1.
PROBABILITIES = (
    (.90, .09, .01),
    (.65, .31, .04),
    (.20, .60, .20),
    (.04, .31, .65),
    (.01, .09, .90),
)


def grade_probabilities(prestige: float) -> tuple[float, ...]:
    position = prestige * (len(PROBABILITIES) - 1)
    lower = min(int(position), len(PROBABILITIES) - 2)
    fraction = position - lower
    return tuple((1 - fraction) * a + fraction * b
                 for a, b in zip(PROBABILITIES[lower], PROBABILITIES[lower + 1]))


def room_craftsmanship(room: FurnishedRoom) -> dict[int, Craftsmanship]:
    """Give each assembly or standalone object one draw keyed by its primary ID."""
    weights = grade_probabilities(room.prestige)
    grades = {}
    for group in groups_for(room.placements, room.assemblies):
        primary = group[0].offering.id
        rng = Random(f"craftsmanship:{room.seed}:{primary}")
        grade = rng.choices(tuple(Craftsmanship), weights=weights)[0]
        for item in group:
            grades[item.offering.id] = grade
    return grades
