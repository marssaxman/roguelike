"""Room-local activity demand, induced demand, stopping and inventory offerings."""

from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from math import isfinite
from numpy.random import default_rng

from furnishing_activities import ACTIVITIES, ActivityVector, room_affordances
from furnishing_assemblies import AssemblyConstruction, AssemblyKind, OfferingKind, build_assembly, feasible_assembly
from furnishing_circulation import CirculationRules
from furnishing_experiment import Decision, Draw, ExperimentFloor, Kind, Layout, Placement, Site
from furnishing_geometry import RoomAccess, SizedOffering, area_of, poses_for, sizes_for
from furnishing_rectangles import RectObserver, generate_rectangular_layout
from furnishing_space import SpaceRules

MATRIX: dict[str, dict[Kind, int]] = {
    "cooking": {Kind.RANGE: 5, Kind.WORKTABLE: 3, Kind.CUPBOARD: 2},
    "eating": {Kind.WORKTABLE: 3, Kind.CUPBOARD: 1, Kind.CHAIR: 4},
    "reading": {Kind.DESK: 1, Kind.BOOKCASE: 4, Kind.CHAIR: 2},
    "writing": {Kind.WORKTABLE: 1, Kind.CUPBOARD: 1, Kind.DESK: 4, Kind.BOOKCASE: 2, Kind.CHAIR: 2},
}
ASSEMBLY_OFFERINGS: tuple[OfferingKind, ...] = (
    Kind.RANGE, Kind.WORKTABLE, AssemblyKind.DINING_SET, Kind.CUPBOARD,
    AssemblyKind.WRITING_STATION, Kind.BOOKCASE, Kind.CHAIR,
)
ASSEMBLY_MATRIX: dict[str, dict[OfferingKind, float]] = {
    "cooking": {Kind.RANGE: 5, Kind.WORKTABLE: 4, Kind.CUPBOARD: 2},
    "eating": {Kind.WORKTABLE: 1, AssemblyKind.DINING_SET: 5, Kind.CUPBOARD: 1},
    "reading": {AssemblyKind.WRITING_STATION: 1, Kind.BOOKCASE: 4, Kind.CHAIR: 3},
    "writing": {Kind.WORKTABLE: 1, Kind.CUPBOARD: 1, AssemblyKind.WRITING_STATION: 5, Kind.BOOKCASE: 2},
}
WORKTABLE_REMOVALS = {
    "7AB-E0": ("eating",),
    "7AB-W0": ("writing",),
    "7AB-EW0": ("eating", "writing"),
}
ASSEMBLY_MATRICES = {
    "7A": ASSEMBLY_MATRIX,
    "7AB": ASSEMBLY_MATRIX,
    **{condition: {name: {**row, Kind.WORKTABLE: 0.} if name in removed else row
                   for name, row in ASSEMBLY_MATRIX.items()}
       for condition, removed in WORKTABLE_REMOVALS.items()},
}
ROW_SCALES = {
    condition: {name: sum(MATRIX[name].values())/sum(row.values()) for name,row in matrix.items()}
    for condition,matrix in ASSEMBLY_MATRICES.items()
}
REPETITION: dict[OfferingKind, float] = {
    Kind.RANGE: 5., Kind.DESK: 3., AssemblyKind.WRITING_STATION: 3.,
    AssemblyKind.DINING_SET: 2.5, Kind.WORKTABLE: 1.5, Kind.CUPBOARD: 1.5,
    Kind.BOOKCASE: .5, Kind.CHAIR: 1.,
}
INVENTORY_CONDITIONS = ("6A", "6B", "6C", "7A", "7B", "7AB", *WORKTABLE_REMOVALS)
ASSEMBLY_CONDITIONS = tuple(ASSEMBLY_MATRICES)
DIFFERENTIATED_CONDITIONS = ("7B", "7AB", *WORKTABLE_REMOVALS)
POLICY = CirculationRules("adaptive", True, False)
SAFETY_DRAWS = 128


