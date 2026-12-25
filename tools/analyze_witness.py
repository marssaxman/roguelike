"""Compare quiet and alarmed production simulation after a single player attack."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from actions import MeleeAction, MovementAction, WaitAction
from components.combat import CombatBehavior
from engine import RunOutcome
from entity import Actor
import furniture_movement as physical
from household import alarm
from household.environment import Routes, adjacent, environment
from household.motivation import Activity
from perception import sight_field
from setup_game import new_game


def trial(seed: int, floor_number: int, *, demonstration: bool, provoke: bool, ticks: int) -> dict:
    engine = new_game(seed=seed, witness_demo=floor_number) if demonstration else new_game(seed=seed, household_floor=floor_number)
    floor, player = engine.game_map, engine.player
    if demonstration:
        target = next(a for a in floor.actors if a is not player and not a.security
                      and physical.contact(floor, (player.x, player.y), (a.x, a.y)))
    else:
        # Choose a legal clear approach with a visible protected civilian and the
        # most potential witnesses. This is diagnostic setup, not population logic.
        candidates = []
        witnesses = [a for a in floor.actors if a.can_report and a is not player]
        views = {actor: sight_field(actor) for actor in witnesses}
        for resident in witnesses:
            if resident.combat is not None or not resident.protected:
                continue
            for point in adjacent((resident.x, resident.y)):
                if (floor.in_bounds(*point) and floor.walkable[point]
                        and floor.get_blocking_entity_at_location(*point) is None
                        and point not in (floor.entry_location, floor.exit_location)
                        and physical.contact(floor, point, (resident.x, resident.y))):
                    count = sum(bool(view[point] and view[resident.x, resident.y]) for view in views.values())
                    candidates.append((-count, resident.schedule_id, point, resident))
        if not candidates:
            raise ValueError("No suitable protected resident")
        _, _, point, target = min(candidates)
        player.place(*point)
        engine.update_fov()
        # Freeze unrelated hostile monsters as obstructions. Security personnel
        # remain fully active. A large diagnostic HP pool prevents early defeat.
        for actor in floor.actors:
            if actor.hostile_toward(player) and not actor.security:
                actor.next_ready = ticks + 1000
        player.fighter.max_hp = player.fighter.hp = 10000
    if demonstration:
        for _ in range(2):
            engine.perform_player_action(WaitAction(player))

    origin = (player.x, player.y)
    started = floor.local_time
    firsthand: set[Actor] = set()
    informed: dict[Actor, tuple[int, int]] = {}
    responding: set[Actor] = set()
    investigating: set[Actor] = set()
    neutral_security = {a for a in floor.actors if a.security and not a.hostile_toward(player)}
    warnings: list[int] = []
    modes: Counter[str] = Counter()
    station_positions = {op.position for op in environment(floor).opportunities if op.activity in (Activity.WATCH, Activity.SEEK)}
    maximum_at_station = 0
    blocked_journey_samples = 0
    original_report = alarm.report_aggression
    original_learn = alarm.learn
    original_warn = alarm.WarnAction.perform
    original_combat = CombatBehavior.choose_action

    def report(attacker, victim):
        before = set(informed)
        result = original_report(attacker, victim)
        firsthand.update(set(informed) - before)
        return result

    def learn(listener, record, *, show_reaction=True):
        before = listener.alarm
        original_learn(listener, record, show_reaction=show_reaction)
        if listener.alarm is not before:
            informed.setdefault(listener, (listener.x, listener.y))

    def warn(action):
        original_warn(action)
        warnings.append(floor.local_time - started)

    def combat(component, controller):
        result = original_combat(component, controller)
        actor = controller.entity
        if actor.security and actor.alarm is not None and result is not None and (
                component.investigation is not None or component.target is player):
            responding.add(actor)
            if component.investigation is not None:
                investigating.add(actor)
        return result

    with (patch.object(alarm, "report_aggression", report), patch.object(alarm, "learn", learn),
          patch.object(alarm.WarnAction, "perform", warn), patch.object(CombatBehavior, "choose_action", combat)):
        start_wall = perf_counter()
        action = MeleeAction.at(player, (target.x, target.y)) if provoke else WaitAction(player)
        if not engine.perform_player_action(action):
            raise ValueError("The diagnostic attack was invalid")
        expired = None
        while floor.local_time - started < ticks and engine.outcome is RunOutcome.IN_PROGRESS:
            # Follow ordinary physical routes to the side room in the floor-8
            # demo. No subsequent attack can occur, even if an actor obstructs us.
            action = WaitAction(player)
            # Give the guest one turn to leave the dining chair before retreating.
            if (demonstration and seed == 42 and floor_number == 8
                    and floor.local_time - started > 100 and (player.x, player.y) != (24, 17)):
                routes = Routes(player)
                route = routes.approach((24, 17))
                path = routes.path((24, 17), route[1]) if route is not None else []
                if path:
                    dx, dy = path[0][0]-player.x, path[0][1]-player.y
                    action = MovementAction(player, dx, dy, careful=path[0] in floor.furniture_at
                                            or path[0] == (26, 20) or (player.x, player.y) == (26, 20))
            if not engine.perform_player_action(action):
                engine.perform_player_action(WaitAction(player))
            elapsed = floor.local_time - started
            maximum_at_station = max(maximum_at_station, sum((a.x, a.y) in station_positions for a in floor.actors
                                                               if a is not player))
            for actor in floor.actors:
                if actor.household_controller is not None:
                    modes[actor.household_controller.mode] += 1
                    if "route blocked" in actor.household_controller.reason:
                        blocked_journey_samples += 1
            if informed and expired is None and all(a.alarm is None or not a.alarm.intensity(floor.local_time)
                                                   for a in informed):
                expired = elapsed
        wall = perf_counter() - start_wall
    return dict(seed=seed, floor=floor_number, demonstration=demonstration, provoked=provoke,
                firsthand_witnesses=len(firsthand - {target}), victim_alarmed=target in firsthand,
                subsequently_informed=len(set(informed)-firsthand), warnings=len(warnings),
                guards_responding=len(responding), investigating_guards=len(investigating),
                neutral_guards_responding=len(responding & neutral_security), max_manhattan_distance=max(
                    (abs(x-origin[0])+abs(y-origin[1]) for x, y in informed.values()), default=0),
                final_warning_tick=warnings[-1] if warnings else None, alarm_expired_by_tick=expired,
                elapsed_ticks=floor.local_time-started, seconds=wall, player_hp=player.fighter.hp,
                outcome=engine.outcome.value, sampled_modes=dict(modes),
                maximum_at_station=maximum_at_station, blocked_journey_samples=blocked_journey_samples,
                active_investigations_at_end=sum(a.combat is not None and a.combat.investigation is not None
                                                 for a in floor.actors),
                incident_position=origin, informed_actors=[(a.name, position) for a, position in informed.items()])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--floor", type=int, default=8)
    parser.add_argument("--ordinary", action="store_true", help="use a naturally populated floor")
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--trials", type=int, default=3)
    args = parser.parse_args()
    for provoke in (False, True):
        rows = [trial(args.seed, args.floor, demonstration=not args.ordinary, provoke=provoke, ticks=args.ticks)
                for _ in range(args.trials)]
        result = rows[0] | {"seconds": median(row["seconds"] for row in rows)}
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
