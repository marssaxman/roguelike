"""Provisional visual interpretations of the bundled artwork."""
from dataclasses import dataclass

from art_ids import FloorMaterial as F, WallMaterial as W


@dataclass(frozen=True)
class Floor:
    family: str
    quality: float
    warmth: float
    light: float
    bold: float
    name: str


@dataclass(frozen=True)
class Wall:
    grade: str
    warmth: float
    light: float
    bold: float
    name: str


#             family    finish cool→warm dark→light quiet→bold   visual shorthand
FLOORS = {
    F.STONE_1:      Floor("paving", .84, .05, .79, .82, "Turquoise glaze"),
    F.STONE_2:      Floor("paving", .40, .36, .57, .20, "Dove grey"),
    F.STONE_3:      Floor("paving", .21, .38, .39, .38, "Olive slate"),
    F.STONE_4:      Floor("paving", .06, .22, .17, .29, "Blue charcoal"),
    F.WARM_STONE_1: Floor("paving", .89, .85, .83, .80, "Sulphur gold"),
    F.WARM_STONE_2: Floor("paving", .48, .62, .62, .19, "Putty"),
    F.WARM_STONE_3: Floor("paving", .30, .53, .39, .39, "Pewter with oxblood joints"),
    F.WARM_STONE_4: Floor("paving", .13, .71, .19, .32, "Claret charcoal"),
    F.WOOD_1:       Floor("boards", .50, .77, .73, .38, "Peach maple"),
    F.WOOD_2:       Floor("boards", .65, .98, .55, .76, "Amber varnish"),
    F.WOOD_3:       Floor("boards", .16, .71, .42, .22, "Weathered oak"),
    F.WOOD_4:       Floor("boards", .83, .91, .38, .87, "Cherry with indigo seams"),
}
WALLS = {
    W.BRICK_1:      Wall("dressed", .06, .88, .63, "Ice blue ashlar"),
    W.BRICK_2:      Wall("dressed", .23, .63, .38, "Silver blue brick"),
    W.BRICK_3:      Wall("dressed", .04, .41, .76, "Cobalt brick"),
    W.BRICK_4:      Wall("dressed", .30, .20, .32, "Smoked violet brick"),
    W.WARM_BRICK_1: Wall("dressed", .86, .86, .67, "Gilt ashlar"),
    W.WARM_BRICK_2: Wall("dressed", .72, .68, .41, "Honey brick"),
    W.WARM_BRICK_3: Wall("dressed", .96, .48, .74, "Red ochre brick"),
    W.WARM_BRICK_4: Wall("dressed", .70, .25, .32, "Clinker brick"),
    W.ROCK_1:       Wall("rough", .15, .75, .57, "Frosted rubble"),
    W.ROCK_2:       Wall("rough", .27, .46, .45, "Blue rubble"),
    W.ROCK_3:       Wall("rough", .46, .27, .30, "Grey rubble"),
    W.ROCK_4:       Wall("rough", .61, .12, .24, "Sooty rubble"),
    W.ROCK_5:       Wall("rough", .97, .70, .99, "Amber and gold breccia"),
    W.ROCK_6:       Wall("rough", .89, .56, .90, "Coral breccia"),
    W.ROCK_7:       Wall("rough", .59, .43, .97, "Vermilion and lapis"),
    W.ROCK_8:       Wall("rough", .56, .28, .59, "Umber and lapis"),
    W.STRIPE_1:     Wall("paneling", .31, .98, .13, "Milk paint"),
    W.STRIPE_2:     Wall("paper", .88, .91, .79, "Lemon with scarlet trim"),
    W.STRIPE_3:     Wall("paper", .62, .89, .78, "Lemon with lime trim"),
    W.STRIPE_4:     Wall("paper", .05, .83, .78, "Aqua silk"),
    W.STRIPE_5:     Wall("paper", .87, .74, .66, "Apricot stripe"),
    W.STRIPE_6:     Wall("paper", .49, .67, .92, "Chartreuse and gold"),
    W.STRIPE_7:     Wall("paneling", .19, .62, .41, "Powder blue stripe"),
    W.STRIPE_8:     Wall("paper", .99, .59, .92, "Tangerine stripe"),
    W.STRIPE_9:     Wall("paneling", .44, .45, .51, "Moss and pewter slats"),
    W.STRIPE_10:    Wall("paper", .04, .49, .67, "Cornflower stripe"),
    W.STRIPE_11:    Wall("paneling", .60, .51, .24, "Taupe slats"),
    W.STRIPE_12:    Wall("paper", .35, .36, .63, "Holly stripe"),
}

Tone = tuple[float, float, float]  # Warmth, lightness, boldness.


def distance(s: Floor | Wall, tone: Tone, quality_cost: float = 0.) -> float:
    warmth, light, bold = tone
    return quality_cost + (s.warmth - warmth)**2 + .8 * (s.light - light)**2 + .55 * (s.bold - bold)**2


def closest_wall(grade: str, tone: Tone) -> W:
    return min((k for k, s in WALLS.items() if s.grade == grade),
               key=lambda k: distance(WALLS[k], tone))


def closest_floor(family: str, quality: float, tone: Tone, *, current: F | None = None,
                  adjacent: tuple[F, ...] = (), bonus: float = 0.) -> F:
    """Break ties in favor of the current selection, then in catalogue order."""
    def score(k: F) -> tuple[float, bool]:
        s = FLOORS[k]
        cost = distance(s, tone, 2 * (s.quality - quality)**2)
        return cost - bonus * adjacent.count(k), k != current

    return min((k for k, s in FLOORS.items() if s.family == family), key=score)
