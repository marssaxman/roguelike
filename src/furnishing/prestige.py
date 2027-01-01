"""Plan room prestige from architecture, intended use and connected rooms."""
from collections.abc import Mapping
from math import log2

from floor_analysis import FloorAnalysis
from furnishing.activities import ACTIVITIES, ActivityVector
from furnishing.planning import RoomExposure
from generation_seeds import GenerationSeeds, Stream
from maze.create import TOWER_STORIES


BASE_PRESTIGE = .60
ACTIVITY_COEFFICIENTS = {
    "cooking": -.20, "eating": .03, "reading": .04, "writing": .02,
    "sleeping": 0., "bathing": 0., "lounging": .22, "storage": -.23,
}
AREA_COEFFICIENT = .055
REFERENCE_AREA = 42
EXPOSURE_COEFFICIENT = .14
REFERENCE_EXPOSURE = .25
HEIGHT_CONTRIBUTION = .35
RANDOM_SD = .15
NEIGHBOR_INFLUENCE = .43
OPENING_WEIGHTS = {"passage": 1., "door": .24}
RELAXATION_ROUNDS = 4


def plan_prestige(analysis: FloorAnalysis, exposure: RoomExposure, assignments: Mapping[int, ActivityVector],
                  seeds: GenerationSeeds, floor: int) -> dict[int, float]:
    """Give each room a local preference, then smooth it across interior openings."""
    if floor == TOWER_STORIES:
        return {r: 1. for r in analysis.rooms}

    height = HEIGHT_CONTRIBUTION * ((floor - 1) / (TOWER_STORIES - 1) - .5)
    local = {}
    for r, traffic in zip(exposure.rooms, exposure.exposure.tolist()):
        intended = assignments[r]
        demand = sum(intended)
        activity = sum(v / demand * ACTIVITY_COEFFICIENTS[a]
                       for a, v in zip(ACTIVITIES, intended)) if demand else 0.
        area = AREA_COEFFICIENT * log2(len(analysis.rooms[r].tiles) / REFERENCE_AREA)
        access = EXPOSURE_COEFFICIENT * (traffic - REFERENCE_EXPOSURE)
        rng = seeds.rng(Stream.PRESTIGE, floor=floor, key=(r,))
        chance = float(rng.standard_normal()) * RANDOM_SD
        local[r] = min(1., max(0., BASE_PRESTIGE + activity + area + access + height + chance))

    current = local
    for _ in range(RELAXATION_ROUNDS):
        updated = {}
        for r, room in analysis.rooms.items():
            # Anchor every round at the original preference, reading only the previous round.
            total, weight = local[r], 1.
            for opening in room.openings:
                if opening.neighbor is not None:
                    w = NEIGHBOR_INFLUENCE * OPENING_WEIGHTS[opening.kind]
                    total += w * current[opening.neighbor]
                    weight += w
            updated[r] = total / weight
        current = updated
    return current
