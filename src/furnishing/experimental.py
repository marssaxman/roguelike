"""The activity-lab vocabulary extension, with the original four-row catalog intact."""

from furnishing.model import Kind

EXTRA_ACTIVITIES = ("sleeping", "bathing", "lounging", "storage")
ExpandedActivityVector = tuple[float, float, float, float, float, float, float, float]

EXTRA_KINDS = (
    Kind.BED, Kind.BEDSIDE_STAND, Kind.BATHTUB, Kind.WASHSTAND,
    Kind.SETTEE, Kind.ARMCHAIR, Kind.CHEST,
)

EXTRA_MATRIX: dict[str, dict[Kind, float]] = {
    "sleeping": {Kind.BED: 5, Kind.BEDSIDE_STAND: 2, Kind.CUPBOARD: 1, Kind.CHAIR: 1, Kind.CHEST: 1},
    "bathing": {Kind.BATHTUB: 5, Kind.WASHSTAND: 3, Kind.CUPBOARD: 1, Kind.CHAIR: 1},
    "lounging": {Kind.SETTEE: 4, Kind.ARMCHAIR: 4, Kind.WORKTABLE: 1, Kind.BOOKCASE: 1},
    "storage": {Kind.CHEST: 5, Kind.CUPBOARD: 3, Kind.BOOKCASE: 2},
}
EXTRA_ROW_TOTALS = dict(zip(EXTRA_ACTIVITIES, (10, 8, 8, 8)))
EXTRA_REPETITION: dict[Kind, float] = {
    Kind.BED: 3., Kind.BEDSIDE_STAND: 1.5, Kind.BATHTUB: 5., Kind.WASHSTAND: 3.,
    Kind.SETTEE: 2., Kind.ARMCHAIR: 1.5, Kind.CHEST: 1.,
}
EXTRA_SIZES: dict[Kind, tuple[tuple[int, int], ...]] = {
    Kind.BED: ((1, 2), (2, 3)),
    Kind.BATHTUB: ((1, 2), (1, 3)),
    Kind.SETTEE: ((1, 2), (1, 3)),
    Kind.CHEST: ((1, 1), (1, 2)),
}
