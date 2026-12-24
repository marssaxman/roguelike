"""Combat intentions and actions, independent of an actor's ordinary controller."""
from __future__ import annotations

from typing import TYPE_CHECKING

from actions import Action, MeleeAction, MovementAction, ShootBowAction, WaitAction
from doors import blocking_for_routes
import furniture_movement as physical
from maze.basemap import Position
from perception import can_see

if TYPE_CHECKING:
    from components.ai import BaseAI
    from entity import Actor
    from household.alarm import Alarm


class CombatBehavior:
    """One active target and a route based on its last visible position."""

    investigation: Alarm | None = None
    handled_report: Alarm | None = None
    observed_target: Actor | None = None
    observed_at: int = -1

    def __init__(self) -> None:
        self.target: Actor | None = None
        self.last_seen: Position | None = None
        self.path: list[Position] = []
        self.investigation = None
        self.handled_report = None
        self.observed_target = None
        self.observed_at = -1

    def set_target(self, target: Actor | None) -> None:
        if target is not self.target:
            self.target = target
            self.last_seen = None
            self.path = []

    def clear_target(self) -> None:
        self.target = None
        self.last_seen = None
        self.path = []
        self.investigation = None

    def valid_target(self, actor: Actor, target: Actor) -> bool:
        return target.is_alive and target in actor.gamemap.entities and actor.hostile_toward(target)

    def acquire(self, actor: Actor) -> Actor | None:
        floor = actor.gamemap
        candidates = [*actor.hostile_actors, floor.engine.player]
        if actor.hostile_kind is not None:
            candidates.extend(floor.actors)
        for candidate in candidates:
            if self.valid_target(actor, candidate) and can_see(actor, candidate):
                return candidate
        return None

    def next_step(self, actor: Actor) -> MovementAction | None:
        from components.ai import NavigationAction, pending_step
        point = pending_step(actor, self.path)
        return NavigationAction(actor, point, path=self.path) if point is not None else None

    def sighting(self, actor: Actor, target: Actor) -> None:
        self.last_seen = target.x, target.y
        self.observed_target = target
        self.observed_at = actor.gamemap.local_time

    def new_report(self, actor: Actor) -> Alarm | None:
        report = actor.alarm
        if (not actor.security or report is None or report == self.handled_report
                or not report.intensity(actor.gamemap.local_time)
                or not self.valid_target(actor, report.culprit)):
            return None
        if report.culprit is self.observed_target and report.observed_at <= self.observed_at:
            return None
        return report

    def investigate(self, controller: BaseAI, report: Alarm) -> Action | None:
        from household.environment import Routes

        actor = controller.entity
        self.handled_report = report
        self.clear_target()
        routes = Routes(actor)
        x, y = report.position
        # Prefer the reported cell, then the closest accessible surrounding cell.
        options = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                position = (x + dx, y + dy)
                route = routes.approach(position)
                if route is not None:
                    ticks, approach = route
                    options.append((max(abs(dx), abs(dy)), ticks, position, approach))
        if options:
            _, _, position, approach = min(options)
            self.path = routes.path(position, approach)
            self.investigation = report
            return self.investigation_step(actor)
        return None

    def investigation_step(self, actor: Actor) -> Action | None:
        floor = actor.gamemap
        report = self.investigation
        if (report is not None and report.intensity(floor.local_time)
                and self.valid_target(actor, report.culprit)):
            action = self.next_step(actor)
            if action is not None and action.dest_xy not in blocking_for_routes(actor):
                if action.step_cost() is not None:
                    return action
        self.clear_target()
        return None

    def choose_action(self, controller: BaseAI) -> Action | None:
        """Visible combat takes priority over remembered routes and reported locations."""
        actor = controller.entity
        target = self.target
        if target is not None and self.valid_target(actor, target):
            if can_see(actor, target):
                self.sighting(actor, target)
                action = self.visible_action(controller, target)
                if action is None:
                    self.clear_target()
                return action
            if self.path and self.new_report(actor) is None:
                action = self.next_step(actor)
                if action is not None:
                    return action
        target = self.acquire(actor)
        if target is not None:
            if self.investigation is not None:
                self.clear_target()
            self.set_target(target)
            self.sighting(actor, target)
            action = self.visible_action(controller, target)
            if action is None:
                self.clear_target()
            return action
        report = self.new_report(actor)
        if report is not None:
            return self.investigate(controller, report)
        if self.investigation is not None:
            return self.investigation_step(actor)
        self.clear_target()
        return None

    def visible_action(self, controller: BaseAI, target: Actor) -> Action | None:
        raise NotImplementedError()


class MeleeCombat(CombatBehavior):
    def visible_action(self, controller: BaseAI, target: Actor) -> Action | None:
        actor = controller.entity
        dx, dy = target.x - actor.x, target.y - actor.y
        if physical.contact(actor.gamemap, (actor.x, actor.y), (target.x, target.y)):
            return MeleeAction(actor, dx, dy)
        self.path = controller.get_path_to(target.x, target.y)
        return self.next_step(actor)


class RangedCombat(CombatBehavior):
    def __init__(self) -> None:
        super().__init__()
        self.readybow = 1

    def visible_action(self, controller: BaseAI, target: Actor) -> Action | None:
        actor = controller.entity
        dx, dy = target.x - actor.x, target.y - actor.y
        distance = max(abs(dx), abs(dy))
        if physical.contact(actor.gamemap, (actor.x, actor.y), (target.x, target.y)):
            return MeleeAction(actor, dx, dy)
        if 2 < distance <= 6 and self.readybow == 0:
            self.readybow += 1
            return ShootBowAction(actor, dx, dy)
        if self.readybow == 1:
            self.readybow -= 1
            # The existing archer can prepare the bow while following its route.
            return self.next_step(actor) or WaitAction(actor)
        self.path = controller.get_path_to(target.x, target.y)
        return self.next_step(actor)
