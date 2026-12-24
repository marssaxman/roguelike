from __future__ import annotations

from heapq import heappop, heappush
from typing import List, Optional, Tuple, TYPE_CHECKING

import tcod

import furniture_movement as physical
from doors import route_cost, blocking_for_routes, known_closed, DOOR_OPERATION_TICKS
from maze.basemap import Position

from actions import ORDINARY_ACTION_TICKS, Action, BumpAction, MeleeAction, MovementAction, WaitAction
import exceptions

if TYPE_CHECKING:
    from entity import Actor


class BaseAI(Action):
    entity: Actor

    def perform(self) -> int | None:
        raise NotImplementedError()

    def get_path_to(self, dest_x: int, dest_y: int) -> List[Tuple[int, int]]:
        """Compute and return a path to the target position.

        If there is no valid path then returns an empty list.
        """
        game_map = self.entity.gamemap
        origin = self.entity.x, self.entity.y
        destination = dest_x, dest_y
        if origin in game_map.furniture_at or destination in game_map.furniture_at:
            return self.path_near_furniture(destination)

        # Copy the walkable array.
        cost = route_cost(self.entity)

        for point in blocking_for_routes(self.entity):
            # Check that an entity blocks movement and the cost isn't zero (blocking.)
            if cost[point]:
                # Add to the cost of a blocked position.
                # A lower number means more enemies will crowd behind each other in
                # hallways.  A higher number means enemies will take longer paths in
                # order to surround the player.
                cost[point] += 10

        # Create a graph from the cost array and pass that graph to a new pathfinder.
        graph = tcod.path.SimpleGraph(cost=cost, cardinal=2, diagonal=3)
        pathfinder = tcod.path.Pathfinder(graph)

        pathfinder.add_root((self.entity.x, self.entity.y))  # Start position.

        # Compute the path to the destination and remove the starting point.
        path: List[List[int]] = pathfinder.path_to((dest_x, dest_y))[1:].tolist()

        # Convert from List[List[int]] to List[Tuple[int, int]].
        return [(index[0], index[1]) for index in path]

    def path_near_furniture(self, target: Position) -> list[Position]:
        """Find a reachable attack position, preferring ordinary approaches."""
        game_map = self.entity.gamemap
        origin = self.entity.x, self.entity.y
        blocked = blocking_for_routes(self.entity)
        closed = known_closed(self.entity)
        if not self.entity.can_operate_doors:
            blocked.update(closed)
        blocked.add(target)
        goals = {
            (target[0] + dx, target[1] + dy)
            for dx in (-1, 0, 1) for dy in (-1, 0, 1)
            if physical.occupiable(game_map, (target[0] + dx, target[1] + dy))
            and physical.contact(game_map, (target[0] + dx, target[1] + dy), target)
            and (target[0] + dx, target[1] + dy) not in blocked
        }
        if not goals or origin in goals:
            return []
        for careful in (False, True):
            if not careful and all(point in game_map.furniture_at for point in goals):
                continue
            distances = {origin: 0}
            previous: dict[Position, Position] = {}
            pending = [(0, origin)]
            while pending:
                cost, point = heappop(pending)
                if cost != distances[point]:
                    continue
                if point in goals:
                    path = []
                    while point != origin:
                        path.append(point)
                        point = previous[point]
                    return list(reversed(path))
                x, y = point
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        neighbor = x + dx, y + dy
                        if neighbor in blocked:
                            continue
                        clamber = careful and neighbor in game_map.furniture_at
                        ticks = physical.step_ticks(
                            game_map, point, neighbor, careful=clamber, ordinary_ticks=ORDINARY_ACTION_TICKS,
                        )
                        if ticks is None:
                            continue
                        total = cost + ticks + (DOOR_OPERATION_TICKS if neighbor in closed else 0)
                        if neighbor not in distances or total < distances[neighbor]:
                            distances[neighbor] = total
                            previous[neighbor] = point
                            heappush(pending, (total, neighbor))
        return []

    def follow_step(self, destination: Position, *, path: list[Position] | None = None,
                    close_behind: bool = False) -> int:
        return NavigationAction(self.entity, destination, path=path, close_behind=close_behind).execute()


def pending_step(actor: Actor, path: list[Position]) -> Position | None:
    """Consume only waypoints actually reached by the actor."""
    position = actor.x, actor.y
    while path and path[0] == position:
        path.pop(0)
    if path and max(abs(position[0] - path[0][0]), abs(position[1] - path[0][1])) != 1:
        path.clear()
    return path[0] if path else None