@dataclass(frozen=True)
class InventorySettings:
    activities: ActivityVector = (1, 0, 0, 0)
    seed: int = 11
    condition: str = "6A"
    density: float = .15
    spaciousness: float = 1.

    def __post_init__(self) -> None:
        if len(self.activities) != 4 or any(not isfinite(a) or a < 0 for a in self.activities):
            raise ValueError("Four finite nonnegative activity intensities are required.")
        if not isfinite(sum(a * sum(MATRIX[name].values()) for a,name in zip(self.activities,ACTIVITIES))):
            raise ValueError("Activity demand exceeds numeric range.")
        if self.condition not in INVENTORY_CONDITIONS:
            raise ValueError("Unknown inventory condition.")
        if not 0 <= self.density <= 1 or not isfinite(self.spaciousness) or self.spaciousness < 0 or self.seed < 0:
            raise ValueError("Invalid inventory density, seed or spaciousness.")


@dataclass(frozen=True)
class KindDemand:
    kind: OfferingKind
    contributions: tuple[float, ...]
    induced: float
    satisfied: float
    count: int
    weight: float
    exclusion: str | None
    probability: float

    @property
    def divisor(self) -> float:
        return 1 + self.count

    @property
    def initial(self) -> float:
        return sum(self.contributions)


@dataclass(frozen=True)
class OfferingDemand(KindDemand):
    repetition: float = 1.

    @property
    def divisor(self) -> float:
        return 1 + self.repetition * self.count


@dataclass(frozen=True)
class InventoryDecision:
    index: int
    occupied: int
    budget: int | None
    reachable_clear: int
    demands: tuple[KindDemand, ...]
    stop_weight: float
    stop_probability: float
    quantile: float
    selected: OfferingKind | None
    reason: str | None = None


@dataclass(frozen=True)
class OfferingDecision(InventoryDecision):
    members: tuple[Placement, ...] = ()
    assembly: AssemblyConstruction | None = None


def nominal_budget(area: int, density: float) -> int:
    return max(1, round(area * density)) if density else 0


def local_floor(floor: ExperimentFloor, room_id: int) -> ExperimentFloor:
    return replace(floor, walkable=floor.analysis.rooms[room_id].tiles)


def feasible(state: RoomAccess, kind: Kind, checkpoint: Callable[[], None]) -> bool:
    for size in sizes_for(kind, extended=True):
        checkpoint()
        for pose in poses_for(SizedOffering(0, kind, size)):
            anchors = state.supported_anchors(pose) if pose.back else state.room.tiles
            for anchor in sorted(anchors - state.occupied.keys()):
                if isinstance(state.inspect(kind, anchor, pose), Site):
                    return True
    return False


