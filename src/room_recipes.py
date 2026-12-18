"""Room vocabulary and space requirements for the role planner."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum, IntEnum
from math import isfinite

from floor_analysis import RoomAnalysis


class Function(str, Enum):
    FOOD = "food"
    STORAGE = "storage"
    CIRCULATION = "circulation"
    SLEEPING = "sleeping"
    SECURITY = "security"
    ADMINISTRATION = "administration"
    RECREATION = "recreation"
    MAGIC = "magic"
    HYGIENE = "hygiene"


class Formality(IntEnum):
    SERVICE = 0
    HOUSEHOLD = 1
    DISTINGUISHED = 2
    ROYAL = 3


class Access(str, Enum):
    PUBLIC = "public"
    STAFF = "staff"
    PRIVATE = "private"
    RESTRICTED = "restricted"


@dataclass(frozen=True)
class FurnishingOption:
    # Minimum short and long sides, including space to approach the group.
    minimum_size: tuple[int, int]
    occupied_tiles: int


@dataclass(frozen=True)
class FurnishingNeed:
    purpose: str
    choices: Mapping[str, float]
    required: bool = True


@dataclass(frozen=True)
class RoomRecipe:
    function: Function
    formality: tuple[Formality, Formality]
    access: Access
    minimum_size: tuple[int, int]
    minimum_tiles: int
    weight: float
    cue: str
    # Affinities multiply the weight for an assigned neighbor's recipe ID.
    affinities: Mapping[str, float]
    furnishings: tuple[FurnishingNeed, ...]
    # These are semantic names for future realizations, with relative weights.
    styles: Mapping[str, float]
    residents: Mapping[str, float]
    loot: Mapping[str, float]


# These are space estimates for arrangements, independent of art and entities.
FURNISHING_OPTIONS = {
    "hearth": FurnishingOption((2, 3), 2),
    "oven": FurnishingOption((2, 2), 1),
    "counter": FurnishingOption((2, 3), 3),
    "worktable": FurnishingOption((3, 3), 2),
    "shelves": FurnishingOption((2, 2), 2),
    "cupboard": FurnishingOption((1, 2), 1),
    "barrels": FurnishingOption((2, 2), 2),
    "sink": FurnishingOption((2, 2), 1),
    "bench-group": FurnishingOption((3, 5), 6),
    "trestle-group": FurnishingOption((5, 5), 10),
    "banquet-table-group": FurnishingOption((5, 7), 12),
    "high-seat": FurnishingOption((2, 3), 2),
    "goblets": FurnishingOption((1, 1), 0),
}


RECIPES: Mapping[str, RoomRecipe] = {
    "kitchen": RoomRecipe(
        function=Function.FOOD, formality=(Formality.SERVICE, Formality.HOUSEHOLD),
        access=Access.STAFF, minimum_size=(3, 3), minimum_tiles=9, weight=1,
        cue="A hearth or oven and a reachable preparation surface",
        affinities={"pantry": 6, "mess": 2, "banquet-hall": 2},
        furnishings=(
            FurnishingNeed("cooking", {"hearth": 2, "oven": 3}),
            FurnishingNeed("preparation", {"counter": 3, "worktable": 1}),
            FurnishingNeed("washing", {"sink": 1}, required=False),
            FurnishingNeed("extra storage", {"shelves": 2, "barrels": 1}, required=False),
        ),
        styles={"worn-stone": 3, "brick": 2},
        residents={"cook": 3, "assistant": 2, "rat": 1, "empty": 1},
        loot={"food": 3, "wine": 1, "empty": 1},
    ),
    "pantry": RoomRecipe(
        function=Function.STORAGE, formality=(Formality.SERVICE, Formality.HOUSEHOLD),
        access=Access.STAFF, minimum_size=(2, 2), minimum_tiles=4, weight=1,
        cue="Shelves or cupboards stocked with provisions",
        affinities={"kitchen": 7, "mess": 2},
        furnishings=(
            FurnishingNeed("food storage", {"cupboard": 3, "shelves": 2}),
            FurnishingNeed("bulk storage", {"barrels": 1}, required=False),
        ),
        styles={"worn-stone": 3, "plain-wood": 1},
        residents={"rat": 2, "servant": 1, "empty": 3},
        loot={"food": 4, "wine": 1, "empty": 1},
    ),
    "mess": RoomRecipe(
        function=Function.FOOD, formality=(Formality.SERVICE, Formality.HOUSEHOLD),
        access=Access.STAFF, minimum_size=(3, 7), minimum_tiles=21, weight=1,
        cue="Rows of communal benches and tables",
        affinities={"kitchen": 4, "pantry": 2},
        furnishings=(FurnishingNeed("communal dining", {"bench-group": 3, "trestle-group": 1}),),
        styles={"plain-wood": 3, "worn-stone": 1},
        residents={"guard": 3, "servant": 2, "empty": 1},
        loot={"food": 3, "empty": 1},
    ),
    "banquet-hall": RoomRecipe(
        function=Function.FOOD, formality=(Formality.DISTINGUISHED, Formality.ROYAL),
        access=Access.PUBLIC, minimum_size=(5, 7), minimum_tiles=35, weight=0.5,
        cue="A long ceremonial table and a high seat",
        affinities={"kitchen": 3, "hall": 1.5},
        furnishings=(
            FurnishingNeed("formal dining", {"banquet-table-group": 1}),
            FurnishingNeed("seat of honor", {"high-seat": 1}),
            FurnishingNeed("table decoration", {"goblets": 1}, required=False),
        ),
        styles={"polished-wood": 2, "formal-stone": 2},
        residents={"noble": 2, "servant": 3, "empty": 1},
        loot={"wine": 3, "valuables": 2, "empty": 1},
    ),
    "hall": RoomRecipe(
        function=Function.CIRCULATION, formality=(Formality.SERVICE, Formality.ROYAL),
        access=Access.PUBLIC, minimum_size=(1, 1), minimum_tiles=1, weight=1,
        cue="An open way through the building",
        affinities={}, furnishings=(),
        styles={"worn-stone": 1, "plain-wood": 1},
        residents={"empty": 3, "servant": 1}, loot={"empty": 1},
    ),
}


def _fits(required: tuple[int, int], available: tuple[int, int]) -> bool:
    return required[0] <= available[0] and required[1] <= available[1]


def _validate_weights(recipe_id: str, choices: Mapping[str, float]) -> None:
    for key, weight in choices.items():
        if not key or not isfinite(weight) or weight <= 0:
            raise ValueError(f"{recipe_id}: invalid weight for {key!r}: {weight}")


def validate_recipes(
    recipes: Mapping[str, RoomRecipe], furnishings: Mapping[str, FurnishingOption] = FURNISHING_OPTIONS,
) -> None:
    """Check references and necessary space bounds before attempting a layout."""
    for recipe_id, recipe in recipes.items():
        short, long = recipe.minimum_size
        first, last = recipe.formality
        if not isinstance(first, Formality) or not isinstance(last, Formality) or first > last:
            raise ValueError(f"{recipe_id}: invalid formality range")
        if not 1 <= short <= long or not 1 <= recipe.minimum_tiles <= short * long:
            raise ValueError(f"{recipe_id}: invalid footprint")
        if not isfinite(recipe.weight) or recipe.weight <= 0:
            raise ValueError(f"{recipe_id}: invalid recipe weight")
        for choices in (recipe.affinities, recipe.styles, recipe.residents, recipe.loot):
            _validate_weights(recipe_id, choices)
        if unknown := recipe.affinities.keys() - recipes.keys():
            raise ValueError(f"{recipe_id}: unknown neighboring recipes {sorted(unknown)}")

        minimum_occupied = 0
        for need in recipe.furnishings:
            _validate_weights(recipe_id, need.choices)
            if unknown := need.choices.keys() - furnishings.keys():
                raise ValueError(f"{recipe_id}: unknown furnishing choices {sorted(unknown)}")
            if not need.choices:
                raise ValueError(f"{recipe_id}: no choices for {need.purpose}")
            options = [furnishings[key] for key in need.choices]
            for option in options:
                width, length = option.minimum_size
                if not 1 <= width <= length or not 0 <= option.occupied_tiles <= width * length:
                    raise ValueError(f"{recipe_id}: invalid space estimate for {need.purpose}")
            if need.required:
                fitting = [option for option in options if _fits(option.minimum_size, recipe.minimum_size)]
                if not fitting:
                    raise ValueError(f"{recipe_id}: required {need.purpose} cannot fit the minimum footprint")
                minimum_occupied += min(option.occupied_tiles for option in fitting)
        if minimum_occupied >= recipe.minimum_tiles:
            raise ValueError(f"{recipe_id}: required furnishings leave no room to move in the minimum layout")


def eligible_recipes(
    room: RoomAnalysis, *, recipes: Mapping[str, RoomRecipe] = RECIPES,
    function: Function | None = None, formality: Formality | None = None, access: Access | None = None,
) -> tuple[str, ...]:
    """Find recipes that meet basic requirements using a stable order."""
    short, long = sorted(room.size)
    return tuple(
        recipe_id for recipe_id, recipe in sorted(recipes.items())
        if _fits(recipe.minimum_size, (short, long)) and len(room.tiles) >= recipe.minimum_tiles
        and (function is None or recipe.function is function)
        and (formality is None or recipe.formality[0] <= formality <= recipe.formality[1])
        and (access is None or recipe.access is access)
    )


validate_recipes(RECIPES)
