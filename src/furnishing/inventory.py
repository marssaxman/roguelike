"""Room-local activity demand, induced demand, stopping and inventory offerings."""

from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from math import isfinite
from numpy.random import default_rng

from furnishing.activities import ACTIVITIES, ActivityDemand, room_affordances
from furnishing.assemblies import AssemblyConstruction, AssemblyKind, OfferingKind, build_assembly, feasible_assembly
from furnishing.model import Decision, Draw, FurnishingFloor, Kind, Layout, Placement, Site
from furnishing.geometry import RoomAccess, SizedOffering, area_of, poses_for, sizes_for, wall_backed
from furnishing.placement import RectObserver, place_offering

OFFERING_KINDS: tuple[OfferingKind, ...] = (
    Kind.RANGE, Kind.WORKTABLE, AssemblyKind.DINING_SET, Kind.CUPBOARD,
    AssemblyKind.WRITING_STATION, Kind.BOOKCASE, Kind.CHAIR,
    Kind.BED, Kind.BEDSIDE_STAND, Kind.BATHTUB, Kind.WASHSTAND,
    Kind.SETTEE, Kind.ARMCHAIR, Kind.CHEST,
)
MATRIX: dict[str, dict[OfferingKind, float]] = {
    "cooking": {Kind.RANGE: 5, Kind.WORKTABLE: 4, Kind.CUPBOARD: 2},
    "eating": {Kind.WORKTABLE: 0., AssemblyKind.DINING_SET: 5, Kind.CUPBOARD: 1},
    "reading": {AssemblyKind.WRITING_STATION: 1, Kind.BOOKCASE: 4, Kind.CHAIR: 3},
    "writing": {Kind.WORKTABLE: 1, Kind.CUPBOARD: 1, AssemblyKind.WRITING_STATION: 5, Kind.BOOKCASE: 2},
    "sleeping": {Kind.BED: 5, Kind.BEDSIDE_STAND: 2, Kind.CUPBOARD: 1, Kind.CHAIR: 1, Kind.CHEST: 1},
    "bathing": {Kind.BATHTUB: 5, Kind.WASHSTAND: 3, Kind.CUPBOARD: 1, Kind.CHAIR: 1},
    "lounging": {Kind.SETTEE: 4, Kind.ARMCHAIR: 4, Kind.WORKTABLE: 1, Kind.BOOKCASE: 1},
    "storage": {Kind.CHEST: 5, Kind.CUPBOARD: 3, Kind.BOOKCASE: 2},
}
# Keep the original activity-row totals, including the eating row's
# redistribution to dining sets. Multiplication order is intentional.
ROW_TOTALS = dict(zip(ACTIVITIES, (10, 8, 7, 10, 10, 8, 8, 8)))
ROW_SCALES = {name: ROW_TOTALS[name] / sum(row.values()) for name, row in MATRIX.items()}
REPETITION: dict[OfferingKind, float] = {
    Kind.RANGE: 5., Kind.DESK: 3., AssemblyKind.WRITING_STATION: 3.,
    AssemblyKind.DINING_SET: 2.5, Kind.WORKTABLE: 1.5, Kind.CUPBOARD: 1.5,
    Kind.BOOKCASE: .5, Kind.CHAIR: 1.,
    Kind.BED: 3., Kind.BEDSIDE_STAND: 1.5, Kind.BATHTUB: 5., Kind.WASHSTAND: 3.,
    Kind.SETTEE: 2., Kind.ARMCHAIR: 1.5, Kind.CHEST: 1.,
}
SAFETY_DRAWS = 128


@dataclass(frozen=True)
class InventorySettings:
    activities: ActivityDemand = (1, 0, 0, 0)
    seed: int = 11
    spaciousness: float = 1.

    def __post_init__(self) -> None:
        if len(self.activities) not in (4, 8) or any(not isfinite(a) or a < 0 for a in self.activities):
            raise ValueError("Four or eight finite nonnegative activity intensities are required.")
        if not isfinite(sum(a * ROW_TOTALS[name] for a,name in zip(self.activities,ACTIVITIES))):
            raise ValueError("Activity demand exceeds numeric range.")
        if not isfinite(self.spaciousness) or self.spaciousness < 0 or self.seed < 0:
            raise ValueError("Invalid inventory seed or spaciousness.")


