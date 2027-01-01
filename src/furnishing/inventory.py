"""Demand-driven room-local acquisition using the selected placement catalogue."""
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import cached_property
from math import isfinite
from random import Random

from furnishing.activities import ACTIVITIES, ActivityDemand, room_affordances
from furnishing.assemblies import AssemblyKind, OfferingKind, FurnitureAssembly
from furnishing.catalogue import RoomCatalogue, lottery
from furnishing.geometry import area_of
from furnishing.model import FurnishingFloor, Kind, Placement
from furnishing.placement import acquire
from furnishing.reflow import reflow

OFFERING_KINDS: tuple[OfferingKind, ...] = (
    Kind.RANGE, Kind.WORKTABLE, AssemblyKind.DINING_SET, Kind.CUPBOARD,
    AssemblyKind.WRITING_STATION, Kind.BOOKCASE, Kind.CHAIR,
    AssemblyKind.SLEEPING, Kind.CABINET, Kind.BATHTUB, Kind.WASHSTAND,
    Kind.SETTEE, Kind.ARMCHAIR, Kind.CHEST,
)
MATRIX: dict[str, dict[OfferingKind, float]] = {
    "cooking": {Kind.RANGE: 5, Kind.WORKTABLE: 4, Kind.CUPBOARD: 2},
    "eating": {AssemblyKind.DINING_SET: 5, Kind.CUPBOARD: 1},
    "reading": {AssemblyKind.WRITING_STATION: 1, Kind.BOOKCASE: 4, Kind.CHAIR: 3},
    "writing": {Kind.WORKTABLE: 1, Kind.CUPBOARD: 1, AssemblyKind.WRITING_STATION: 5, Kind.BOOKCASE: 2},
    "sleeping": {AssemblyKind.SLEEPING: 5, Kind.CABINET: 2, Kind.CUPBOARD: 1, Kind.CHAIR: 1, Kind.CHEST: 1},
    "bathing": {Kind.BATHTUB: 5, Kind.WASHSTAND: 3, Kind.CUPBOARD: 1, Kind.CHAIR: 1},
    "lounging": {Kind.SETTEE: 4, Kind.ARMCHAIR: 4, Kind.WORKTABLE: 1, Kind.BOOKCASE: 1},
    "storage": {Kind.CHEST: 4, Kind.CABINET: 1, Kind.CUPBOARD: 3, Kind.BOOKCASE: 2},
}
# Normalize each activity to its intended total offering weight.
ROW_TOTALS = dict(zip(ACTIVITIES, (10, 8, 7, 10, 10, 8, 8, 8)))
ROW_SCALES = {name: ROW_TOTALS[name] / sum(row.values()) for name, row in MATRIX.items()}
SELECTION_STRENGTH = 1.
PRESTIGE_AFFINITY: dict[OfferingKind, float] = {
    Kind.RANGE: 0., Kind.WORKTABLE: -.3, AssemblyKind.DINING_SET: .2, Kind.CUPBOARD: -.3,
    AssemblyKind.WRITING_STATION: .4, Kind.BOOKCASE: .4, Kind.CHAIR: 0.,
    AssemblyKind.SLEEPING: 0., Kind.CABINET: .4, Kind.BATHTUB: 1., Kind.WASHSTAND: -1.,
    Kind.SETTEE: .6, Kind.ARMCHAIR: .4, Kind.CHEST: -.5,
}
REPETITION: dict[OfferingKind, float] = {
    Kind.RANGE: 5., AssemblyKind.WRITING_STATION: 3.,
    AssemblyKind.DINING_SET: 2.5, Kind.WORKTABLE: 1.5, Kind.CUPBOARD: 1.5,
    Kind.BOOKCASE: .5, Kind.CHAIR: 1.,
    AssemblyKind.SLEEPING: 3., Kind.CABINET: 1.5, Kind.BATHTUB: 5., Kind.WASHSTAND: 3.,
    Kind.SETTEE: 2., Kind.ARMCHAIR: 1.5, Kind.CHEST: 1.,
}
SAFETY_DRAWS = 128


