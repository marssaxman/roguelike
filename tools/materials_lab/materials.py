"""Interpretations of the bundled artwork. Only this table knows which finishes exist."""
from dataclasses import dataclass
from typing import TypeVar

from art_ids import FloorMaterial as F, WallMaterial as W


@dataclass(frozen=True)
class Finish:
    family: str
    quality: float
    warmth: float
    light: float
    bold: float  # Strength of color and pattern, independent of cost.


@dataclass(frozen=True)
class Swatch(Finish):
    name: str


#             family    finish cool→warm dark→light quiet→bold   visual shorthand
FLOORS = {
    F.STONE_1:      Swatch("paving", .84, .05, .79, .82, "Turquoise glaze"),
    F.STONE_2:      Swatch("paving", .40, .36, .57, .20, "Dove grey"),
    F.STONE_3:      Swatch("paving", .21, .38, .39, .38, "Olive slate"),
    F.STONE_4:      Swatch("paving", .06, .22, .17, .29, "Blue charcoal"),
    F.WARM_STONE_1: Swatch("paving", .89, .85, .83, .80, "Sulphur gold"),
    F.WARM_STONE_2: Swatch("paving", .48, .62, .62, .19, "Putty"),
    F.WARM_STONE_3: Swatch("paving", .30, .53, .39, .39, "Pewter with oxblood joints"),
    F.WARM_STONE_4: Swatch("paving", .13, .71, .19, .32, "Claret charcoal"),
    F.WOOD_1:       Swatch("boards", .50, .77, .73, .38, "Peach maple"),
    F.WOOD_2:       Swatch("boards", .65, .98, .55, .76, "Amber varnish"),
    F.WOOD_3:       Swatch("boards", .16, .71, .42, .22, "Weathered oak"),
    F.WOOD_4:       Swatch("boards", .83, .91, .38, .87, "Cherry with indigo seams"),
}
WALLS = {
    W.BRICK_1:      Swatch("masonry", .60, .06, .88, .63, "Ice blue ashlar"),
    W.BRICK_2:      Swatch("masonry", .37, .23, .63, .38, "Silver blue brick"),
    W.BRICK_3:      Swatch("masonry", .54, .04, .41, .76, "Cobalt brick"),
    W.BRICK_4:      Swatch("masonry", .18, .30, .20, .32, "Smoked violet brick"),
    W.WARM_BRICK_1: Swatch("masonry", .65, .86, .86, .67, "Gilt ashlar"),
    W.WARM_BRICK_2: Swatch("masonry", .41, .72, .68, .41, "Honey brick"),
    W.WARM_BRICK_3: Swatch("masonry", .37, .96, .48, .74, "Red ochre brick"),
    W.WARM_BRICK_4: Swatch("masonry", .22, .70, .25, .32, "Clinker brick"),
    W.ROCK_1:       Swatch("masonry", .29, .15, .75, .57, "Frosted rubble"),
    W.ROCK_2:       Swatch("masonry", .15, .27, .46, .45, "Blue rubble"),
    W.ROCK_3:       Swatch("masonry", .05, .46, .27, .30, "Grey rubble"),
    W.ROCK_4:       Swatch("masonry", .02, .61, .12, .24, "Sooty rubble"),
    W.ROCK_5:       Swatch("masonry", .95, .97, .70, .99, "Amber and gold breccia"),
    W.ROCK_6:       Swatch("masonry", .70, .89, .56, .90, "Coral breccia"),
    W.ROCK_7:       Swatch("masonry", .86, .59, .43, .97, "Vermilion and lapis"),
    W.ROCK_8:       Swatch("masonry", .48, .56, .28, .59, "Umber and lapis"),
    W.STRIPE_1:     Swatch("lining", .35, .31, .98, .13, "Milk paint"),
    W.STRIPE_2:     Swatch("lining", .81, .88, .91, .79, "Lemon with scarlet trim"),
    W.STRIPE_3:     Swatch("lining", .78, .62, .89, .78, "Lemon with lime trim"),
    W.STRIPE_4:     Swatch("lining", .72, .05, .83, .78, "Aqua silk"),
    W.STRIPE_5:     Swatch("lining", .68, .87, .74, .66, "Apricot stripe"),
    W.STRIPE_6:     Swatch("lining", .74, .49, .67, .92, "Chartreuse and gold"),
    W.STRIPE_7:     Swatch("lining", .51, .19, .62, .41, "Powder blue stripe"),
    W.STRIPE_8:     Swatch("lining", .77, .99, .59, .92, "Tangerine stripe"),
    W.STRIPE_9:     Swatch("lining", .40, .44, .45, .51, "Moss and pewter slats"),
    W.STRIPE_10:    Swatch("lining", .63, .04, .49, .67, "Cornflower stripe"),
    W.STRIPE_11:    Swatch("lining", .39, .60, .51, .24, "Taupe slats"),
    W.STRIPE_12:    Swatch("lining", .57, .35, .36, .63, "Holly stripe"),
}

# Provisional construction grades for every wall, including the swatch-based treatments.
WALL_GRADE = {
    W.ROCK_1: 1, W.ROCK_2: 1, W.ROCK_3: 1, W.ROCK_4: 1,
    W.ROCK_5: 1, W.ROCK_6: 1, W.ROCK_7: 1, W.ROCK_8: 1,
    W.BRICK_1: 2, W.BRICK_2: 2, W.BRICK_3: 2, W.BRICK_4: 2,
    W.WARM_BRICK_1: 2, W.WARM_BRICK_2: 2, W.WARM_BRICK_3: 2, W.WARM_BRICK_4: 2,
    W.STRIPE_1: 3, W.STRIPE_7: 3, W.STRIPE_9: 3, W.STRIPE_11: 3,
    W.STRIPE_2: 4, W.STRIPE_3: 4, W.STRIPE_4: 4, W.STRIPE_5: 4,
    W.STRIPE_6: 4, W.STRIPE_8: 4, W.STRIPE_10: 4, W.STRIPE_12: 4,
}
DRESSED_STONE_THRESHOLD = .35
WALLPAPER_THRESHOLD = .55

Key = TypeVar("Key", F, W)


def distance(s: Finish, target: Finish, *, include_quality: bool = True) -> float:
    quality = 2 * (s.quality - target.quality)**2 if include_quality else 0.
    return (quality + (s.warmth - target.warmth)**2
            + .8 * (s.light - target.light)**2 + .55 * (s.bold - target.bold)**2)


def closest(target: Finish, options: dict[Key, Swatch], *, current: Key | None = None,
            adjacent: tuple[Key, ...] = (), bonus: float = 0.) -> Key:
    """Break ties in favor of the current selection, then in catalog order."""
    eligible = (k for k, s in options.items() if s.family == target.family)
    return min(eligible, key=lambda k: (distance(options[k], target) - bonus * adjacent.count(k),
                                        k != current))


def structural_wall(target: Finish, formality: float) -> W:
    if target.family == "masonry":
        grade = 1 if formality < DRESSED_STONE_THRESHOLD else 2
    else:
        grade = 3 if formality < WALLPAPER_THRESHOLD else 4
    return min((k for k in WALLS if WALL_GRADE[k] == grade),
               key=lambda k: distance(WALLS[k], target, include_quality=False))
