"""Deferred inventory weights, derived from furnishing.inventory.decision_weights."""
from collections import Counter, defaultdict
from collections.abc import Sequence
from furnishing import FurnishingFloor, Kind, Placement
from furnishing.geometry import area_of
from furnishing.activities import ACTIVITIES, room_affordances
from furnishing.assemblies import OfferingKind
from furnishing.inventory import InventorySettings, OfferingDemand, MATRIX, ROW_SCALES, REPETITION, OFFERING_KINDS

def demand_weights(floor: FurnishingFloor, room_id: int, placed: Sequence[Placement],
                   settings: InventorySettings, acquisitions: Counter[OfferingKind],
                   dining_tables: frozenset[int]) -> tuple[list[OfferingDemand],float]:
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
        demands.append(OfferingDemand(kind, contributions, induced, induced-unmet,
                                      counts[kind], weight, exclusion, 0., repetition))
    p = occupied / len(room.tiles)
    u = evidence.reachable_clear / len(room.tiles)
    stop = settings.spaciousness * (.25 + 18*p + 40*p*p + 2*(1-u))
    return demands,stop