@dataclass(frozen=True)
class InventorySettings:
    activities: ActivityDemand = (1, 0, 0, 0)
    seed: int = 11
    spaciousness: float = 1.
    # The furnishing experiment varies these independently. Production stays neutral.
    selection_prestige: float = .5
    generosity_prestige: float = .5

    def __post_init__(self) -> None:
        if len(self.activities) not in (4, 8) or any(not isfinite(a) or a < 0 for a in self.activities):
            raise ValueError("Four or eight finite nonnegative activity intensities are required.")
        if not isfinite(sum(a * ROW_TOTALS[name] for a,name in zip(self.activities,ACTIVITIES))):
            raise ValueError("Activity demand exceeds numeric range.")
        if not isfinite(self.spaciousness) or self.spaciousness < 0 or self.seed < 0:
            raise ValueError("Invalid inventory seed or spaciousness.")

    @cached_property
    def contributions(self) -> tuple[tuple[OfferingKind, tuple[float, ...]], ...]:
        # Architectural intent stays fixed through all draws in this room.
        return tuple((kind, tuple(a * MATRIX[name].get(kind, 0) * ROW_SCALES[name]
                                  for a, name in zip(self.activities, ACTIVITIES)))
                     for kind in OFFERING_KINDS)

    @cached_property
    def acquisition_contributions(self) -> tuple[tuple[OfferingKind, tuple[float, ...]], ...]:
        if self.selection_prestige == .5:
            return self.contributions
        strength = SELECTION_STRENGTH * (2 * self.selection_prestige - 1)
        factors = {k: 2 ** (strength * affinity) for k, affinity in PRESTIGE_AFFINITY.items()}
        scales = {name: ROW_TOTALS[name] / sum(w * factors[k] for k, w in row.items())
                  for name, row in MATRIX.items()}
        return tuple((k, tuple(a * MATRIX[name].get(k, 0) * factors[k] * scales[name]
                               for a, name in zip(self.activities, ACTIVITIES)))
                     for k in OFFERING_KINDS)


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


@dataclass(frozen=True)
class InventoryDecision:
    index: int
    occupied: int
    reachable_clear: int
    demands: tuple[OfferingDemand, ...]
    stop_weight: float
    stop_probability: float
    selected: OfferingKind | None
    reason: str | None = None
    members: tuple[Placement, ...] = ()
    failed_offerings: tuple[OfferingKind, ...] = ()


@dataclass(frozen=True)
class Layout:
    placements: tuple[Placement, ...]
    decisions: tuple[InventoryDecision, ...] = ()
    assemblies: tuple[FurnitureAssembly, ...] = ()


def demand_weights(floor: FurnishingFloor, room_id: int, placed: Sequence[Placement],
                   settings: InventorySettings, acquisitions: Counter[OfferingKind],
                   dining_tables: frozenset[int]) -> tuple[list[OfferingDemand],float,int,int]:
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
    demands: list[OfferingDemand] = []
    for kind, contributions in settings.acquisition_contributions:
        induced = min(8., gross[kind]) if isinstance(kind,Kind) else 0.
        unmet = min(8., residual[kind]) if isinstance(kind,Kind) else 0.
        repetition = REPETITION[kind]
        weight = (sum(contributions) + unmet) / (1 + repetition * acquisitions[kind])
        exclusion = None
        if weight == 0:
            exclusion = "no demand"
        demands.append(OfferingDemand(kind, contributions, induced, induced-unmet,
                                      acquisitions[kind], weight, exclusion, 0., repetition))
    p = occupied / len(room.tiles)
    u = evidence.reachable_clear / len(room.tiles)
    stop = settings.spaciousness * (.25 + 18*p + 40*p*p + 2*(1-u))
    return demands,stop,occupied,evidence.reachable_clear


