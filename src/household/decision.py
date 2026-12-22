"""The experiment's explicit utility matrix and destination selection."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from household.environment import Activity, Environment, Opportunity
from maze.basemap import Position

if TYPE_CHECKING:
    from household.simulation import Inhabitant

NEEDS = ("Hunger", "Fatigue", "Boredom", "Loneliness")
NEED_SCALE = 1_000_000
MOVE_TICKS = 100
IDLE_TICKS = 300
TRAVEL_COST = .012
IDLE_UTILITY = .10
MAX_BLOCKED_ATTEMPTS = 3
TRAVEL_GRACE_STEPS = 10
PASSIVE_COMPANY_RATE = 15  # millionths of need per tick
BASE_GROWTH = (30, 20, 35, 25)  # millionths of need per tick


@dataclass(frozen=True)
class ActivityRule:
    duration: int
    satisfaction: tuple[float, float, float, float]


# Total nominal relief over an uninterrupted activity, before continued growth.
RULES = {
    Activity.EAT: ActivityRule(900, (.80, .04, .04, 0.)),
    Activity.REST: ActivityRule(1800, (0., .48, .15, 0.)),
    Activity.SLEEP: ActivityRule(3200, (0., .9, .08, 0.)),
    Activity.READ: ActivityRule(1500, (0., .12, .75, 0.)),
    Activity.COMPANY: ActivityRule(1200, (0., 0., .32, .75)),
}


@dataclass(frozen=True)
class Candidate:
    opportunity: Opportunity | None
    utility: float
    steps: int
    approach: Position


@dataclass(frozen=True)
class Decision:
    alternatives: tuple[Candidate, ...]
    unavailable: int
    unreachable: int

    @property
    def chosen(self) -> Candidate:
        return self.alternatives[0]


def utility(actor: "Inhabitant", opportunity: Opportunity, steps: int) -> float:
    relief = RULES[opportunity.activity].satisfaction
    return sum(need * weight * min(need, amount * opportunity.quality)
               for need, weight, amount in zip(actor.needs, actor.weights, relief)) - steps * TRAVEL_COST


def company_opportunities(environment: Environment, others: list["Inhabitant"]) -> list[Opportunity]:
    opportunities = []
    for other in others:
        if other.mode == "Travel":
            continue
        x, y = other.position
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                point = x + dx, y + dy
                if point != other.position and point in environment.walkable and environment.near(point, other.position):
                    opportunities.append(Opportunity(Activity.COMPANY, point, companion=other.id))
    return opportunities


def decide(actor: "Inhabitant", people: list["Inhabitant"], environment: Environment) -> tuple[Decision, list[Position]]:
    others = [other for other in people if other is not actor]
    occupied = {other.position for other in others}
    reservations = [other.plan for other in others if other.plan is not None]
    reserved_positions = {goal.position for goal in reservations}
    routes = environment.routes(actor.position, occupied)
    candidates = (*environment.opportunities, *company_opportunities(environment, others))
    unavailable = unreachable = 0
    best: dict[Activity, Candidate] = {}
    for opportunity in candidates:
        if (opportunity.position in occupied or opportunity.position in reserved_positions
                or (opportunity.furnishing is not None and
                    sum(goal.furnishing == opportunity.furnishing for goal in reservations) >= opportunity.capacity)):
            unavailable += 1
            continue
        approach = routes.approach(opportunity)
        if approach is None:
            unreachable += 1
            continue
        steps, point = approach
        candidate = Candidate(opportunity, utility(actor, opportunity, steps), steps, point)
        if opportunity.activity not in best or candidate.utility > best[opportunity.activity].utility:
            best[opportunity.activity] = candidate
    # Stable first-best tie behavior and one representative per activity.
    # Idle wins exact ties with activity; many equivalent sites get no extra draw.
    idle = Candidate(None, IDLE_UTILITY, 0, actor.position)
    ranked = tuple(sorted([idle, *best.values()], key=lambda c: -c.utility))
    chosen = ranked[0]
    path = routes.path(chosen.opportunity, chosen.approach) if chosen.opportunity is not None else []
    return Decision(ranked, unavailable, unreachable), path
