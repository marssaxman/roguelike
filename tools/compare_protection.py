"""Compare ordinary melee encounters under the old and expanded Witness rules."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from actions import BumpAction
from components.combat import CombatBehavior
from engine import Engine
from entity import Actor
from household import alarm
from setup_game import new_game


def observe(world: Engine, number: int, turns: int, *, previous: bool) -> dict:
    engine = deepcopy(world)
    engine.game_world.go_to_starting_level(number)
    engine.update_fov()
    floor, player = engine.game_map, engine.player
    assert player.ai is not None
    if previous:
        # Restore the original monster declarations for this comparison only.
        for actor in floor.actors:
            if actor is not player and not actor.security and actor.household_controller is None:
                actor.protected = actor.can_report = False
    initial_hostiles = {a for a in floor.actors if a.hostile_toward(player)}
    informed: set[Actor] = set()
    witnessed: set[Actor] = set()
    victims: set[Actor] = set()
    investigating: set[Actor] = set()
    responding: set[Actor] = set()
    hits = witnessed_hits = warnings = 0
    original_report = alarm.report_aggression
    original_warn = alarm.WarnAction.perform
    original_combat = CombatBehavior.choose_action

    def report(attacker, victim):
        nonlocal hits, witnessed_hits
        original_report(attacker, victim)
        if attacker is not player:
            return
        hits += 1
        victims.add(victim)
        # Fresh firsthand observations carry this attack's exact floor tick.
        if any(a is not victim and a.alarm is not None and a.alarm.observed_at == floor.local_time
               for a in floor.actors):
            witnessed_hits += 1
            witnessed.add(victim)

    def warn(action):
        nonlocal warnings
        original_warn(action)
        warnings += 1

    def combat(component, controller):
        action = original_combat(component, controller)
        actor = controller.entity
        if actor.security and actor.alarm is not None and action is not None:
            if component.investigation is not None:
                investigating.add(actor)
            if component.investigation is not None or component.target is player:
                responding.add(actor)
        return action

    with (patch.object(alarm, "report_aggression", report),
          patch.object(alarm.WarnAction, "perform", warn),
          patch.object(CombatBehavior, "choose_action", combat)):
        for _ in range(turns):
            if not player.is_alive:
                break
            # Follow the shortest ordinary route to an original hostile. The
            # player uses normal bumps and the entire floor remains active.
            paths = [path for a in floor.actors if a in initial_hostiles
                     and (path := player.ai.get_path_to(a.x, a.y))]
            if not paths:
                break
            x, y = min(paths, key=len)[0]
            if not engine.perform_player_action(BumpAction(player, x - player.x, y - player.y)):
                break
            informed.update(a for a in floor.actors if a.alarm is not None)

    return dict(ticks=engine.time, hp=player.fighter.hp, hits=hits,
                witnessed_hits=witnessed_hits, opponents=len(victims), witnessed_opponents=len(witnessed),
                informed=len(informed), newly_hostile=len(informed - initial_hostiles),
                warnings=warnings, guards_informed=sum(a.security for a in informed),
                neutral_guards=sum(a.security for a in informed - initial_hostiles),
                responding=len(responding), investigating=len(investigating))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=[14, 42, 78, 7])
    parser.add_argument("--floors", type=int, nargs="+", default=[1, 4, 7])
    parser.add_argument("--turns", type=int, default=60)
    args = parser.parse_args()
    for seed in args.seeds:
        world = new_game(seed=seed)
        for number in args.floors:
            print(json.dumps(dict(seed=seed, floor=number,
                                  previous=observe(world, number, args.turns, previous=True),
                                  expanded=observe(world, number, args.turns, previous=False))), flush=True)


if __name__ == "__main__":
    main()