def furnish_room(floor: FurnishingFloor, room_id: int, settings: InventorySettings, *,
                 observer: Callable[[InventoryDecision], None] | None = None,
                 checkpoint: Callable[[], None] | None = None,
                 initial: Sequence[Placement] = (),
                 retain_decisions: bool = True) -> tuple[Layout, InventoryDecision]:
    """Generate a finished room. Observed draws describe its acquisition prefix."""
    catalogue = RoomCatalogue(floor, floor.analysis.rooms[room_id])
    layout, terminal = acquire_room(catalogue, settings, observer=observer, checkpoint=checkpoint,
                                    initial=initial, retain_decisions=retain_decisions)
    if checkpoint:
        checkpoint()
    placements = reflow(catalogue, layout.placements, layout.assemblies)
    return replace(layout, placements=placements), terminal


def cabinet_rng(seed: int, identity: int) -> Random:
    return Random(f"cabinet:{seed}:{identity}")


def acquire_room(catalogue: RoomCatalogue, settings: InventorySettings, *,
                 observer: Callable[[InventoryDecision], None] | None = None,
                 checkpoint: Callable[[], None] | None = None,
                 initial: Sequence[Placement] = (),
                 retain_decisions: bool = True) -> tuple[Layout, InventoryDecision]:
    """Fill a fresh catalogue with the room's acquisitions.

    Successful acquisition events contain their physical members, including
    assemblies. Their probabilities describe the initial inventory lottery.
    Failed offerings are removed and retried with fresh random draws.
    """
    floor, room_id = catalogue.floor, catalogue.room.id
    if initial:
        catalogue.commit(tuple(p for p in initial if p.site.room_id == room_id))
    counts: Counter[OfferingKind] = Counter(p.offering.kind for p in catalogue.placed)
    assemblies: list[FurnitureAssembly] = []
    dining: set[int] = set()
    decisions: list[InventoryDecision] = []
    rng = Random((settings.seed << 32) | 0x504C4142)
    # Size targets always use the unadjusted intentions plus gross induced demand.
    size_demand = {k: sum(values) for k, values in settings.contributions}

    for index in range(SAFETY_DRAWS + 1):
        if checkpoint:
            checkpoint()
        # A safety termination occurs before another acquisition can begin.
        demands, stop, occupied, reachable_clear = demand_weights(
            floor, room_id, catalogue.placed, settings, counts, frozenset(dining))
        options = [d for d in demands if d.weight > 0]
        failed: list[OfferingKind] = []
        selected: OfferingKind | None = None
        members: list[Placement] = []
        reason = "safety bound" if index == SAFETY_DRAWS else "no feasible demand"
        if index < SAFETY_DRAWS:
            while options:
                if checkpoint:
                    checkpoint()
                chosen = lottery([d.weight for d in options] + [stop], rng)
                if chosen == len(options):
                    reason = "STOP drawn"
                    break
                demand = options.pop(chosen)
                identity = max((p.offering.id for p in catalogue.placed), default=0) + 1
                # Optional members cannot consume the room's lottery or pose draws.
                cabinets = cabinet_rng(settings.seed, identity) if demand.kind is AssemblyKind.SLEEPING else None
                members = acquire(catalogue, demand.kind, identity,
                                  size_demand[demand.kind] + demand.induced,
                                  settings.activities[1], rng, checkpoint, cabinet_rng=cabinets,
                                  generosity_prestige=settings.generosity_prestige)
                if members:
                    catalogue.commit(members)
                    selected = demand.kind
                    counts[selected] += 1
                    if isinstance(selected, AssemblyKind) and len(members) > 1:
                        assemblies.append(FurnitureAssembly(selected, tuple(p.offering.id for p in members)))
                        if selected is AssemblyKind.DINING_SET:
                            dining.add(identity)
                    reason = ""
                    break
                failed.append(demand.kind)
        if observer is not None or retain_decisions or selected is None:
            total = sum(d.weight for d in demands if not d.exclusion) + stop
            observed = tuple(replace(d, probability=d.weight/total if total else 0.) for d in demands)
            choice = InventoryDecision(index, occupied, reachable_clear, observed, stop,
                                       stop/total if total else 1., selected, reason or None,
                                       tuple(members), tuple(failed))
            if observer:
                observer(choice)
            if selected is None:
                return Layout(tuple(catalogue.placed), tuple(decisions), tuple(assemblies)), choice
            if retain_decisions:
                decisions.append(choice)
    raise AssertionError("Inventory safety termination failed.")