def decision_weights(floor: ExperimentFloor, room_id: int, placed: Sequence[Placement],
                     settings: InventorySettings, index: int,
                     checkpoint: Callable[[], None],
                     acquisitions: Counter[OfferingKind] | None = None,
                     dining_tables: frozenset[int] = frozenset()) -> InventoryDecision:
    placed = tuple(p for p in placed if p.site.room_id == room_id)
    room = floor.analysis.rooms[room_id]
    occupied = sum(area_of(p.offering) for p in placed)
    budget = nominal_budget(len(room.tiles), settings.density) if settings.condition in ("6A","6B") else None
    assemblies = settings.condition in ASSEMBLY_CONDITIONS
    differentiated = settings.condition in DIFFERENTIATED_CONDITIONS
    experiment_seven = assemblies or differentiated
    evidence = room_affordances(floor, room_id, placed)
    gross: dict[Kind, float] = defaultdict(float)
    residual: dict[Kind, float] = defaultdict(float)
    if settings.condition != "6A":
        for identity, seats in evidence.desks.items():
            if evidence.uses[identity].available:
                gross[Kind.CHAIR] += 3
                residual[Kind.CHAIR] += 3 if not seats else 0
        dining = settings.activities[1]
        for identity, seats in evidence.tables.items():
            desired = min(4., .5 * evidence.uses[identity].available) * dining / (.5 + dining)
            pressure = .25 if assemblies and identity not in dining_tables else 1.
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
    state = RoomAccess(floor, room, placed, POLICY)
    demands: list[KindDemand] = []
    kinds: Sequence[OfferingKind] = ASSEMBLY_OFFERINGS if assemblies else tuple(Kind)
    for kind in kinds:
        if assemblies:
            contributions = tuple(a * ASSEMBLY_MATRICES[settings.condition][name].get(kind, 0) * ROW_SCALES[settings.condition][name]
                                  for a,name in zip(settings.activities,ACTIVITIES))
        else:
            assert isinstance(kind,Kind)
            contributions = tuple(a * MATRIX[name].get(kind, 0) for a, name in zip(settings.activities, ACTIVITIES))
        induced = min(8., gross[kind]) if isinstance(kind,Kind) else 0.
        unmet = min(8., residual[kind]) if isinstance(kind,Kind) else 0.
        repetition = REPETITION[kind] if differentiated else 1.
        weight = (sum(contributions) + unmet) / (1 + repetition * counts[kind])
        exclusion = None
        if weight == 0:
            exclusion = "no demand"
        elif isinstance(kind,AssemblyKind):
            if not feasible_assembly(state,kind,checkpoint):
                exclusion = "no legal assembly"
        elif not feasible(state,kind,checkpoint):
            exclusion = "no legal pose"
        demand = KindDemand(kind, contributions, induced, induced-unmet, counts[kind], weight, exclusion, 0.)
        demands.append(OfferingDemand(kind,contributions,induced,induced-unmet,counts[kind],weight,exclusion,0.,repetition)
                       if experiment_seven else demand)
    p = occupied / len(room.tiles)
    u = evidence.reachable_clear / len(room.tiles)
    stop = settings.spaciousness * (.25 + 18*p + 40*p*p + 2*(1-u)) if budget is None else 0.
    total = sum(d.weight for d in demands if not d.exclusion)
    reason = ("budget reached" if budget is not None and occupied >= budget else
              "safety bound" if index >= SAFETY_DRAWS else
              "no feasible demand" if not total else None)
    quantile = float(default_rng([settings.seed, index, 1]).random())
    record_type = OfferingDecision if experiment_seven else InventoryDecision
    if reason:
        return record_type(index, occupied, budget, evidence.reachable_clear, tuple(demands),
                                 stop, 1., quantile, None, reason)
    denominator = total + stop
    demands = [replace(d, probability=d.weight/denominator if not d.exclusion else 0.) for d in demands]
    target = quantile
    for demand in demands:
        target -= demand.probability
        if target < 0:
            return record_type(index, occupied, budget, evidence.reachable_clear, tuple(demands),
                                     stop, stop/denominator, quantile, demand.kind)
    return record_type(index, occupied, budget, evidence.reachable_clear, tuple(demands),
                             stop, stop/denominator, quantile, None, "STOP drawn")


def generate_inventory(floor: ExperimentFloor, room_id: int, settings: InventorySettings, *,
                       observer: Callable[[InventoryDecision], None] | None = None,
                       placement_observer: RectObserver | None = None,
                       checkpoint: Callable[[], None] = lambda: None,
                       initial: Sequence[Placement] = ()) -> tuple[Layout, InventoryDecision]:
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
            assert isinstance(choice,OfferingDecision)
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
            catalog = sizes_for(kind, extended=True)
            offering = SizedOffering(identity, kind, catalog[int(size_q*len(catalog))], size_q)
            step = generate_rectangular_layout(floor, (Draw(offering, pose_q),), room_id=room_id,
                                               alignment=True, rules=SpaceRules(True, True, False),
                                               size_policy="geometry", initial=placed, circulation=POLICY,
                                               intrinsic_size_floor=.05, observer=placement_observer,
                                               checkpoint=checkpoint)
        if not step.decisions[0].selected:
            raise RuntimeError("Feasibility probe disagreed with placement legality.")
        acquisitions[kind] += 1
        placed = list(step.placements)
        decisions.extend(step.decisions)
    raise AssertionError("Inventory safety termination failed.")