@dataclass(frozen=True)
class OfferingDemand:
    kind: OfferingKind
    contributions: tuple[float, ...]
    induced: float
    satisfied: float
    count: int
    weight: float
    exclusion: str | None
    probability: float
    repetition: float = 1.

    @property
    def initial(self) -> float:
        return sum(self.contributions)

    @property
    def divisor(self) -> float:
        return 1 + self.repetition * self.count


@dataclass(frozen=True)
class InventoryDecision:
    index: int
    occupied: int
    reachable_clear: int
    demands: tuple[OfferingDemand, ...]
    stop_weight: float
    stop_probability: float
    quantile: float
    selected: OfferingKind | None
    reason: str | None = None
    members: tuple[Placement, ...] = ()
    assembly: AssemblyConstruction | None = None


def local_floor(floor: FurnishingFloor, room_id: int) -> FurnishingFloor:
    return replace(floor, walkable=floor.analysis.rooms[room_id].tiles)


def feasible(state: RoomAccess, kind: Kind, checkpoint: Callable[[], None]) -> bool:
    for size in sizes_for(kind):
        checkpoint()
        for pose in poses_for(SizedOffering(0, kind, size)):
            anchors = state.supported_anchors(pose) if wall_backed(pose) else state.room.tiles
            for anchor in sorted(anchors - state.occupied.keys()):
                if isinstance(state.inspect(kind, anchor, pose), Site):
                    return True
    return False


def decision_weights(floor: FurnishingFloor, room_id: int, placed: Sequence[Placement],
                     settings: InventorySettings, index: int,
                     checkpoint: Callable[[], None],
                     acquisitions: Counter[OfferingKind] | None = None,
                     dining_tables: frozenset[int] = frozenset()) -> InventoryDecision:
    placed = tuple(p for p in placed if p.site.room_id == room_id)
    room = floor.analysis.rooms[room_id]
    occupied = sum(area_of(p.offering) for p in placed)
    evidence = room_affordances(floor, room_id, placed)
    gross: dict[Kind, float] = defaultdict(float)
    residual: dict[Kind, float] = defaultdict(float)
    for identity, seats in evidence.desks.items():
        if evidence.uses[identity].available:
            gross[Kind.CHAIR] += 3
            residual[Kind.CHAIR] += 3 if not seats else 0
    dining = settings.activities[1]
    for identity, seats in evidence.tables.items():
        desired = min(4., .5 * evidence.uses[identity].available) * dining / (.5 + dining)
        pressure = .25 if identity not in dining_tables else 1.
        gross[Kind.CHAIR] += pressure * 2 * desired
        residual[Kind.CHAIR] += pressure * 2 * max(0., desired - len(seats))
    for identity, targets in evidence.preparation.items():
        if evidence.uses[identity].standing:
            gross[Kind.WORKTABLE] += 3
            residual[Kind.WORKTABLE] += 3 if not targets else 0
    reading = settings.activities[2]
    for identity, seats in evidence.reading.items():
        if evidence.uses[identity].standing:
            pressure = 2 * reading / (.5 + reading)
            gross[Kind.CHAIR] += pressure
            residual[Kind.CHAIR] += pressure if not seats else 0
    counts: Counter[OfferingKind] = acquisitions if acquisitions is not None else Counter(p.offering.kind for p in placed)
    state = RoomAccess(floor, room, placed)
    demands: list[OfferingDemand] = []
    # A zero suffix cannot induce the new physical kinds. Preserve the
    # established four-activity lottery and summation order in that case.
    active_count = 8 if any(settings.activities[4:]) else 4
    kinds = OFFERING_KINDS if active_count == 8 else OFFERING_KINDS[:7]
    activities = settings.activities[:active_count]
    names = ACTIVITIES[:active_count]
    for kind in kinds:
        contributions = tuple(a * MATRIX[name].get(kind, 0) * ROW_SCALES[name]
                              for a, name in zip(activities, names))
        induced = min(8., gross[kind]) if isinstance(kind,Kind) else 0.
        unmet = min(8., residual[kind]) if isinstance(kind,Kind) else 0.
        repetition = REPETITION[kind]
        weight = (sum(contributions) + unmet) / (1 + repetition * counts[kind])
        exclusion = None
        if weight == 0:
            exclusion = "no demand"
        elif isinstance(kind,AssemblyKind):
            if not feasible_assembly(state,kind,checkpoint):
                exclusion = "no legal assembly"
        elif not feasible(state,kind,checkpoint):
            exclusion = "no legal pose"
        demands.append(OfferingDemand(kind, contributions, induced, induced-unmet,
                                      counts[kind], weight, exclusion, 0., repetition))
    p = occupied / len(room.tiles)
    u = evidence.reachable_clear / len(room.tiles)
    stop = settings.spaciousness * (.25 + 18*p + 40*p*p + 2*(1-u))
    total = sum(d.weight for d in demands if not d.exclusion)
    reason = ("safety bound" if index >= SAFETY_DRAWS else
              "no feasible demand" if not total else None)
    quantile = float(default_rng([settings.seed, index, 1]).random())
    if reason:
        return InventoryDecision(index, occupied, evidence.reachable_clear, tuple(demands),
                                 stop, 1., quantile, None, reason)
    denominator = total + stop
    demands = [replace(d, probability=d.weight/denominator if not d.exclusion else 0.) for d in demands]
    target = quantile
    for demand in demands:
        target -= demand.probability
        if target < 0:
            return InventoryDecision(index, occupied, evidence.reachable_clear, tuple(demands),
                                     stop, stop/denominator, quantile, demand.kind)
    return InventoryDecision(index, occupied, evidence.reachable_clear, tuple(demands),
                             stop, stop/denominator, quantile, None, "STOP drawn")


