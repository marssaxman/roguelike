"""Deterministic event clock and inhabitants for Household Lab experiment one."""

from collections import Counter, deque
from dataclasses import dataclass, field
from heapq import heapify, heappop, heappush

import numpy as np

from household.decision import (BASE_GROWTH, IDLE_TICKS, MAX_BLOCKED_ATTEMPTS, MOVE_TICKS,
                                NEED_SCALE, PASSIVE_COMPANY_RATE, RULES, TRAVEL_GRACE_STEPS, Decision, decide)
from household.environment import Activity, Environment, Opportunity
from household.metrics import PersonMetrics, integrate_need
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
    def __init__(self, environment: Environment, people: list[Inhabitant]) -> None:
        if not people or [p.id for p in people] != list(range(len(people))):
            raise ValueError("Inhabitants require consecutive identities.")
        if len({p.position for p in people}) != len(people) or any(p.position not in environment.walkable for p in people):
            raise ValueError("Inhabitants must start on distinct clear floor tiles.")
        self.environment = environment
        self.people = people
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

    def log(self, person: Inhabitant, message: str) -> None:
        self.events.append(f"{self.time / MOVE_TICKS:7.1f} {person.name}: {message}")

    def nearby(self, person: Inhabitant) -> bool:
        return any(other is not person and self.environment.near(person.position, other.position)
                   for other in self.people)

    def _advance_clock(self, tick: int) -> None:
        elapsed = tick - self.time
        if not elapsed:
            return
        for person in self.people:
            metrics = person.metrics
            together = self.nearby(person)
            rates = list(person.growth)
            if together:
                rates[3] -= PASSIVE_COMPANY_RATE
                metrics.company_ticks += elapsed
            goal = person.plan
            if goal is not None and person.mode == goal.activity.value:
                rule = RULES[goal.activity]
                if goal.activity is not Activity.COMPANY or together:
                    for i, relief in enumerate(rule.satisfaction):
                        rates[i] -= round(relief * goal.quality * NEED_SCALE / rule.duration)
                if goal.kind is not None:
                    metrics.furnishing_ticks[goal.kind.value] += elapsed
            for i, rate in enumerate(rates):
                end, integral, severe = integrate_need(person.levels[i], rate, elapsed)
                person.levels[i] = end
                metrics.need_integrals[i] += integral
                metrics.need_maxima[i] = max(metrics.need_maxima[i], end)
                metrics.severe_ticks[i] += severe
            metrics.mode_ticks[person.mode] += elapsed
            metrics.room_ticks[self.environment.room_at.get(person.position, 0)] += elapsed
        self.time = tick

    def _schedule(self, person: Inhabitant, duration: int, mode: str) -> None:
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
        decision, path = decide(person, self.people, self.environment)
        person.decision = decision
        person.decision_tick = self.time
        person.metrics.decisions += 1
        person.metrics.unavailable_options += decision.unavailable
        person.metrics.unreachable_options += decision.unreachable
        goal = decision.chosen.opportunity
        person.plan = goal
        person.path = path
        person.blocked_attempts = 0
        person.travel_deadline = self.time + (2 * len(path) + TRAVEL_GRACE_STEPS) * MOVE_TICKS
        if goal is not None:
            person.metrics.selections[goal.activity.value] += 1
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
        person.position = person.path.pop(0)
        person.blocked_attempts = 0
        self.traffic[person.position] += 1
        room = self.environment.room_at.get(person.position, 0)
        if room != previous_room:
            person.metrics.room_visits[room] += 1
        self._schedule(person, MOVE_TICKS, "Travel")

    def step(self) -> None:
        """Advance exactly one ready actor. Ties are resolved by stable identity."""
        tick, identity = heappop(self.queue)
        self._advance_clock(tick)
        person = self.people[identity]
        self.actions += 1
        if person.plan is not None and person.mode == person.plan.activity.value:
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
