"""The experiment's explicit utility matrix and destination selection."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from household.discomfort import ORIGINAL, Scoring
from household.environment import Activity, Environment, Opportunity
from household.habituation import BASELINE, HabituationConfig
from household.motivation import EXERCISE, EXERCISE_RATE, activity_relief, room_novelty, scoring_for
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
    Activity.WALK: ActivityRule(100, (0.,)*4),
}


@dataclass(frozen=True)
class Candidate:
    opportunity: Opportunity | None
    utility: float
    steps: int
    approach: Position
    baseline_utility: float
    effectiveness: float
    benefits: tuple[float, ...] = ()
    exercise: float = 0.
    curiosity: float = 0.


@dataclass(frozen=True)
class Decision:
    alternatives: tuple[Candidate, ...]
    unavailable: int
    unreachable: int
    baseline_chosen: Candidate
    needs: tuple[float, ...] = ()
    # For each physiological need: nominal, unhabituated reachable, and predicted net relief.
    relief_options: tuple[tuple[float, float, float], ...] = ()
    selective: bool = False

    @property
    def chosen(self) -> Candidate:
        return self.alternatives[0]


def contributions(needs: tuple[float, ...], weights: tuple[float, ...],
                  opportunity: Opportunity, effectiveness: float, scoring: Scoring) -> tuple[float, ...]:
    return tuple(scoring.benefit(i, need, weight, amount * opportunity.quality * effectiveness)
                 for i, (need, weight, amount) in enumerate(zip(needs, weights, RULES[opportunity.activity].satisfaction)))


def utility(actor: "Inhabitant", opportunity: Opportunity, steps: int, effectiveness: float = 1., scoring: Scoring = ORIGINAL) -> float:
    if scoring != ORIGINAL:
        return sum(contributions(actor.needs, actor.weights, opportunity, effectiveness, scoring)) - steps * TRAVEL_COST
    relief = RULES[opportunity.activity].satisfaction
    return sum(need * weight * min(need, amount * opportunity.quality * effectiveness)
               for need, weight, amount in zip(actor.needs, actor.weights, relief)) - steps * TRAVEL_COST


def experimental_benefits(actor: "Inhabitant", opportunity: Opportunity, steps: int, effect: float,
                          scoring: Scoring, environment: Environment, tick: int,
                          needs: tuple[float, ...] | None = None) -> tuple[tuple[float, ...], float, float]:
    levels = actor.needs if needs is None else needs
    if len(scoring.curves) < len(levels):
        scoring = scoring_for(scoring, True)
    amounts = activity_relief(actor, opportunity, RULES[opportunity.activity].satisfaction, effect)
    benefits = tuple(scoring.benefit(i, need, weight, amount)
                     for i, (need, weight, amount) in enumerate(zip(levels, actor.weights, amounts)))
    exercise = 0.
    if len(levels) > EXERCISE and actor.present[EXERCISE]:
        exercise = scoring.benefit(EXERCISE, levels[EXERCISE], actor.weights[EXERCISE],
                                  steps * MOVE_TICKS * EXERCISE_RATE / NEED_SCALE)
    room = environment.room_at.get(opportunity.position, 0)
    curiosity = actor.curiosity_strength * room_novelty(actor, room, tick, environment) if actor.curiosity_strength else 0.
    return benefits, exercise, curiosity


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


def decide(actor: "Inhabitant", people: list["Inhabitant"], environment: Environment,
           config: HabituationConfig = BASELINE, tick: int = 0, scoring: Scoring = ORIGINAL,
           diagnostics: bool = False) -> tuple[Decision, list[Position]]:
    others = [other for other in people if other is not actor]
    occupied = {other.position for other in others}
    reservations = [other.plan for other in others if other.plan is not None]
    reserved_positions = {goal.position for goal in reservations}
    routes = environment.routes(actor.position, occupied)
    candidates = (*environment.opportunities, *company_opportunities(environment, others))
    if actor.variant and (actor.variant.exercise or actor.variant.curiosity):
        current_room = environment.room_at.get(actor.position, 0)
        walking = []
        for room, destinations in environment.room_destinations.items():
            if room == current_room and not actor.variant.exercise:
                continue
            # One reachable, unreserved representative per room (up to three
            # fixed central positions), using the ordinary distance field.
            for point in destinations:
                if point != actor.position and point not in occupied and point not in reserved_positions and point in routes.distances:
                    walking.append(Opportunity(Activity.WALK, point))
                    break
        candidates += tuple(walking)
    unavailable = unreachable = 0
    best: dict[Activity, Candidate] = {}
    baseline_best: dict[Activity, Candidate] = {}
    effects: dict[tuple[Activity, int], float] = {}
    experimental = actor.variant is not None and actor.variant.selective
    needs = actor.needs
    relief_options = [[0., 0., 0.] for _ in range(2)]
    for opportunity in candidates:
        if diagnostics:
            rule = RULES[opportunity.activity]
            for i in range(2):
                net = rule.satisfaction[i] * opportunity.quality - actor.growth[i] * rule.duration / NEED_SCALE
                relief_options[i][0] = max(relief_options[i][0], net)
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
        activity = opportunity.activity
        baseline_score = utility(actor, opportunity, steps, scoring=scoring) if not experimental else 0.
        effect = 1.
        if config.enabled:
            key = activity, steps
            if key not in effects:
                effects[key] = actor.habituation.predicted(activity, tick, steps * MOVE_TICKS,
                                                           RULES[activity].duration, config)
            effect = effects[key]
        if experimental:
            benefits, exercise, curiosity = experimental_benefits(actor, opportunity, steps, effect, scoring, environment, tick, needs)
            score = sum(benefits) + exercise + curiosity - steps * TRAVEL_COST
            if effect != 1.:
                base, _, _ = experimental_benefits(actor, opportunity, steps, 1., scoring, environment, tick, needs)
                baseline_score = sum(base) + exercise + curiosity - steps * TRAVEL_COST
            else:
                baseline_score = score
        else:
            benefits, exercise, curiosity = (), 0., 0.
            score = utility(actor, opportunity, steps, effect, scoring) if effect != 1. else baseline_score
        if diagnostics:
            rule = RULES[activity]
            for i in range(2):
                growth = actor.growth[i] * rule.duration / NEED_SCALE
                gross = rule.satisfaction[i] * opportunity.quality
                relief_options[i][1] = max(relief_options[i][1], gross - growth)
                relief_options[i][2] = max(relief_options[i][2], gross * (1. if experimental else effect) - growth)
        candidate = Candidate(opportunity, score, steps, point, baseline_score, effect, benefits, exercise, curiosity)
        if opportunity.activity not in best or candidate.utility > best[opportunity.activity].utility:
            best[opportunity.activity] = candidate
        if config.enabled and (activity not in baseline_best or baseline_score > baseline_best[activity].baseline_utility):
            baseline_best[activity] = candidate
    # Stable first-best tie behavior and one representative per activity.
    # Idle wins exact ties with activity; many equivalent sites get no extra draw.
    idle = Candidate(None, IDLE_UTILITY, 0, actor.position, IDLE_UTILITY, 1.)
    ranked = tuple(sorted([idle, *best.values()], key=lambda c: -c.utility))
    chosen = ranked[0]
    path = routes.path(chosen.opportunity, chosen.approach) if chosen.opportunity is not None else []
    baseline_chosen = max([idle, *baseline_best.values()], key=lambda c: c.baseline_utility) if config.enabled else chosen
    return Decision(ranked, unavailable, unreachable, baseline_chosen, actor.needs,
                    tuple((v[0], v[1], v[2]) for v in relief_options) if diagnostics else (), experimental), path
