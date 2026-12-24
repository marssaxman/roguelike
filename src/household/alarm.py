"""Local reports of player aggression and the ordinary action of warning others."""
from __future__ import annotations

from heapq import heappop, heappush
from dataclasses import dataclass
from typing import TYPE_CHECKING

from actions import Action, ORDINARY_ACTION_TICKS
import color
from exceptions import Impossible
from doors import CLOSED_DOOR_SOUND_COST
from graphics import AlarmEffect
from perception import sight_field

if TYPE_CHECKING:
    from entity import Actor
    from game_map import GameMap
    from maze.basemap import Position

ALARM_TICKS = 60 * ORDINARY_ACTION_TICKS
HEARING_RANGE = 8
WARNING_TICKS = ORDINARY_ACTION_TICKS


@dataclass(frozen=True)
class Alarm:
    culprit: Actor
    position: Position
    observed_at: int
    expires_at: int

    def intensity(self, now: int) -> float:
        return min(1., max(0., (self.expires_at - now) / ALARM_TICKS))

    @property
    def priority(self) -> tuple[int, int, int]:
        return self.observed_at, self.expires_at, -self.culprit.schedule_id


def useful(listener: Actor, report: Alarm) -> bool:
    return (listener is not report.culprit and listener.can_report and listener.is_alive
            and report.intensity(listener.gamemap.local_time) > 0
            and (not listener.hostile_toward(report.culprit) or listener.alarm is None
                 or report.priority > listener.alarm.priority))


def learn(listener: Actor, report: Alarm, *, show_reaction: bool = True) -> None:
    if not useful(listener, report):
        return
    listener.become_hostile_toward(report.culprit)
    if listener.alarm is None or report.priority > listener.alarm.priority:
        if show_reaction and (listener.alarm is None or not listener.alarm.intensity(listener.gamemap.local_time)):
            listener.gamemap.show_alarm(listener, AlarmEffect.REACTION)
        listener.alarm = report


def report_aggression(attacker: Actor | None, victim: Actor) -> None:
    """One incident per legal player attack on a protected actor, including lethal hits."""
    if attacker is None or attacker is victim or not hasattr(victim, "parent"):
        return
    floor = victim.gamemap
    if (attacker is not floor.engine.player or attacker not in floor.entities
            or victim not in floor.entities or not victim.protected):
        return
    now = floor.local_time
    position = attacker.x, attacker.y
    report = Alarm(attacker, position, now, now + ALARM_TICKS)
    incident = victim.x, victim.y
    for witness in floor.actors:
        if not useful(witness, report):
            continue
        # The living victim can be a witness too. An unseen spell caster does
        # not grant knowledge of the caster's location.
        visible = sight_field(witness)
        if visible[position] and visible[incident]:
            # The victim learns the incident as usual. The strike already
            # provides its visual feedback.
            learn(witness, report, show_reaction=witness is not victim)


def hearing_cells(floor: GameMap, origin: Position) -> set[Position]:
    """Bounded weighted cardinal search through architecture, ignoring furniture."""
    reached = {origin: 0}
    queue = [(0, origin)]
    while queue:
        distance, (x, y) = heappop(queue)
        if distance != reached[x, y] or distance == HEARING_RANGE:
            continue
        for point in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
            if not floor.in_bounds(*point) or not floor.terrain_walkable[point]:
                continue
            door = floor.door_at.get(point)
            cost = CLOSED_DOOR_SOUND_COST if door is not None and not door.is_open else 1
            total = distance + cost
            if total <= HEARING_RANGE and total < reached.get(point, HEARING_RANGE + 1):
                reached[point] = total
                heappush(queue, (total, point))
    return set(reached)


def listeners(speaker: Actor, report: Alarm, heard: set[Position]) -> list[Actor]:
    return [actor for actor in speaker.gamemap.actors if actor is not speaker
            and (actor.x, actor.y) in heard and useful(actor, report)]


class WarnAction(Action):
    base_duration = WARNING_TICKS

    def __init__(self, entity: Actor, report: Alarm) -> None:
        super().__init__(entity)
        self.report = report

    def perform(self) -> None:
        floor = self.entity.gamemap
        if not self.entity.can_report or self.entity.alarm != self.report or not self.report.intensity(floor.local_time):
            raise Impossible("There is no current warning to give.")
        heard = hearing_cells(floor, (self.entity.x, self.entity.y))
        recipients = listeners(self.entity, self.report, heard)
        if not recipients:
            raise Impossible("Nobody needs that warning.")
        for actor in recipients:
            learn(actor, self.report)
        floor.show_alarm(self.entity, AlarmEffect.WARNING)
        player = floor.engine.player
        if player in floor.entities and (player.x, player.y) in heard:
            message = (f'{self.entity.name} shouts, "Guards!"' if floor.player_sees(self.entity)
                       else "You hear someone yelling for the guards.")
            self.engine.message_log.add_message(message, color.enemy_atk)


def warning_action(actor: Actor) -> WarnAction | None:
    report = actor.alarm
    if not actor.can_report or report is None or not report.intensity(actor.gamemap.local_time):
        return None
    # Avoid a flood when no inhabitant on this floor could learn anything.
    if not any(other is not actor and useful(other, report) for other in actor.gamemap.actors):
        return None
    heard = hearing_cells(actor.gamemap, (actor.x, actor.y))
    if listeners(actor, report, heard):
        return WarnAction(actor, report)
    return None
