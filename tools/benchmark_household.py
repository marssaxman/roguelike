"""Measure production startup, first arrivals and resident-only simulation."""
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
from actions import WaitAction
from engine import Engine, RunOutcome
from game_map import GameMap
from household.ai import HouseholdAI
from household.population import WARMUP_TICKS
from setup_game import new_game


def resident_state(floor: GameMap) -> list[tuple]:
    """Stable state including intention, decision alternatives, and relative delay."""
    return [(a.schedule_id, a.name, a.x, a.y, a.appearance.sprite, a.appearance.facing,
             a.appearance.tint, a.next_ready - floor.clock_time,
             {key: value for key, value in vars(a.ai).items() if key != 'entity'})
            for a in floor.actors if isinstance(a.ai, HouseholdAI)]


def digest(floors: list[GameMap]) -> str:
    return sha256(repr([resident_state(floor) for floor in floors]).encode()).hexdigest()


def trial(seed: int, ticks: int, eager: bool) -> dict:
    elapsed = defaultdict(float)
    calls = defaultdict(int)
    warm_by_map = {}
    original_warm = Engine.warm_household
    original_populate = procgen.populate_household

    def timed(name, fn):
        def measure(*args, **kwargs):
            start = perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                elapsed[name] += perf_counter() - start
                calls[name] += 1
        return measure

    def warm(engine, floor, duration):
        if floor.household_warmed:
            return original_warm(engine, floor, duration)
        start = perf_counter()
        original_warm(engine, floor, duration)
        seconds = perf_counter() - start
        elapsed['warmup'] += seconds
        warm_by_map[id(floor)] = seconds

    def populate(floor, rng, *, demo=False):
        before = elapsed['warmup']
        start = perf_counter()
        original_populate(floor, rng, demo=demo)
        if eager and not floor.household_warmed and any(isinstance(a.ai, HouseholdAI) for a in floor.actors):
            floor.engine.warm_household(floor, WARMUP_TICKS)
        elapsed['population'] += perf_counter() - start - (elapsed['warmup'] - before)

    with ExitStack() as stack:
        for module, attr, name in ((maze.create, 'tower', 'geometry'),
                                   (procgen, 'furnish_floor', 'furnishing'),
                                   (procgen, 'build_environment', 'environment'),
                                   (HouseholdAI, 'choose', 'decision')):
            stack.enter_context(patch.object(module, attr, timed(name, getattr(module, attr))))
        stack.enter_context(patch.object(Engine, 'warm_household', warm))
        stack.enter_context(patch.object(procgen, 'populate_household', populate))
        start = perf_counter()
        engine = new_game(seed=seed)
        startup = perf_counter() - start
        startup_warm = elapsed['warmup']
        start = perf_counter()
        engine.game_world.go_to_next_level()
        transition = perf_counter() - start
        for floor in engine.game_world.tower:
            if floor is not engine.game_map and not floor.household_warmed and any(isinstance(a.ai, HouseholdAI) for a in floor.actors):
                engine.warm_household(floor, WARMUP_TICKS)
        floors = engine.game_world.tower
        state = digest(floors)
        warm_decision = elapsed['decision']
        warm_decisions = calls['decision']
        floor = floors[0]  # Player is on floor 2; floor 1 is suspended at tick zero.
        horizon = floor.suspended_at + ticks
        start = perf_counter()
        engine._advance_actors(floor, horizon, household_only=True)
        floor.suspended_at = horizon
        for actor in floor.actors:
            if isinstance(actor.ai, HouseholdAI):
                actor.ai.sync()
        simulation = perf_counter() - start
        return dict(seed=seed, startup=startup, geometry=elapsed['geometry'], furnishing=elapsed['furnishing'],
                    environment=elapsed['environment'], population=elapsed['population'],
                    startup_warmup=startup_warm, all_warmup=elapsed['warmup'], transition=transition,
                    warmup_by_floor=[warm_by_map.get(id(f), 0.) for f in floors],
                    warm_decision=warm_decision, warm_decisions=warm_decisions,
                    simulation=simulation, simulation_decision=elapsed['decision'] - warm_decision,
                    simulation_decisions=calls['decision'] - warm_decisions, state=state,
                    simulation_state=digest([floor]))


def active_trial(seed: int, turns: int) -> dict:
    """Time ordinary player waits with all active actors and monsters."""
    engine = new_game(seed=seed)
    original_choose = HouseholdAI.choose
    decisions = 0
    decision_seconds = 0.

    def choose(ai):
        nonlocal decisions, decision_seconds
        start = perf_counter()
        original_choose(ai)
        decision_seconds += perf_counter() - start
        decisions += 1

    moves = 0
    with patch.object(HouseholdAI, 'choose', choose):
        start = perf_counter()
        for _ in range(turns):
            if engine.outcome is not RunOutcome.IN_PROGRESS:
                break
            if engine.perform_player_action(WaitAction(engine.player)):
                moves += 1
        seconds = perf_counter() - start
    return dict(seed=seed, turns=moves, elapsed_ticks=engine.time, hp=engine.player.fighter.hp,
                seconds=seconds, decisions=decisions, decision_seconds=decision_seconds,
                state=digest([engine.game_map]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, nargs='+', default=[42, 78, 14])
    parser.add_argument('--trials', type=int, default=3)
    parser.add_argument('--ticks', type=int, default=20_000)
    parser.add_argument('--eager', action='store_true', help='warm all floors during population for comparison')
    parser.add_argument('--active-turns', type=int, help='measure this many ordinary player waits instead')
    parser.add_argument('--profile', type=Path, help='profile one trial separately from timed trials')
    args = parser.parse_args()
    if args.profile:
        profiler = cProfile.Profile()
        profiler.runcall(trial, args.seeds[0], args.ticks, args.eager)
        profiler.dump_stats(str(args.profile))
        pstats.Stats(profiler, stream=sys.stderr).sort_stats('cumulative').print_stats(25)
        return
    for seed in args.seeds:
        if args.active_turns:
            rows = [active_trial(seed, args.active_turns) for _ in range(args.trials)]
            summary = {key: median(row[key] for row in rows) for key in rows[0] if key != 'state'}
            assert len({row['state'] for row in rows}) == 1
            summary['state'] = rows[0]['state']
            print(json.dumps(dict(summary=summary, trials=rows)), flush=True)
            continue
        rows = [trial(seed, args.ticks, args.eager) for _ in range(args.trials)]
        summary = {key: median(row[key] for row in rows) for key in rows[0]
                   if isinstance(rows[0][key], (float, int))}
        summary['warmup_by_floor'] = [median(row['warmup_by_floor'][i] for row in rows) for i in range(10)]
        for key in ('state', 'simulation_state'):
            assert len({row[key] for row in rows}) == 1, key
            summary[key] = rows[0][key]
        print(json.dumps(dict(summary=summary, trials=rows)), flush=True)


if __name__ == '__main__':
    main()
