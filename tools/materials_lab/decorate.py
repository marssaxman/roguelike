"""Disposable base finishes experiment. Inputs are fixed before styling begins."""
from dataclasses import dataclass
from math import log2

import numpy as np

from floor_analysis import FloorAnalysis
from furnishing.activities import ACTIVITIES, ActivityVector
from furnishing.planning import Array
from generation_seeds import GenerationSeeds, Stream
from map_painter import RoomStyle
from materials import FLOORS, WALLS, Finish, closest
from maze.create import TOWER_STORIES

# Each column is a separate, additive pull per unit share of intended activity.
# Washability is useful at any price. Private rooms can be quite plain or extravagant.
#                formality  boards  lining
PULL = {
    "cooking":     (-.20,   -.45,   -.29),
    "eating":      ( .03,    .02,    .05),
    "reading":     ( .04,    .15,    .12),
    "writing":     ( .02,    .14,    .06),
    "sleeping":    ( .00,    .18,    .12),
    "bathing":     ( .00,   -.46,   -.24),
    "lounging":    ( .22,    .09,    .14),
    "storage":     (-.23,   -.05,   -.19),
}
WEIGHT = {"passage": 1., "door": .24}
ROUNDS = 4
FORMALITY_STRENGTH = .43
PALETTE_STRENGTH = 1.4

# Per matching open passage, in floor and wall order.
BONUSES = {"A": (0., 0.), "B": (.08, 0.), "C": (.12, 0.), "D": (.08, .08)}


@dataclass(frozen=True)
class Draw:
    mix: dict[str, float]
    terms: dict[str, float]
    formality: float
    palette: tuple[float, ...]  # warmth, lightness, boldness, joinery
    boards_roll: float
    lining_roll: float
    contrast: bool


@dataclass(frozen=True)
class Scheme:
    formality: float
    palette: tuple[float, ...]
    boards: float
    lining: float
    wall: Finish
    floor: Finish


def clamp(x: float) -> float:
    return min(1., max(0., x))


def local(seeds: GenerationSeeds, level: int, room: int, intended: ActivityVector,
          area: int, exposure: float) -> Draw:
    rng = seeds.rng(Stream.DECORATION, floor=level, key=(1, room))
    mix = {a: v/sum(intended) for a, v in zip(ACTIVITIES, intended)}
    terms = dict(base=.48, activity=sum(v*PULL[a][0] for a, v in mix.items()),
                 area=.055*log2(area/42), exposure=.14*(exposure-.25),
                 height=.11*((level-1)/(TOWER_STORIES-1)-.5), chance=float(rng.normal(0, .24)))
    return Draw(mix, terms, clamp(sum(terms.values())), tuple(rng.random(4).tolist()),
                rng.random(), rng.random(), rng.random() < .22)


def connections(analysis: FloorAnalysis, ids: tuple[int, ...]) -> Array:
    index = {r: i for i, r in enumerate(ids)}
    weights = np.zeros((len(ids), len(ids)))
    for r in ids:
        for o in analysis.rooms[r].openings:
            if o.neighbor is not None:
                weights[index[r], index[o.neighbor]] += WEIGHT[o.kind]
    return weights


def influence(weights: Array, strength: float) -> Array:
    """Relax the identity. Each row then gives all local draws' shares at that room."""
    anchor = np.eye(len(weights))
    neighbors = strength * weights
    divisor = 1 + neighbors.sum(axis=1, keepdims=True)
    shares = anchor
    for _ in range(ROUNDS):
        shares = (anchor + neighbors @ shares) / divisor
    return shares


def correlated(analysis: FloorAnalysis, draws: dict[int, Draw]) -> dict[int, tuple[float, tuple[float, ...]]]:
    ids = tuple(draws)
    weights = connections(analysis, ids)
    f = influence(weights, FORMALITY_STRENGTH) @ [draws[r].formality for r in ids]
    shares = influence(weights, PALETTE_STRENGTH)
    # For independent centered draws, averaging reduces SD by the row's L2 norm.
    # Restore the spread of the palette so busy junctions don't all fade to grey.
    colors = np.array([draws[r].palette for r in ids]) - .5
    palette = (.5 + (shares @ colors) / np.linalg.norm(shares, axis=1, keepdims=True)).clip(0, 1)
    return {r: (clamp(float(f[i])), tuple(palette[i].tolist())) for i, r in enumerate(ids)}


def scheme(draw: Draw, f: float, palette: tuple[float, ...]) -> Scheme:
    warmth, light, bold, joinery = palette
    # Family probabilities can lean strongly either way without excluding exceptions.
    boards = .49 + .60*(joinery-.5) + sum(v*PULL[a][1] for a, v in draw.mix.items())
    lining = .42 + .49*(joinery-.5) + .68*(f-.5) + sum(v*PULL[a][2] for a, v in draw.mix.items())
    boards = min(.97, max(.03, boards))
    lining = min(.97, max(.03, lining))
    wall = Finish("lining" if draw.lining_roll < lining else "masonry",
                  f, warmth, clamp(light+.09), clamp(.22+.68*bold+.34*(f-.5)))
    # Usually echo the wall in a darker key. Sometimes reverse its temperature.
    floor = Finish("boards" if draw.boards_roll < boards else "paving",
                   f, 1-warmth if draw.contrast else warmth, clamp(light-.09),
                   clamp(.10+.65*bold+.28*(f-.5)))
    return Scheme(f, palette, boards, lining, wall, floor)


def refine(analysis: FloorAnalysis, targets: dict[int, Scheme], preferred: dict[int, RoomStyle],
           floor_bonus: float, wall_bonus: float) -> dict[int, RoomStyle]:
    """Visit each room once. Earlier rooms already have their final materials."""
    styles = preferred.copy()
    for r in sorted(styles):
        neighbors = [styles[o.neighbor] for o in analysis.rooms[r].openings
                     if o.kind == "passage" and o.neighbor is not None]
        if not neighbors:
            continue
        floor, wall = styles[r].floor, styles[r].wall
        if floor_bonus:
            floor = closest(targets[r].floor, FLOORS, current=floor, bonus=floor_bonus,
                            adjacent=tuple(s.floor for s in neighbors))
        if wall_bonus:
            wall = closest(targets[r].wall, WALLS, current=wall, bonus=wall_bonus,
                           adjacent=tuple(s.wall for s in neighbors))
        styles[r] = RoomStyle(floor, wall)
    return styles