def furnish_room(floor: FurnishingFloor, room_id: int, settings: InventorySettings, *,
                       observer: Callable[[InventoryDecision], None] | None = None,
                       placement_observer: RectObserver | None = None,
                       checkpoint: Callable[[], None] = lambda: None,
                       initial: Sequence[Placement] = (),
                       retain_decisions: bool = True) -> tuple[Layout, InventoryDecision]:
    """Generate one room from its own seed and activities.

    Initial placements in this room are retained and count as individual
    acquisitions. Other rooms' objects are ignored. The inventory observer
    receives each acquisition and the terminal decision. A placement observer
    receives legal primary poses and rejection reasons at each acquisition.
    By default the returned layout includes each physical assembly member's
    decision. Disable retain_decisions to keep only the committed placements.
    """
    floor = local_floor(floor, room_id)
    placed = [p for p in initial if p.site.room_id == room_id]
    decisions: list[Decision] = []
    acquisitions: Counter[OfferingKind] = Counter(p.offering.kind for p in placed)
    dining_tables: set[int] = set()
    for index in range(SAFETY_DRAWS + 1):
        checkpoint()
        choice = decision_weights(floor, room_id, placed, settings, index, checkpoint, acquisitions,
                                  frozenset(dining_tables))
        if choice.selected is None:
            if observer:
                observer(choice)
            return Layout(tuple(placed), tuple(decisions)), choice
        identity = max((p.offering.id for p in placed), default=0) + 1
        kind = choice.selected
        if isinstance(kind,AssemblyKind):
            step,info,candidates,rejected = build_assembly(
                floor,room_id,kind,placed,identity,settings.seed,index,
                settings.activities[1],checkpoint,placement_observer is not None)
            choice = replace(choice,members=step.placements[len(placed):],assembly=info)
            if observer:
                observer(choice)
            if placement_observer:
                placement_observer(step.decisions[0],candidates,rejected)
            if kind is AssemblyKind.DINING_SET:
                dining_tables.add(identity)
        else:
            if observer:
                observer(choice)
            size_q = float(default_rng([settings.seed, index, 2]).random())
            pose_q = float(default_rng([settings.seed, index, 3]).random())
            catalog = sizes_for(kind)
            offering = SizedOffering(identity, kind, catalog[int(size_q*len(catalog))], size_q)
            step = place_offering(floor, Draw(offering, pose_q), room_id=room_id,
                                               initial=placed, observer=placement_observer,
                                               checkpoint=checkpoint)
        if not step.decisions[0].selected:
            raise RuntimeError("Feasibility probe disagreed with placement legality.")
        acquisitions[kind] += 1
        placed = list(step.placements)
        if retain_decisions:
            decisions.extend(step.decisions)
    raise AssertionError("Inventory safety termination failed.")
