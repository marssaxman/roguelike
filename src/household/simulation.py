"""Deterministic event clock and inhabitants for Household Lab."""

from collections import Counter, deque
from dataclasses import dataclass, field
from heapq import heapify, heappop, heappush

import numpy as np

from household.decision import (BASE_GROWTH, IDLE_TICKS, MAX_BLOCKED_ATTEMPTS, MOVE_TICKS,
                                NEED_SCALE, PASSIVE_COMPANY_RATE, RULES, TRAVEL_GRACE_STEPS, Decision, decide)
from household.discomfort import ORIGINAL, Scoring
from household.environment import Activity, Environment, Opportunity
from household.habituation import BASELINE, Habituation, HabituationConfig
from household.metrics import PersonMetrics, Selection, integrate_need
from household.motivation import (EXERCISE, EXERCISE_RATE, LEGACY_NEEDS, SPECIFIC_NEEDS, Variant,
                                  activity_relief, configure_people, scoring_for, room_novelty)
from household.spatial import SpatialMetrics
from household.trace import Trace
from household.urgency_metrics import UrgencyMetrics, net_relief, SUBSTANTIAL
from maze.basemap import Position

NAMES = ("Ada", "Basil", "Celia", "Dorian", "Edith", "Felix", "Greta", "Hugh", "Iris", "Jasper", "Kit", "Lucy")


@dataclass
class Inhabitant:
    id: int
    name: str
    position: Position
    levels: list[int]
    growth: tuple[int, ...]
    weights: tuple[float, ...]
    ready: int = 0
    mode: str = "Idle"
    plan: Opportunity | None = None
    path: list[Position] = field(default_factory=list)
    blocked_attempts: int = 0
    travel_deadline: int = 0
    decision: Decision | None = None
    decision_tick: int = 0
    metrics: PersonMetrics = field(default_factory=PersonMetrics)
    habituation: Habituation = field(default_factory=Habituation)
    activity_started: int = 0
    relief_blocks: tuple[tuple[int, ...], ...] = ()
    urgency_metrics: UrgencyMetrics = field(default_factory=UrgencyMetrics)
    variant: Variant | None = None
    present: tuple[bool, ...] = (True,) * 4
    curiosity_strength: float = 0.
    last_visits: dict[int, int] = field(default_factory=dict)
    spatial: SpatialMetrics = field(default_factory=SpatialMetrics)
    moving: bool = False

    @property
    def need_names(self) -> tuple[str, ...]:
        return SPECIFIC_NEEDS if self.variant and self.variant.specific else LEGACY_NEEDS

    @property
    def needs(self) -> tuple[float, ...]:
        return tuple(value / NEED_SCALE for value in self.levels)


def make_people(environment: Environment, seed: int, floor: int, population: int) -> list[Inhabitant]:
    positions = sorted(environment.walkable & environment.room_at.keys())
    if not 1 <= population <= len(positions):
        raise ValueError(f"Population must be from 1 to {len(positions)} on this floor.")
    # Laboratory-only stream, independent of generation, simulation and graphics.
    rng = np.random.default_rng(np.random.SeedSequence([seed, floor, 0x484F5553]))
    indices = rng.choice(len(positions), size=population, replace=False)
    return [Inhabitant(i, NAMES[i] if i < len(NAMES) else f"Resident {i + 1}", positions[int(index)],
                       [int(x) for x in rng.integers(120_000, 780_001, size=4)],
                       tuple(round(base * float(rng.uniform(.8, 1.2))) for base in BASE_GROWTH),
                       tuple(round(float(x), 3) for x in rng.uniform(.8, 1.2, size=4)))
            for i, index in enumerate(indices)]


