"""Measure production startup, floor transitions and ordinary player turns."""
from collections import defaultdict
from contextlib import ExitStack
import argparse
import cProfile
from hashlib import sha256
import json
from pathlib import Path
import pstats
from statistics import median
import sys
from time import perf_counter
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import maze.create
import procgen
import game_world
from actions import WaitAction
from engine import RunOutcome
from game_map import GameMap
from household.ai import HouseholdAI
from setup_game import new_game


def resident_state(floor: GameMap) -> list[tuple]:
    """Stable state including intention, decision alternatives, and relative delay."""
    return [(a.schedule_id, a.name, a.x, a.y, a.appearance.sprite, a.appearance.facing,
             a.appearance.tint, a.next_ready - floor.clock_time,
             {key: value for key, value in vars(a.ai).items() if key != 'entity'})
            for a in floor.actors if isinstance(a.ai, HouseholdAI)]


def digest(floors: list[GameMap]) -> str:
    return sha256(repr([resident_state(floor) for floor in floors]).encode()).hexdigest()


def trial(seed: int, turns: int, demo_floor: int | None = None) -> dict:
    elapsed = defaultdict(float)
    calls = defaultdict(int)

    def timed(name, fn):
        def measure(*args, **kwargs):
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
        engine = new_game(seed=seed, household_demo=demo_floor)
        startup = perf_counter() - start
        floors = engine.game_world.tower
        state = digest(floors)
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
                    simulation_decisions=calls['decision'], state=state,
                    simulation_state=digest([engine.game_map]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, nargs='+', default=[42, 78, 14])
    parser.add_argument('--trials', type=int, default=3)
    parser.add_argument('--active-turns', type=int, default=50, help='ordinary player waits to measure')
    parser.add_argument('--demo-floor', type=int, choices=range(1, 11), metavar='FLOOR')
    parser.add_argument('--profile', type=Path, help='profile one trial separately from timed trials')
    args = parser.parse_args()
    if args.profile:
        profiler = cProfile.Profile()
        profiler.runcall(trial, args.seeds[0], args.active_turns, args.demo_floor)
        profiler.dump_stats(str(args.profile))
        pstats.Stats(profiler, stream=sys.stderr).sort_stats('cumulative').print_stats(25)
        return
    for seed in args.seeds:
        rows = [trial(seed, args.active_turns, args.demo_floor) for _ in range(args.trials)]
        summary = {key: median(row[key] for row in rows) for key in rows[0]
                   if isinstance(rows[0][key], (float, int))}
        for key in ('state', 'simulation_state'):
            assert len({row[key] for row in rows}) == 1, key
            summary[key] = rows[0][key]
        print(json.dumps(dict(summary=summary, trials=rows)), flush=True)


if __name__ == '__main__':
    main()
