"""Motivation-driven residents using production actions and actor readiness."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from actions import ORDINARY_ACTION_TICKS, WaitAction
from components.ai import BaseAI, pending_step
from doors import DOOR_OPERATION_TICKS
import exceptions
from furnishing import Kind
import furniture_movement as physical
from household.alarm import warning_action
from household.environment import Opportunity, Routes, environment
from household.flight import (
    ESCAPE_STEPS, FEAR_WEIGHT, MEMORY_TICKS, RETURN_RADIUS, Threat, distance, perceive, refuges, return_risk,
)
from household.motivation import (
    Activity, Capability, Characteristics, ESSENTIAL, EXERCISE_RATE, HUMANOID,
    IDLE_UTILITY, NEED_SCALE, Need, Personality, RULES, TRAVEL_COST, benefit, novelty,
)
from maze.basemap import Position

if TYPE_CHECKING:
    from entity import Actor
    from household.alarm import Alarm
    from numpy.random import Generator


@dataclass(frozen=True)
class Decision:
    opportunity: Opportunity
    approach: Position
    travel_ticks: int
    relief: float
    exercise: float
    curiosity: float
    safety: float = 0.

    @property
    def score(self) -> float:
        return (self.relief + self.exercise + self.curiosity + self.safety
                - TRAVEL_COST * self.travel_ticks / ORDINARY_ACTION_TICKS)


class HouseholdWait(WaitAction):
    def __init__(self, entity: Actor, ticks: int = 300) -> None:
        super().__init__(entity)
        self.base_duration = ticks


class HouseholdAI(BaseAI):
    def __init__(self, entity: Actor) -> None:
        super().__init__(entity)
        self.characteristics = HUMANOID
        self.personality = Personality({}, 0.)
        self.levels: dict[Need, int] = {}
        self.age = 0
        self.last_visits: dict[int, int] = {}
        self.room = 0
        self.goal: Opportunity | None = None
        self.path: list[Position] = []
        self.activity_remaining = 0
        self.travel_deadline = 0
        self.reconsider_at = 0
        self.mode = "idle"
        self.pending_ticks = 0
        self.pending_rates: dict[Need, int] = {}
        self.decisions: tuple[Decision, ...] = ()
        self.reason = "initializing"
        self.considered_alarm: Alarm | None = None
        self.escape_from: Position | None = None
        self.last_sighting: tuple[Position, int] | None = None

    def configure(self, characteristics: Characteristics, personality: Personality, rng: Generator) -> None:
        self.characteristics, self.personality = characteristics, personality
        self.levels = {}
        # An optional appetite must not shift the starting levels of other needs.
        for need in characteristics.appetites:
            level = int(rng.integers(120_000, 780_001))
            if need in personality.appetites:
                self.levels[need] = level
        self.observe_room()

    @property
    def position(self) -> Position:
        return self.entity.x, self.entity.y

    @property
    def observable_activity(self) -> str:
        if self.mode == "idle":
            furnishing = self.entity.gamemap.furniture_at.get(self.position)
            traversal = physical.profile(furnishing)
            if traversal is not None and traversal.seating:
                return "sitting"
            if furnishing is not None and furnishing.offering.kind is Kind.BED:
                return "lying down"
            return "standing"
        return self.mode

    def observe_room(self) -> None:
        room = environment(self.entity.gamemap).room_at.get(self.position, 0)
        if room != self.room:
            if self.room:
                self.last_visits[self.room] = self.age
            if room:
                self.last_visits[room] = self.age
            self.room = room

    def sync(self) -> None:
        """Integrate only the elapsed portion of the last scheduled action.

        Readiness is rebased by the engine when a floor resumes. The remaining
        delay therefore also works across floor suspension and activation.
        """
        remaining = max(0, self.entity.next_ready - self.entity.gamemap.clock_time)
        elapsed = max(0, self.pending_ticks - remaining)
        if not elapsed:
            return
        self.pending_ticks -= elapsed
        self.age += elapsed
        for need, rate in self.pending_rates.items():
            self.levels[need] = min(NEED_SCALE, max(0, self.levels[need] + rate * elapsed))
        if self.goal is not None and self.mode == self.goal.activity.value:
            self.activity_remaining = max(0, self.activity_remaining - elapsed)

    def schedule(self, duration: int, mode: str, *, moving: bool = False, activity: Opportunity | None = None) -> int:
        self.mode = mode
        self.pending_ticks = duration
        self.pending_rates = {need: appetite.growth for need, appetite in self.personality.appetites.items()}
        if moving and Need.EXERCISE in self.pending_rates:
            self.pending_rates[Need.EXERCISE] = -EXERCISE_RATE
        if activity is not None:
            rule = RULES[activity.activity]
            for need, relief in rule.relief.items():
                if need in self.pending_rates:
                    self.pending_rates[need] -= round(relief * activity.quality * NEED_SCALE / rule.duration)
        return duration

    def abandon(self, reason: str) -> None:
        self.goal = None
        self.path = []
        self.escape_from = None
        self.activity_remaining = 0
        self.reason = reason
        self.mode = "idle"

    def interrupt(self, mode: str) -> None:
        """End activity relief and release its reservation at the current tick."""
        self.sync()
        self.abandon(mode)
        self.pending_rates = {need: appetite.growth for need, appetite in self.personality.appetites.items()}
        self.mode = mode

    def displaced(self) -> None:
        """An exchange has interrupted the current activity or journey."""
        self.sync()
        self.abandon("made room for the player")
        self.pending_rates = {need: appetite.growth for need, appetite in self.personality.appetites.items()}
        self.observe_room()

    def _benefit(self, need: Need, relief: float) -> float:
        appetite = self.personality.appetites.get(need)
        return benefit(need, self.levels[need] / NEED_SCALE, appetite.weight, relief) if appetite is not None else 0.

    def threat(self) -> Threat | None:
        if Capability.FLEE not in self.characteristics.capabilities or self.entity.combat is not None:
            return None
        return perceive(self.entity)

    def choose(self, threat: Threat | None = None) -> None:
        floor = self.entity.gamemap
        if threat is None:
            threat = self.threat()
        env = environment(floor)
        routes = Routes(self.entity)
        reserved = {actor.ai.goal.position for actor in floor.actors
                    if actor is not self.entity and isinstance(actor.ai, HouseholdAI) and actor.ai.goal is not None}
        report = self.entity.alarm
        intensity = report.intensity(floor.local_time) if report is not None else 0.
        candidates = list(env.opportunities)
        if Capability.WALK in self.characteristics.capabilities:
            for room, destinations in env.room_destinations.items():
                if room == self.room and Need.EXERCISE not in self.levels:
                    continue
                for point in destinations:
                    if point != self.position and point not in reserved and routes.approach(point) is not None:
                        candidates.append(Opportunity(Activity.WALK, Capability.WALK, point))
                        break
        best: dict[Activity, Decision] = {}
        if threat is not None:
            self.last_sighting = threat.position, self.age
            danger = threat.danger(self.position)
            for point, ticks in refuges(routes, reserved):
                gain = danger - threat.danger(point)
                if gain <= 0:
                    continue
                # Only inspect paths that could beat the current best refuge.
                upper = FEAR_WEIGHT * gain - TRAVEL_COST * ticks / ORDINARY_ACTION_TICKS
                if Activity.FLEE in best and upper <= best[Activity.FLEE].score:
                    continue
                safety = threat.safety(self.position, routes.path(point, point))
                if safety > 0:
                    escape = Opportunity(Activity.FLEE, Capability.FLEE, point)
                    decision = Decision(escape, point, ticks, 0., 0., 0., safety)
                    if Activity.FLEE not in best or decision.score > best[Activity.FLEE].score:
                        best[Activity.FLEE] = decision
        relief_by_activity: dict[tuple[Activity, float], float] = {}
        exercise_by_time: dict[int, float] = {}
        curiosity_by_room: dict[int, float] = {}
        for goal in candidates:
            if goal.activity is Activity.SEEK and not intensity:
                continue
            if goal.capability not in self.characteristics.capabilities or goal.position in reserved or not goal.valid(floor):
                continue
            route = routes.approach(goal.position)
            if route is None:
                continue
            ticks, approach = route
            key = goal.activity, goal.quality
            if key not in relief_by_activity:
                relief_by_activity[key] = sum(self._benefit(need, amount * goal.quality)
                                              for need, amount in RULES[goal.activity].relief.items())
                if goal.activity is Activity.SEEK:
                    relief_by_activity[key] += 4.0 * intensity
            if ticks not in exercise_by_time:
                exercise_by_time[ticks] = self._benefit(Need.EXERCISE, ticks * EXERCISE_RATE / NEED_SCALE)
            room = env.room_at.get(goal.position, 0)
            if room not in curiosity_by_room:
                curiosity_by_room[room] = self.personality.curiosity * novelty(self.last_visits.get(room), self.age) if room and room != self.room else 0.
            relief = relief_by_activity[key]
            if goal.activity is Activity.SEEK and report is not None:
                if max(abs(goal.position[0] - report.position[0]), abs(goal.position[1] - report.position[1])) <= 2:
                    relief -= 1.5 * intensity
            safety = 0.
            if goal.activity is Activity.SEEK:
                if threat is not None:
                    safety = threat.safety(self.position, routes.path(goal.position, approach))
                    # A distant station offers little immediate help.
                    relief *= max(0., 1 - ticks / (ESCAPE_STEPS * ORDINARY_ACTION_TICKS))
                    if safety <= 0:
                        continue
            elif threat is not None:
                safety = -FEAR_WEIGHT * threat.danger(self.position)
            if threat is None and self.last_sighting is not None:
                position, seen_at = self.last_sighting
                if distance(position, self.position) <= RETURN_RADIUS and (self.age - seen_at < MEMORY_TICKS or intensity):
                    safety = -return_risk(position, routes.path(goal.position, approach))
            decision = Decision(goal, approach, ticks, relief, exercise_by_time[ticks], curiosity_by_room[room], safety)
            if goal.activity not in best or decision.score > best[goal.activity].score:
                best[goal.activity] = decision
        self.decisions = tuple(sorted(best.values(), key=lambda candidate: -candidate.score))
        if not self.decisions or self.decisions[0].score <= IDLE_UTILITY:
            self.abandon("no useful escape" if threat is not None else "no reachable activity worth the journey")
            return
        selected = self.decisions[0]
        self.goal = selected.opportunity
        self.escape_from = threat.position if threat is not None else None
        self.path = routes.path(self.goal.position, selected.approach)
        self.activity_remaining = RULES[self.goal.activity].duration
        # Allow time for actual openings and household closing preferences,
        # including unknown doors in an otherwise optimistic route.
        door_ticks = sum(p in floor.door_at for p in self.path) * self.entity.action_duration(DOOR_OPERATION_TICKS)
        self.travel_deadline = self.age + 2 * selected.travel_ticks + door_ticks + 1000
        self.reconsider_at = self.age + 500
        self.reason = f"utility {selected.score:.3f}"
        if threat is not None:
            self.reason = f"danger from {threat.position}; {self.reason}"
        elif self.goal.activity is Activity.SEEK:
            self.reason = f"alarm; {self.reason}"

    def perform(self) -> int:
        self.sync()
        self.observe_room()
        floor = self.entity.gamemap
        report = self.entity.alarm
        active = report is not None and report.intensity(floor.local_time) > 0
        seeking = self.goal is not None and self.goal.activity is Activity.SEEK
        if seeking and not active:
            self.abandon("alarm expired")
        if (active and Capability.SEEK in self.characteristics.capabilities
                and report != self.considered_alarm):
            self.considered_alarm = report
            if not seeking and self.escape_from is None:
                self.abandon("alarmed; seeking assistance")
        threat = self.threat()
        escaped = self.goal is not None and self.goal.activity is Activity.FLEE and self.position == self.goal.position
        if escaped:
            self.abandon("escape complete")
        if threat is not None:
            self.last_sighting = threat.position, self.age
            # Commit to the refuge while the same threat stays put. A new
            # sighting can invalidate even a journey to a guard station.
            if self.escape_from != threat.position or not self.path:
                self.choose(threat)
        elif self.last_sighting is not None and not active and self.age - self.last_sighting[1] >= MEMORY_TICKS:
            self.last_sighting = None
        if threat is None or self.goal is None:
            warning = warning_action(self.entity)
            if warning is not None:
                self.reason = "warning nearby uninformed inhabitants"
                return self.schedule(warning.execute(), "warning")
        if self.position in (floor.entry_location, floor.exit_location):
            # A player may exchange places on the ground-floor entrance.
            # Clear the arrival cell as soon as an ordinary step is possible.
            self.abandon("clearing the landing")
            x, y = self.position
            for dx, dy in ((-1, 0), (0, -1), (0, 1), (1, 0), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                point = x + dx, y + dy
                if (floor.in_bounds(*point) and floor.walkable[point]
                    and point not in (floor.entry_location, floor.exit_location)
                    and floor.get_blocking_entity_at_location(*point) is None):
                    duration = self.follow_step(point)
                    self.observe_room()
                    return self.schedule(duration, "walking", moving=True)
            return self.schedule(HouseholdWait(self.entity).execute(), "idle")
        if self.goal is not None:
            occupant = floor.get_blocking_entity_at_location(*self.goal.position)
            door = floor.door_at.get(self.goal.position)
            if not self.goal.valid(floor) or (occupant is not None and occupant is not self.entity
                                             and (door is None or occupant is not door.parent)):
                self.abandon("destination unavailable")
            elif self.activity_remaining <= 0 and self.goal.activity is not Activity.FLEE:
                self.abandon("activity complete")
            elif self.position != self.goal.position and self.age >= self.travel_deadline:
                self.abandon("journey expired")
            elif self.position == self.goal.position and self.goal.activity in (Activity.READ, Activity.WALK, Activity.WATCH) and self.age >= self.reconsider_at:
                # A neglected essential need can interrupt a discretionary activity.
                if any(self.levels.get(need, 0) >= 850_000 and
                       self.pending_rates.get(need, self.personality.appetites[need].growth) > 0
                       for need in ESSENTIAL if need in self.personality.appetites):
                    previous, remaining = self.goal, self.activity_remaining
                    self.choose()
                    if self.goal == previous:
                        self.activity_remaining = remaining
                        self.reconsider_at = self.age + 500
        if self.goal is None and threat is None:
            self.choose()
        if escaped:
            self.reason = f"escape complete; {self.reason}"
        if self.goal is None:
            return self.schedule(HouseholdWait(self.entity).execute(), "idle")
        if self.position != self.goal.position:
            if (step := pending_step(self.entity, self.path)) is not None:
                origin = self.position
                try:
                    close = self.personality.closes_doors and not active and self.goal.activity is not Activity.FLEE
                    duration = self.follow_step(step, path=self.path, close_behind=close)
                except exceptions.Impossible:
                    self.abandon("route blocked; reconsidering")
                else:
                    self.observe_room()
                    mode = {Activity.FLEE: "fleeing", Activity.SEEK: "running"}.get(self.goal.activity, "walking")
                    moving = self.position != origin
                    return self.schedule(duration, mode, moving=moving)
            else:
                self.abandon("route lost; reconsidering")
            return self.schedule(HouseholdWait(self.entity).execute(), "idle")
        duration = HouseholdWait(self.entity, min(300, self.activity_remaining)).execute()
        return self.schedule(duration, self.goal.activity.value, activity=self.goal)

    def describe_decision(self) -> str:
        self.sync()
        levels = ", ".join(f"{need.value}={value / NEED_SCALE:.2f}" for need, value in self.levels.items())
        target = f"{self.goal.activity.value} at {self.goal.position}" if self.goal is not None else "none"
        scores = "; ".join(f"{d.opportunity.activity.value} {d.opportunity.position}: {d.score:.3f} "
                           f"(relief {d.relief:.3f}, exercise {d.exercise:.3f}, curiosity {d.curiosity:.3f}, "
                           f"safety {d.safety:.3f}, travel {d.travel_ticks})"
                           for d in self.decisions)
        traits = ", ".join(f"{need.value}={a.growth}×{a.weight:g}" for need, a in self.personality.appetites.items())
        threat = self.threat()
        danger = f"{threat.name} at {threat.position} ({threat.danger(self.position):.2f})" if threat else "none"
        return (f"{self.entity.name} — {self.mode}; {levels}; target {target}; {self.reason}; {scores}\n"
                f"  appetites {traits}; curiosity {self.personality.curiosity:.3f}; "
                f"closes doors {self.personality.closes_doors}; danger {danger}")
