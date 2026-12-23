"""Combat intentions and actions, independent of an actor's ordinary controller."""
from __future__ import annotations

from typing import TYPE_CHECKING

from actions import Action, MeleeAction, MovementAction, ShootBowAction, WaitAction
import furniture_movement as physical
from maze.basemap import Position
from perception import can_see

if TYPE_CHECKING:
    from components.ai import BaseAI
    from entity import Actor


class CombatBehavior:
    """One active target and a route based on its last visible position."""

    def __init__(self) -> None:
        self.target: Actor | None = None
        self.last_seen: Position | None = None
        self.path: list[Position] = []

    def set_target(self, target: Actor | None) -> None:
        if target is not self.target:
            self.target = target
            self.last_seen = None
            self.path = []

    def clear_target(self) -> None:
        self.target = None
        self.last_seen = None
        self.path = []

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

    def next_step(self, actor: Actor) -> Action | None:
        if not self.path:
            return None
        x, y = self.path.pop(0)
        return MovementAction(actor, x - actor.x, y - actor.y,
                              careful=(x, y) in actor.gamemap.furniture_at)

    def choose_action(self, controller: BaseAI) -> Action | None:
        """Return an applicable action, including deliberate preparation waits."""
        actor = controller.entity
        target = self.target
        if target is not None and self.valid_target(actor, target):
            if can_see(actor, target):
                self.last_seen = target.x, target.y
                action = self.visible_action(controller, target)
                if action is None:
                    self.clear_target()
                return action
            if self.path:
                return self.next_step(actor)
        self.clear_target()
        target = self.acquire(actor)
        if target is None:
            return None
        self.set_target(target)
        self.last_seen = target.x, target.y
        action = self.visible_action(controller, target)
        if action is None:
            self.clear_target()
        return action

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


# C3.1 snapshots used this pickle name for the same combat technique.
ArcheryCombat = RangedCombat