class Simulation:
    def __init__(self, environment: Environment, people: list[Inhabitant], config: HabituationConfig = BASELINE,
                 scoring: Scoring = ORIGINAL, *, diagnostics: bool = False, trace: Trace | None = None,
                 variant: Variant | None = None, profile_seed: tuple[int, int] = (42, 8)) -> None:
        if not people or [p.id for p in people] != list(range(len(people))):
            raise ValueError("Inhabitants require consecutive identities.")
        if len({p.position for p in people}) != len(people) or any(p.position not in environment.walkable for p in people):
            raise ValueError("Inhabitants must start on distinct clear floor tiles.")
        self.environment = environment
        self.people = people
        self.config = config
        self.variant = variant
        self.scoring = scoring_for(scoring, bool(variant and variant.specific))
        self.diagnostics = diagnostics or scoring != ORIGINAL
        self.trace = trace
        self.initial_people = [(p.id, p.name, p.position, tuple(p.levels), p.growth, p.weights) for p in people]
        if variant is not None:
            configure_people(people, variant, *profile_seed)
        self.initial_motivations = [(p.id, p.present, tuple(p.levels), p.growth, p.weights, p.curiosity_strength) for p in people]
        self.time = 0
        self.actions = 0
        self.queue = [(p.ready, p.id) for p in people]
        heapify(self.queue)
        self.events: deque[str] = deque(maxlen=80)
        self.traffic: Counter[Position] = Counter()
        for person in people:
            self.traffic[person.position] += 1
            person.metrics.room_visits[environment.room_at.get(person.position, 0)] += 1
            person.metrics.need_maxima[:] = person.levels
            if variant is not None:
                person.metrics.need_integrals = [0.] * len(person.levels)
                person.metrics.severe_ticks = [0.] * len(person.levels)
                person.urgency_metrics.maximum_ticks = [0.] * len(person.levels)
                room = environment.room_at.get(person.position, 0)
                person.last_visits[room] = 0
                person.spatial.entries.append((0, room, "Initial", False))

    def log(self, person: Inhabitant, message: str) -> None:
        self.events.append(f"{self.time / MOVE_TICKS:7.1f} {person.name}: {message}")
        if self.trace is not None and self.trace.identity == person.id:
            self.trace.events.append([self.time, message, person.position, person.needs])

    def nearby(self, person: Inhabitant) -> bool:
        return any(other is not person and self.environment.near(person.position, other.position)
                   for other in self.people)

    def _integrate_needs(self, person: Inhabitant, rates: list[int], elapsed: int, now: int) -> None:
        metrics = person.metrics
        trace = self.trace if self.trace is not None and self.trace.identity == person.id else None
        levels = tuple(person.levels) if trace else ()
        for i, rate in enumerate(rates):
            end, integral, severe = integrate_need(person.levels[i], rate, elapsed)
            if self.diagnostics:
                goal = person.plan if person.plan and person.mode == person.plan.activity.value else None
                capable = i < 2 and net_relief(goal, person.growth, i) >= SUBSTANTIAL
                person.urgency_metrics.integrate(i, person.levels[i], rate, now, elapsed, severe, person.mode, capable)
            if self.variant is not None and i == EXERCISE and rate < 0:
                person.spatial.exercise_relief += person.levels[i] - end
            person.levels[i] = end
            metrics.need_integrals[i] += integral
            metrics.need_maxima[i] = max(metrics.need_maxima[i], end)
            metrics.severe_ticks[i] += severe
        if trace:
            trace.observe(self, person, now, elapsed, levels, rates)

    def _relieve_needs(self, person: Inhabitant, goal: Opportunity, rates: list[int], tick: int) -> None:
        if not person.relief_blocks:
            # Original fixed-point path, including activities with zero strength.
            rule = RULES[goal.activity]
            if self.variant and self.variant.selective:
                amounts = activity_relief(person, goal, rule.satisfaction, 1.)
                for i, relief in enumerate(amounts):
                    rates[i] -= round(relief * NEED_SCALE / rule.duration)
            else:
                for i, relief in enumerate(rule.satisfaction):
                    rates[i] -= round(relief * goal.quality * NEED_SCALE / rule.duration)
            self._integrate_needs(person, rates, tick - self.time, self.time)
            return
        # Block boundaries are tied to activity start, never to another actor's
        # ready time or a viewer frame. Rates are fixed integer millionths/tick.
        now = self.time
        while now < tick:
            block = (now - person.activity_started) // MOVE_TICKS
            end = min(tick, person.activity_started + (block + 1) * MOVE_TICKS)
            net = [rate - relief for rate, relief in zip(rates, person.relief_blocks[block])]
            self._integrate_needs(person, net, end - now, now)
            now = end

    def _advance_clock(self, tick: int) -> None:
        elapsed = tick - self.time
        if not elapsed:
            return
        for person in self.people:
            metrics = person.metrics
            together = self.nearby(person)
            rates = list(person.growth)
            if self.variant is not None:
                nearby = {other.id for other in self.people if other is not person
                          and self.environment.near(person.position, other.position)}
                person.spatial.observe(person.position, elapsed, nearby)
                if len(rates) > EXERCISE and person.moving and person.present[EXERCISE]:
                    rates[EXERCISE] = -EXERCISE_RATE
            if together:
                if person.present[3]:
                    rates[3] -= PASSIVE_COMPANY_RATE
                metrics.company_ticks += elapsed
            goal = person.plan
            if goal is not None and person.mode == goal.activity.value:
                if goal.activity is not Activity.COMPANY or together:
                    self._relieve_needs(person, goal, rates, tick)
                else:
                    self._integrate_needs(person, rates, elapsed, self.time)
                if goal.kind is not None:
                    metrics.furnishing_ticks[goal.kind.value] += elapsed
            else:
                self._integrate_needs(person, rates, elapsed, self.time)
            metrics.mode_ticks[person.mode] += elapsed
            metrics.room_ticks[self.environment.room_at.get(person.position, 0)] += elapsed
        self.time = tick

    def _schedule(self, person: Inhabitant, duration: int, mode: str, *, moved: bool = False) -> None:
        goal = person.plan
        activity = goal.activity if goal is not None and mode == goal.activity.value else None
        person.habituation.transition(activity if activity is not Activity.WALK else None, self.time, self.config)
        person.moving = moved
        person.relief_blocks = ()
        if activity is not None and goal is not None and self.config.strength(activity):
            person.activity_started = self.time
            factors = person.habituation.relief_factors(activity, self.time, duration, MOVE_TICKS, self.config)
            relief = RULES[activity].satisfaction
            if self.variant and self.variant.selective:
                person.relief_blocks = tuple(tuple(round(amount * NEED_SCALE / duration)
                                                   for amount in activity_relief(person, goal, relief, effect))
                                             for effect in factors)
            else:
                person.relief_blocks = tuple(tuple(round(amount * goal.quality * NEED_SCALE / duration * effect)
                                                   for amount in relief) for effect in factors)
        person.mode = mode
        person.ready = self.time + duration
        heappush(self.queue, (person.ready, person.id))

    def _idle(self, person: Inhabitant) -> None:
        self._schedule(person, IDLE_TICKS, "Idle")

    def _abandon(self, person: Inhabitant, reason: str) -> None:
        assert person.plan is not None
        person.metrics.abandonments[person.plan.activity.value] += 1
        self.log(person, f"abandoned {person.plan.activity.value}: {reason}")
        person.plan = None
        person.path.clear()
        person.blocked_attempts = 0
        self._idle(person)

    def _choose(self, person: Inhabitant) -> None:
        decision, path = decide(person, self.people, self.environment, self.config, self.time, self.scoring,
                                self.diagnostics or self.trace is not None)
        if self.diagnostics:
            person.urgency_metrics.decision(decision, person.growth)
        if self.trace is not None and self.trace.identity == person.id:
            self.trace.decision(self, person, decision)
        person.decision = decision
        if self.variant is not None:
            person.spatial.decision(person)
        person.decision_tick = self.time
        person.metrics.decisions += 1
        person.metrics.unavailable_options += decision.unavailable
        person.metrics.unreachable_options += decision.unreachable
        goal = decision.chosen.opportunity
        baseline_goal = decision.baseline_chosen.opportunity
        if goal != baseline_goal:
            person.metrics.changed_choices += 1
        if (goal.activity if goal else None) != (baseline_goal.activity if baseline_goal else None):
            person.metrics.changed_activity_choices += 1
        person.plan = goal
        person.path = path
        person.blocked_attempts = 0
        person.travel_deadline = self.time + (2 * len(path) + TRAVEL_GRACE_STEPS) * MOVE_TICKS
        if goal is not None:
            person.metrics.selections[goal.activity.value] += 1
            person.metrics.selection_history.append(Selection(
                self.time, goal.activity, goal.position, goal.label, person.needs,
                person.habituation.values_at(self.time, self.config), decision.chosen.effectiveness,
                decision.chosen.utility, decision.chosen.baseline_utility))
            self.log(person, f"seeks {goal.activity.value.lower()} at {goal.label} {goal.position}")

    def _travel(self, person: Inhabitant, goal: Opportunity) -> None:
        occupied = {other.position for other in self.people if other is not person}
        if not person.path or person.path[0] in occupied:
            person.metrics.blocked_moves += 1
            routes = self.environment.routes(person.position, occupied)
            approach = routes.approach(goal) if goal.position not in occupied else None
            if approach is None:
                person.metrics.failed_routes += 1
                person.blocked_attempts += 1
                if person.blocked_attempts >= MAX_BLOCKED_ATTEMPTS:
                    self._abandon(person, "destination blocked")
                else:
                    self._schedule(person, MOVE_TICKS, "Travel")
                return
            person.path = routes.path(goal, approach[1])
        previous_room = self.environment.room_at.get(person.position, 0)
        next_position = person.path.pop(0)
        if self.variant is not None:
            next_room = self.environment.room_at.get(next_position, 0)
            if next_room != previous_room:
                if previous_room:
                    person.last_visits[previous_room] = self.time
                if next_room:
                    person.spatial.curiosity_realized += person.curiosity_strength * room_novelty(
                        person, next_room, self.time, self.environment)
                    person.last_visits[next_room] = self.time
                person.spatial.entries.append((self.time, next_room, goal.activity.value,
                                               next_room == self.environment.room_at.get(goal.position, 0)))
            person.spatial.traffic[next_position] += 1
            person.spatial.movement[goal.activity.value] += 1
        person.position = next_position
        person.blocked_attempts = 0
        self.traffic[person.position] += 1
        room = self.environment.room_at.get(person.position, 0)
        if room != previous_room:
            person.metrics.room_visits[room] += 1
        self._schedule(person, MOVE_TICKS, "Travel", moved=True)

    def step(self) -> None:
        """Advance exactly one ready actor. Ties are resolved by stable identity."""
        tick, identity = heappop(self.queue)
        self._advance_clock(tick)
        person = self.people[identity]
        self.actions += 1
        if person.plan is not None and person.mode == person.plan.activity.value:
            if self.diagnostics:
                person.urgency_metrics.complete(person.mode, person.needs, person.plan, person.growth)
            person.metrics.completions[person.mode] += 1
            self.log(person, f"finished {person.mode.lower()}")
            person.plan = None
        if person.plan is None:
            self._choose(person)
        goal = person.plan
        if goal is None:
            self._idle(person)
        elif person.position != goal.position:
            if self.time >= person.travel_deadline:
                self._abandon(person, "travel took too long")
            else:
                self._travel(person, goal)
        elif goal.companion is not None and not self.environment.near(person.position, self.people[goal.companion].position):
            self._abandon(person, "company moved away")
        else:
            self.log(person, f"starts {goal.activity.value.lower()} at {goal.label}")
            person.metrics.activity_starts.append((self.time, goal.activity))
            if self.diagnostics:
                person.urgency_metrics.start(person.needs)
            self._schedule(person, RULES[goal.activity].duration, goal.activity.value)

    def advance_to(self, tick: int, *, max_events: int | None = None) -> None:
        """Run all events through an integer horizon, including partial durations."""
        if tick < self.time:
            raise ValueError("Simulation cannot run backward.")
        start = self.actions
        while self.queue[0][0] <= tick:
            if max_events is not None and self.actions - start >= max_events:
                return
            self.step()
        self._advance_clock(tick)
