"""Optional observation of a single inhabitant, at actual integration boundaries."""

from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, NamedTuple, TypedDict

from maze.basemap import Position

from household.decision import NEED_SCALE, RULES, TRAVEL_COST, contributions
from household.discomfort import ORIGINAL
from household.motivation import SPECIFIC_RELIEF

if TYPE_CHECKING:
    from household.simulation import Inhabitant, Simulation
    from household.decision import Decision


class Segment(NamedTuple):
    start: int
    end: int
    levels: tuple[int, ...]
    rates: tuple[int, ...]
    end_levels: tuple[int, ...]
    habituation: tuple[float, ...]
    mode: str
    intended: str | None
    room: int
    position: Position


class JourneyBenefits(TypedDict, total=False):
    exercise_benefit: float
    curiosity_benefit: float


class Alternative(JourneyBenefits):
    activity: str
    target: str | None
    destination: Position | None
    destination_room: int | None
    utility: float
    unhabituated_utility: float
    effectiveness: float
    travel_cost: float
    benefits: tuple[float, ...]
    nominal_relief: tuple[float, ...] | None
    quality: float | None


class DecisionRecord(TypedDict):
    tick: int
    needs: tuple[float, ...]
    room: int
    alternatives: list[Alternative]
    unavailable: int
    unreachable: int
    relief_options: tuple[tuple[float, float, float], ...]


SEGMENT_COLUMNS = Segment._fields


@dataclass
class Trace:
    identity: int
    segments: list[Segment] = field(default_factory=list)
    decisions: list[DecisionRecord] = field(default_factory=list)
    events: list[list[object]] = field(default_factory=list)

    def observe(self, simulation: "Simulation", person: "Inhabitant", start: int,
                elapsed: int, levels: tuple[int, ...], rates: list[int]) -> None:
        goal = person.plan
        self.segments.append(Segment(start, start + elapsed, levels, tuple(rates), tuple(person.levels),
                              person.habituation.values_at(start, simulation.config), person.mode,
                              goal.activity.value if goal else None,
                              simulation.environment.room_at.get(person.position, 0), person.position))

    def decision(self, simulation: "Simulation", person: "Inhabitant", decision: "Decision") -> None:
        alternatives: list[Alternative] = []
        for candidate in decision.alternatives:
            goal = candidate.opportunity
            benefits = candidate.benefits or (contributions(decision.needs, person.weights, goal, candidate.effectiveness,
                                     simulation.scoring) if goal else (0.,) * len(person.levels))
            record: Alternative = {
                "activity": goal.activity.value if goal else "Idle",
                "target": goal.label if goal else None,
                "destination": goal.position if goal else None,
                "destination_room": simulation.environment.room_at.get(goal.position, 0) if goal else None,
                "utility": candidate.utility, "unhabituated_utility": candidate.baseline_utility,
                "effectiveness": candidate.effectiveness, "travel_cost": candidate.steps * TRAVEL_COST,
                "benefits": benefits, "nominal_relief": (SPECIFIC_RELIEF[goal.activity] if person.variant and person.variant.specific else RULES[goal.activity].satisfaction) if goal else None,
                "quality": goal.quality if goal else None,
            }
            if simulation.variant is not None:
                record["exercise_benefit"] = candidate.exercise
                record["curiosity_benefit"] = candidate.curiosity
            alternatives.append(record)
        self.decisions.append({"tick": simulation.time, "needs": decision.needs,
                               "room": simulation.environment.room_at.get(person.position, 0),
                               "alternatives": alternatives, "unavailable": decision.unavailable,
                               "unreachable": decision.unreachable, "relief_options": decision.relief_options})

    def report(self, simulation: "Simulation") -> dict[str, object]:
        person = simulation.people[self.identity]
        data: dict[str, object] = {"person": person.name, "id": self.identity, "weights": person.weights,
                "growth_per_tick": person.growth, "scoring": simulation.scoring.name,
                "scoring_curves": [asdict(curve) for curve in simulation.scoring.curves]
                                  if simulation.scoring != ORIGINAL else None,
                "habituation": simulation.config.name, "rise_ticks": simulation.config.rise_ticks,
                "recovery_ticks": simulation.config.recovery_ticks, "need_scale": NEED_SCALE,
                "segment_columns": SEGMENT_COLUMNS, "segments": self.segments, "decisions": self.decisions,
                "events": self.events, "ticks": simulation.time}
        if simulation.variant is not None:
            data.update(variant=simulation.variant.name, need_names=person.need_names, present=person.present,
                        curiosity_strength=person.curiosity_strength)
        return data