class NavigationAction(MovementAction):
    """Commit a selected route step only after the movement actually succeeds."""

    def __init__(self, actor: Actor, destination: Position, *, path: list[Position] | None = None,
                 close_behind: bool = False):
        super().__init__(actor, destination[0] - actor.x, destination[1] - actor.y,
                         careful=destination in actor.gamemap.furniture_at, close_behind=close_behind)
        self.path = path

    def perform(self) -> None:
        destination = self.dest_xy
        try:
            super().perform()
        except exceptions.Impossible:
            # The controller can plan again on its next ready action.
            if self.path is not None:
                self.path.clear()
            raise
        if self.path and self.path[0] == destination == (self.entity.x, self.entity.y):
            self.path.pop(0)


class ConfusedEnemy(BaseAI):
    """
    A confused enemy will stumble around aimlessly for a given number of turns, then revert back to its previous AI.
    If an actor occupies a tile it is randomly moving into, it will attack.
    """

    def __init__(
        self, entity: Actor, previous_ai: Optional[BaseAI], turns_remaining: int
    ):
        super().__init__(entity)

        self.previous_ai = previous_ai
        self.turns_remaining = turns_remaining
        household = entity.household_controller
        if household is not None:
            household.interrupt("confused")

    def perform(self) -> int | None:
        # Revert the AI back to the original state if the effect has run its course.
        if self.turns_remaining <= 0:
            if self.entity.gamemap.player_sees(self.entity):
                self.engine.message_log.add_message(
                    f"The {self.entity.name} is no longer confused."
                )
            self.entity.ai = self.previous_ai
        else:
            directions = (
                (-1, -1),  # Northwest
                (0, -1),  # North
                (1, -1),  # Northeast
                (-1, 0),  # West
                (1, 0),  # East
                (-1, 1),  # Southwest
                (0, 1),  # South
                (1, 1),  # Southeast
            )
            direction_x, direction_y = directions[self.engine.rng.integers(len(directions))]

            self.turns_remaining -= 1

            # The actor will either try to move or attack in the chosen random direction.
            # Its possible the actor will just bump into the wall, wasting a turn.
            bump = BumpAction(self.entity, direction_x, direction_y)
            if bump.target_actor is not None:
                return MeleeAction(self.entity, direction_x, direction_y).execute()
            return bump.execute()
        return None



class Passive(BaseAI):
    def __init__(self, entity:Actor):
        super().__init__(entity)

    def perform(self) -> int:
        return WaitAction(self.entity).execute()


class Epic_friend(BaseAI):
    def __init__(self, entity:Actor):
        super().__init__(entity)
        self.path: List[Tuple[int, int]] = []

    def perform(self) -> int:

        """for entity in self.entity.gamemap.entities:"""

        target = self.engine.player
        dx = target.x - self.entity.x
        dy = target.y - self.entity.y
        distance = max(abs(dx), abs(dy)) # chebyshev distance

        # if self.engine.game_map.visible[self.entity.x, self.entity.y]:
        if distance > 2:
            self.path = self.get_path_to(target.x, target.y)
        elif (target.x, target.y) in self.entity.gamemap.furniture_at:
            self.path = []

        if (step := pending_step(self.entity, self.path)) is not None:
            return self.follow_step(step, path=self.path)

        return WaitAction(self.entity).execute()

def take_actor_turn(actor: Actor) -> int:
    """Temporary effects, combat and investigation, useful warnings, then ordinary behavior."""
    from household.alarm import warning_action

    ai = actor.ai
    assert ai is not None
    action: Action | None = None
    mode = "fighting"
    if isinstance(ai, ConfusedEnemy):
        action = ai
        mode = "confused"
    elif actor.combat is not None:
        action = actor.combat.choose_action(ai)
        if actor.combat.investigation is not None:
            mode = "investigating"
    if action is None:
        action = warning_action(actor)
        mode = "warning"
    if action is None:
        return ai.execute()

    household = actor.household_controller
    if household is not None:
        if mode == "warning":
            # A warning pauses travel or activity, with no activity relief.
            household.sync()
            household.reason = "warning nearby uninformed inhabitants"
        else:
            household.interrupt(mode)
    origin = actor.x, actor.y
    try:
        duration = action.execute()
    except exceptions.Impossible:
        duration = WaitAction(actor).execute()
    if actor.combat is not None and actor.combat.target is not None and not actor.combat.target.is_alive:
        actor.combat.clear_target()
    if household is not None:
        household.observe_room()
        household.schedule(duration, mode, moving=origin != (actor.x, actor.y))
    return duration
