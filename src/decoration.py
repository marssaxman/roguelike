"""Choose room finishes from intended activities, prestige and architectural openings."""
from dataclasses import dataclass

import numpy as np

from art_ids import FloorMaterial, WallMaterial
from floor_analysis import FloorAnalysis
from furnishing import FurnishedFloor, FurnishedRoom
from furnishing.activities import ACTIVITIES
from furnishing.planning import Array
from generation_seeds import GenerationSeeds, Stream
from map_painter import RoomStyle
from materials import FLOORS, WALLS, Floor, Wall


# Contribution per unit share of intended activity to boards and lining respectively.
PULL = {
    "cooking":  (-.45, -.29),
    "eating":   ( .02,  .05),
    "reading":  ( .15,  .12),
    "writing":  ( .14,  .06),
    "sleeping": ( .18,  .12),
    "bathing":  (-.46, -.24),
    "lounging": ( .09,  .14),
    "storage":  (-.05, -.19),
}
WEIGHT = {"passage": 1., "door": .24}
ROUNDS = 4
PALETTE_STRENGTH = 1.4
FAMILY_STRENGTH = .45
FLOOR_BONUS = .12
DRESSED_STONE_THRESHOLD = .35
WALLPAPER_THRESHOLD = .55

Tone = tuple[float, float, float]  # Warmth, lightness, boldness.


def distance(s: Floor | Wall, tone: Tone, quality_cost: float = 0.) -> float:
    warmth, light, bold = tone
    return quality_cost + (s.warmth - warmth)**2 + .8 * (s.light - light)**2 + .55 * (s.bold - bold)**2


def closest_wall(grade: str, tone: Tone) -> WallMaterial:
    return min((k for k, s in WALLS.items() if s.grade == grade),
               key=lambda k: distance(WALLS[k], tone))


def closest_floor(family: str, quality: float, tone: Tone, *, current: FloorMaterial | None = None,
                  adjacent: tuple[FloorMaterial, ...] = ()) -> FloorMaterial:
    """Break ties in favor of the current selection, then in catalogue order."""
    def score(k: FloorMaterial) -> tuple[float, bool]:
        s = FLOORS[k]
        cost = distance(s, tone, 2 * (s.quality - quality)**2)
        return cost - FLOOR_BONUS * adjacent.count(k), k != current

    return min((k for k, s in FLOORS.items() if s.family == family), key=score)


@dataclass
class Preference:
    mix: dict[str, float]
    local: list[float]
    palette: list[float]
    boards: float
    adjusted: float
    boards_roll: float
    lining: float
    wall: WallMaterial
    floor_tone: Tone

    def _family(self, probability: float) -> str:
        return "boards" if self.boards_roll < probability else "paving"

    @property
    def family(self) -> str:
        return self._family(self.adjusted)

    def independent_floor(self, prestige: float) -> FloorMaterial:
        """The inspector can show the choice before either continuity pass."""
        return closest_floor(self._family(self.boards), prestige, self.floor_tone)


def correlated(analysis: FloorAnalysis, ids: list[int], local: Array) -> Array:
    """Relax the identity to find each original palette's share in each room."""
    index = {r: i for i, r in enumerate(ids)}
    neighbors = np.zeros((len(ids), len(ids)))
    for i, r in enumerate(ids):
        for o in analysis.rooms[r].openings:
            if o.neighbor is not None:
                neighbors[i, index[o.neighbor]] += PALETTE_STRENGTH * WEIGHT[o.kind]
    anchor = np.eye(len(ids))
    divisor = 1 + neighbors.sum(axis=1, keepdims=True)
    shares = anchor
    for _ in range(ROUNDS):
        shares = (anchor + neighbors @ shares) / divisor
    # Averaging independent centered draws shrinks SD by the row's L2 norm.
    spread = np.linalg.norm(shares, axis=1, keepdims=True)
    palette: Array = .5 + (shares @ (local - .5)) / spread
    return palette.clip(0, 1)


def clamp(x: float) -> float:
    return min(1., max(0., x))


def preference(room: FurnishedRoom, draws: list[float], palette: list[float]) -> Preference:
    boards_roll, lining_roll, contrast = draws[4:]
    warmth, light, bold, joinery = palette
    prestige = room.prestige
    demand = sum(room.intended)
    mix = {a: v/demand if demand else 0. for a, v in zip(ACTIVITIES, room.intended)}
    boards = .49 + .60*(joinery-.5) + sum(v*PULL[a][0] for a, v in mix.items())
    lining = .42 + .49*(joinery-.5) + .68*(prestige-.5) + sum(v*PULL[a][1] for a, v in mix.items())
    boards = min(.97, max(.03, boards))
    lining = min(.97, max(.03, lining))

    if lining_roll < lining:
        grade = "paneling" if prestige < WALLPAPER_THRESHOLD else "paper"
    else:
        grade = "rough" if prestige < DRESSED_STONE_THRESHOLD else "dressed"
    wall = closest_wall(grade, (warmth, clamp(light+.09), clamp(.22+.68*bold+.34*(prestige-.5))))
    tone = (1-warmth if contrast < .22 else warmth, clamp(light-.09), clamp(.10+.65*bold+.28*(prestige-.5)))
    return Preference(mix, draws[:4], palette, boards, boards, boards_roll, lining, wall, tone)


def decorate(
    furnished: FurnishedFloor, seeds: GenerationSeeds, level: int,
) -> tuple[dict[int, RoomStyle], dict[int, Preference]]:
    """Choose the floor and wall for each room and return the preferences behind them."""
    analysis = furnished.architecture.analysis
    rooms = furnished.rooms
    ids = sorted(rooms)
    # Four palette coordinates, then the boards, lining and temperature contrast rolls.
    draws = np.array([seeds.rng(Stream.DECORATION, floor=level, key=(1, r)).random(7) for r in ids])
    palettes = correlated(analysis, ids, draws[:, :4])
    goals = {r: preference(rooms[r], draw, palette)
             for r, draw, palette in zip(ids, draws.tolist(), palettes.tolist())}
    passages = {r: tuple(o.neighbor for o in analysis.rooms[r].openings
                         if o.kind == "passage" and o.neighbor is not None) for r in ids}

    # Both passes see earlier updates in ascending room ID order. Reuse the original roll.
    for r in ids:
        neighbors = passages[r]
        if neighbors:
            pressure = sum(1 if goals[n].family == "boards" else -1 for n in neighbors) / len(neighbors)
            p = goals[r].boards
            goals[r].adjusted = p + FAMILY_STRENGTH * min(p, 1-p) * pressure

    floors = {r: closest_floor(g.family, rooms[r].prestige, g.floor_tone) for r, g in goals.items()}
    for r in ids:
        adjacent = tuple(floors[n] for n in passages[r])
        if adjacent:
            floors[r] = closest_floor(goals[r].family, rooms[r].prestige, goals[r].floor_tone,
                                      current=floors[r], adjacent=adjacent)
    return {r: RoomStyle(floors[r], goals[r].wall) for r in ids}, goals
