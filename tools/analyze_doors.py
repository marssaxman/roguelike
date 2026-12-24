"""Observe ordinary household circulation and physical doors over elapsed game time."""
from collections import Counter, deque
from contextlib import ExitStack
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from actions import MovementAction, WaitAction
from components.ai import Passive
from engine import Engine
from exceptions import Impossible
from household.ai import HouseholdAI
import household.alarm
from setup_game import new_game

# Also allow the same diagnostic on a pre-door checkout.
try:
    import doors
    from components.mechanism import DoorMechanism
except ModuleNotFoundError as error:
    if error.name != "doors":
        raise
    doors = None
    DoorMechanism = None


def reachable(mask, origin):
    reached = {origin}
    pending = deque([origin])
    width, height = mask.shape
    while pending:
        x, y = pending.popleft()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                point = x + dx, y + dy
                if (point not in reached and 0 <= point[0] < width
                        and 0 <= point[1] < height and mask[point]):
                    reached.add(point)
                    pending.append(point)
    return len(reached)


def trial(seed, number, turns):
    engine = new_game(seed=seed, household_floor=number)
    floor, player = engine.game_map, engine.player
    # Keep unrelated monsters as stationary obstructions, as in the Witness
    # diagnostic, to observe a full interval even on dangerous upper floors.
    for actor in floor.actors:
        if actor is not player and actor.household_controller is None:
            actor.ai = Passive(actor)
            actor.combat = None
    residents = [actor for actor in floor.actors if actor.household_controller is not None]
    fixture_counts = [len(getattr(f, "door_at", {})) for f in engine.game_world.tower]
    tracked = getattr(floor, "door_at", {})
    counts = Counter()
    seconds = Counter()
    visits = {actor: {actor.household_controller.room} for actor in residents}
    humanoids = [actor for actor in residents if actor.can_operate_doors]
    closers = sum(actor.household_controller.personality.closes_doors for actor in humanoids)
    closed_fraction = 0.
    late_closed = 0.

    def timed(name, original):
        def measure(*args, **kwargs):
            start = perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                counts[name] += 1
                seconds[name] += perf_counter() - start
        return measure

    original_abandon = HouseholdAI.abandon
    def abandon(ai, reason):
        if ai.goal is not None and reason != "activity complete":
            counts["abandon:" + reason] += 1
        return original_abandon(ai, reason)

    original_move = MovementAction.perform
    def movement(action):
        door = tracked.get(action.dest_xy)
        origin = action.entity.x, action.entity.y
        try:
            result = original_move(action)
        except Impossible:
            counts["failed_steps"] += 1
            if door is not None and not door.is_open and not action.entity.can_operate_doors:
                counts["animal_closed_attempts"] += 1
            raise
        if origin in tracked and origin != (action.entity.x, action.entity.y):
            counts["humanoid_exits" if action.entity in humanoids else "animal_exits"] += 1
        return result

    def change(door, is_open, **kwargs):
        if door.is_open != is_open:
            counts["opened" if is_open else "closed"] += 1
        return original_change(door, is_open, **kwargs)

    with ExitStack() as stack:
        stack.enter_context(patch.object(HouseholdAI, "abandon", abandon))
        stack.enter_context(patch.object(MovementAction, "perform", movement))
        for module, attr, name in ((Engine, "update_fov", "fov"),
                                   (HouseholdAI, "choose", "choose"),
                                   (household.alarm, "hearing_cells", "hearing")):
            stack.enter_context(patch.object(module, attr, timed(name, getattr(module, attr))))
        if DoorMechanism is not None:
            original_change = DoorMechanism.set_open
            stack.enter_context(patch.object(DoorMechanism, "set_open", change))
            stack.enter_context(patch.object(doors, "sight_field", timed("planning_fov", doors.sight_field)))
        start = perf_counter()
        for turn in range(turns):
            assert engine.perform_player_action(WaitAction(player))
            if tracked:
                fraction = sum(not door.is_open for door in tracked.values()) / len(tracked)
                closed_fraction += fraction
                if turn >= turns // 2:
                    late_closed += fraction
            for actor in residents:
                visits[actor].add(actor.household_controller.room)
        elapsed = perf_counter() - start

    current = floor.terrain_walkable.copy()
    for point, door in tracked.items():
        if not door.is_open:
            current[point] = False
    animals = [actor for actor in residents if actor.creature_kind is not None]
    confined = sum(reachable(current, (a.x, a.y)) < reachable(floor.terrain_walkable, (a.x, a.y))
                   for a in animals)
    return dict(seed=seed, floor=number, ticks=engine.time, fixtures=fixture_counts,
                residents=len(residents), animals=len(animals), confined_at_end=confined,
                humanoids=len(humanoids), habitual_closers=closers,
                late_closed=round(late_closed / (turns - turns // 2), 3),
                visits=sum(len(rooms - {0}) for rooms in visits.values()),
                average_closed=round(closed_fraction / turns, 3),
                final_closed=sum(not door.is_open for door in tracked.values()),
                counts=dict(counts), milliseconds={k: round(v * 1000, 2) for k, v in seconds.items()},
                elapsed_ms=round(elapsed * 1000, 2), hp=player.fighter.hp)


def hearing_comparison():
    """Issue the same useful warning with the bedroom door open and closed."""
    from household.alarm import Alarm, ALARM_TICKS, learn, warning_action

    for is_open in (False, True):
        engine = new_game(seed=42)
        floor, player = engine.game_map, engine.player
        residents = [a for a in floor.actors if a.can_report and a.household_controller is not None]
        speaker, listener = residents[:2]
        player.place(45, 6)
        speaker.place(44, 3)
        listener.place(43, 2)
        floor.door_at[46, 4].set_open(is_open)
        engine.update_fov()
        report = Alarm(player, (45, 3), floor.local_time, floor.local_time + ALARM_TICKS)
        learn(speaker, report)
        engine.message_log.messages.clear()
        action = warning_action(speaker)
        assert action is not None
        action.execute()
        print(json.dumps(dict(door="open" if is_open else "closed",
                              listener_informed=listener.alarm == report,
                              player_heard=bool(engine.message_log.messages),
                              messages=[msg.plain_text for msg in engine.message_log.messages])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, nargs='+', default=[42, 78, 14])
    parser.add_argument('--floors', type=int, nargs='+', default=[1, 8])
    parser.add_argument('--turns', type=int, default=300)
    parser.add_argument('--hearing-comparison', action='store_true', help='compare a real warning on seed 42')
    args = parser.parse_args()
    if args.hearing_comparison:
        hearing_comparison()
        return
    for seed in args.seeds:
        for floor in args.floors:
            print(json.dumps(trial(seed, floor, args.turns)), flush=True)


if __name__ == "__main__":
    main()
