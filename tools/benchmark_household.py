"""Measure production startup, floor transitions and ordinary player turns."""
from collections import defaultdict
from collections.abc import Callable
from contextlib import ExitStack
import argparse
import cProfile
import json
from pathlib import Path
import pstats
from statistics import median
import sys
from time import perf_counter
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import maze.create
import procgen
import game_world
from actions import WaitAction
from engine import RunOutcome
from household.ai import HouseholdAI
from setup_game import new_game
from generation_seeds import parse_seed


def trial(seed: int, turns: int, floor: int | None = None) -> dict[str, Any]:
    elapsed: dict[str, float] = defaultdict(float)
    calls: dict[str, int] = defaultdict(int)

    def timed(name: str, fn: Callable[..., Any]) -> Callable[..., Any]:
        def measure(*args: Any, **kwargs: Any) -> Any:
            start = perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                elapsed[name] += perf_counter() - start
                calls[name] += 1
        return measure

    with ExitStack() as stack:
        for module, attr, name in ((maze.create, 'tower', 'geometry'),
                                   (procgen, 'furnish_floor', 'furnishing'),
                                   (procgen, 'build_environment', 'environment'),
                                   (game_world, 'populate_households', 'population'),
                                   (HouseholdAI, 'choose', 'decision')):
            stack.enter_context(patch.object(module, attr, timed(name, getattr(module, attr))))
        start = perf_counter()
        engine = new_game(seed=seed, household_floor=floor)
        startup = perf_counter() - start
        floors = engine.game_world.tower
        initial_floor = engine.game_world.current_floor
        start = perf_counter()
        if initial_floor < len(floors):
            engine.game_world.go_to_next_level()
        else:
            engine.game_world.go_to_prev_level()
        transition = perf_counter() - start
        # Return to the initial landing at tick zero, before measuring play.
        engine.game_world.go_to_starting_level(initial_floor)
        engine.update_fov(record_exploration=False)
        moves = 0
        start = perf_counter()
        for _ in range(turns):
            if engine.outcome is not RunOutcome.IN_PROGRESS:
                break
            if engine.perform_player_action(WaitAction(engine.player)):
                moves += 1
        simulation = perf_counter() - start
        return dict(seed=seed, startup=startup, geometry=elapsed['geometry'], furnishing=elapsed['furnishing'],
                    environment=elapsed['environment'], population=elapsed['population'], transition=transition,
                    turns=moves, elapsed_ticks=engine.time, hp=engine.player.fighter.hp,
                    simulation=simulation, simulation_decision=elapsed['decision'],
                    simulation_decisions=calls['decision'])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=parse_seed, nargs='+', default=[42])
    parser.add_argument('--trials', type=int, default=1)
    parser.add_argument('--active-turns', type=int, default=50, help='ordinary player waits to measure')
    parser.add_argument('--floor', type=int, choices=range(1, 11), metavar='FLOOR')
    parser.add_argument('--profile', type=Path, help='profile one trial separately from timed trials')
    args = parser.parse_args()
    if args.profile:
        profiler = cProfile.Profile()
        profiler.runcall(trial, args.seeds[0], args.active_turns, args.floor)
        profiler.dump_stats(str(args.profile))
        pstats.Stats(profiler, stream=sys.stderr).sort_stats('cumulative').print_stats(25)
        return
    for seed in args.seeds:
        rows = [trial(seed, args.active_turns, args.floor) for _ in range(args.trials)]
        summary = {key: median(row[key] for row in rows) for key in rows[0]
                   if isinstance(rows[0][key], (float, int))}
        print(json.dumps(dict(summary=summary, trials=rows)), flush=True)


if __name__ == '__main__':
    main()
