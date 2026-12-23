"""Time-weighted observation of production household actions and decisions.

No player enters the observed floor. Hostile actors remain stationary obstacles.
The only instrumentation wraps production action and chooser entry points.
"""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import numpy as np
from engine import Engine
import entity_factories
from furnishing import Kind
from game_world import GameWorld
from generation_seeds import GenerationSeeds, Stream
import household.ai as household_ai
from household.ai import HouseholdAI
from household.environment import Routes, environment
from household.motivation import (Activity, Capability, ESSENTIAL, IDLE_UTILITY, NEED_SCALE,
                                   Need, PROFILES, RULES)
from maze.basemap import Tile
from maze.create import TOWER_SHAPE, TOWER_STORIES

CASES = [(42, 8, True), (42, 1, False), (78, 1, False), (14, 1, False)]
CAPABILITIES = {Activity.EAT: {Capability.DINE, Capability.FEED}, Activity.REST: {Capability.REST},
                Activity.READ: {Capability.READ}, Activity.SLEEP: {Capability.SLEEP}}
SEVERE = 850_000
PROLONGED = 10_000
MOTIVE_DRIFT = 10_000  # 0.01 normalized need, per consecutive idle decision.


def location(ai):
    floor = ai.entity.gamemap
    point = ai.position
    item = floor.furniture_at.get(point)
    if item is not None:
        return {Kind.CHAIR: 'chair', Kind.ARMCHAIR: 'armchair/couch', Kind.SETTEE: 'armchair/couch',
                Kind.BED: 'bed'}.get(item.offering.kind, 'other furniture')
    room = environment(floor).room_at.get(point)
    if room is None or floor.base_map.tiles[point] is Tile.DOOR or any(
        r.id == room and r.is_corridor() for r in floor.base_map.rooms
    ):
        return 'passage'
    return 'room'


@dataclass
class Segment:
    start: int
    end: int
    position: tuple[int, int]
    location: str
    mode: str
    reason: str
    flags: tuple[str, ...]
    levels: dict
    rates: dict

    @property
    def duration(self):
        return self.end - self.start


def describe_idle(ai, routes, reserved):
    """Availability flags are nonexclusive and concern ideal relief utility.

    A relevant fixed activity could exceed the idle utility from relief alone
    at quality 1 and zero travel. We inspect actual compatible opportunities
    using the same resolved Routes and validity rules as the chooser. Strolling
    has no fixed relief and is covered by the actual best-score statistic.
    """
    flags = []
    env = environment(ai.entity.gamemap)
    for activity, capabilities in CAPABILITIES.items():
        if not capabilities & ai.characteristics.capabilities:
            continue
        if sum(ai._benefit(need, relief) for need, relief in RULES[activity].relief.items()) <= IDLE_UTILITY:
            continue
        valid = [goal for goal in env.opportunities if goal.activity is activity
                 and goal.capability in ai.characteristics.capabilities and goal.valid(ai.entity.gamemap)]
        if not valid:
            flags.append((activity.value, 'unavailable'))
            continue
        free = [goal for goal in valid if goal.position not in routes.blocked and goal.position not in reserved]
        if not free:
            flags.append((activity.value, 'occupied/reserved'))
        elif not any(routes.approach(goal.position) is not None for goal in free):
            flags.append((activity.value, 'unreachable'))
    return flags


def contiguous(segments, key):
    """Return observed runs of equal, non-None keys as half-open intervals."""
    runs = []
    for segment in segments:
        value = key(segment)
        if value is None:
            continue
        if runs and runs[-1][2] == value and runs[-1][1] == segment.start:
            runs[-1] = (runs[-1][0], segment.end, value)
        else:
            runs.append((segment.start, segment.end, value))
    return runs


def distribution(values):
    if not values:
        return {'count': 0}
    return dict(count=len(values), median=float(np.median(values)), p90=float(np.percentile(values, 90)),
                maximum=max(values), minimum=min(values))


def severe_intervals(segments, need):
    """Integrate exact integer-tick intervals at or above the AI urgency threshold."""
    intervals = []
    for segment in segments:
        if need not in segment.levels:
            continue
        value = segment.levels[need]
        rate = segment.rates.get(need, 0)
        duration = segment.duration
        start, end = 0, duration
        if value < SEVERE:
            if rate <= 0:
                continue
            start = (SEVERE - value + rate - 1) // rate
        elif rate < 0:
            end = min(duration, (value - SEVERE) // -rate + 1)
        if start >= end:
            continue
        start += segment.start
        end += segment.start
        if intervals and intervals[-1][1] == start:
            intervals[-1] = intervals[-1][0], end
        else:
            intervals.append((start, end))
    lengths = [end - start for start, end in intervals]
    return {'ticks': sum(lengths), 'longest': max(lengths, default=0)}


def advance_residents(floor, until):
    """Observe the active floor without a player or scheduled hostile actions."""
    engine = floor.engine
    assert engine.game_map is floor and engine.player not in floor.entities
    # Preserve each excluded actor's relative delay across the observation.
    for actor in floor.actors:
        if not isinstance(actor.ai, HouseholdAI):
            actor.next_ready += until - engine.time
    engine.player.next_ready = until
    engine.handle_enemy_turns()
    engine.time = until


class Observation:
    def __init__(self, floor, horizon):
        self.floor = floor
        self.start = floor.clock_time
        self.end = self.start + horizon
        self.actors = {a.schedule_id: a.ai for a in floor.actors if isinstance(a.ai, HouseholdAI)}
        self.segments = {identity: [] for identity in self.actors}
        self.pending = {}
        self.decisions = {identity: [] for identity in self.actors}
        self.previous_idle = {}
        self.last_idle_flags = {}
        self.routes = None
        for identity, ai in self.actors.items():
            self.snapshot(identity, ai, self.start)

    def snapshot(self, identity, ai, tick):
        reason = ai.reason
        flags = ()
        if ai.mode == 'idle':
            if reason == 'no reachable activity worth the journey':
                reason = 'below threshold' if ai.decisions else 'no reachable candidate'
                flags = self.last_idle_flags.get(identity, ())
            elif reason in ('route blocked; reconsidering', 'route lost; reconsidering', 'destination unavailable', 'journey expired'):
                reason = 'disrupted journey'
            elif reason == 'clearing the landing':
                reason = 'landing blocked'
        self.pending[identity] = Segment(tick, tick, ai.position, location(ai), ai.mode, reason,
                                         flags, ai.levels.copy(), ai.pending_rates.copy())

    def finish_interval(self, identity, tick):
        segment = self.pending[identity]
        segment.end = tick
        if segment.duration:
            self.segments[identity].append(segment)

    def capture_routes(self, actor):
        self.routes = Routes(actor)
        return self.routes

    def run(self):
        original_perform = HouseholdAI.perform
        original_choose = HouseholdAI.choose

        def perform(ai):
            identity = ai.entity.schedule_id
            now = self.floor.clock_time
            self.finish_interval(identity, now)
            duration = original_perform(ai)
            self.snapshot(identity, ai, now)
            return duration

        def choose(ai):
            identity = ai.entity.schedule_id
            reserved = frozenset(other.goal.position for other in self.actors.values()
                                 if other is not ai and other.goal is not None)
            previous_reason = ai.reason
            self.routes = None
            start = perf_counter()
            original_choose(ai)
            seconds = perf_counter() - start
            assert self.routes is not None
            idle = ai.goal is None
            record = dict(idle=idle, seconds=seconds, best=ai.decisions[0].score if ai.decisions else None,
                          consecutive=False, same_world=False, small_drift=False, stable=False, availability=[])
            if idle:
                availability = describe_idle(ai, self.routes, reserved)
                record['availability'] = availability
                self.last_idle_flags[identity] = tuple(sorted({flag for _, flag in availability}))
                if previous_reason in ('destination unavailable', 'journey expired', 'route blocked; reconsidering', 'route lost; reconsidering'):
                    self.last_idle_flags[identity] += ('replan after disruption',)
                signature = (ai.position, frozenset(self.routes.blocked), reserved,
                             id(environment(self.floor)), tuple(sorted(ai.last_visits.items())))
                previous = self.previous_idle.get(identity)
                if previous is not None:
                    old_signature, levels, age = previous
                    record['consecutive'] = True
                    record['same_world'] = signature[:4] == old_signature[:4]
                    record['small_drift'] = all(abs(value - levels[need]) <= MOTIVE_DRIFT
                                                for need, value in ai.levels.items())
                    record['stable'] = (signature == old_signature and ai.age - age <= 300
                                        and record['small_drift'])
                self.previous_idle[identity] = signature, ai.levels.copy(), ai.age
            else:
                self.previous_idle.pop(identity, None)
                self.last_idle_flags.pop(identity, None)
            self.decisions[identity].append(record)

        with (patch.object(HouseholdAI, 'perform', perform), patch.object(HouseholdAI, 'choose', choose),
              patch.object(household_ai, 'Routes', self.capture_routes)):
            advance_residents(self.floor, self.end)
        for identity, ai in self.actors.items():
            self.finish_interval(identity, self.end)
            ai.sync()
            assert sum(segment.duration for segment in self.segments[identity]) == self.end - self.start

    def summary(self):
        overall = Counter()
        idle_locations = Counter()
        idle_reasons = Counter()
        idle_flags = Counter()
        idle_lengths = []
        stationary_lengths = []
        residents = []
        for identity, ai in self.actors.items():
            segments = self.segments[identity]
            modes = Counter()
            locations = Counter()
            for segment in segments:
                modes[segment.mode] += segment.duration
                if segment.mode == 'idle':
                    locations[segment.location] += segment.duration
                    idle_reasons[segment.reason] += segment.duration
                    for flag in segment.flags:
                        idle_flags[flag] += segment.duration
            overall.update(modes)
            idle_locations.update(locations)
            idle = contiguous(segments, lambda s: True if s.mode == 'idle' else None)
            stationary = contiguous(segments, lambda s: s.position)
            standing = contiguous(segments, lambda s: (s.position, s.location)
                                  if s.mode == 'idle' and s.location in ('room', 'passage') else None)
            idle_lengths.extend(end-start for start, end, _ in idle)
            stationary_lengths.extend(end-start for start, end, _ in stationary)
            longest_stand = max(standing, key=lambda s: s[1]-s[0], default=None)
            longest_passage = max((s for s in standing if s[2][1] == 'passage'),
                                  key=lambda s: s[1]-s[0], default=None)
            rooms = {environment(self.floor).room_at.get(s.position) for s in segments}
            residents.append(dict(id=identity, role=ai.entity.name,
                                  profile=('Ada', 'Basil', 'Celia', 'Dorian', 'Edith', 'Felix')[PROFILES.index(ai.personality)]
                                  if ai.personality in PROFILES else 'Cat', curiosity=ai.personality.curiosity,
                                  modes=dict(modes), idle_locations=dict(locations), rooms=len(rooms-{None}),
                                  remembered=len(ai.last_visits), longest_stationary=max(end-start for start, end, _ in stationary),
                                  longest_standing={'ticks': longest_stand[1]-longest_stand[0], 'position': longest_stand[2][0],
                                                    'location': longest_stand[2][1]} if longest_stand else None,
                                  longest_passage_standing={'ticks': longest_passage[1]-longest_passage[0],
                                                            'position': longest_passage[2][0]} if longest_passage else None,
                                  prolonged_stationary=sum(end-start >= PROLONGED for start, end, _ in stationary),
                                  severe={need.value: severe_intervals(segments, need) for need in ESSENTIAL},
                                  decision_count=len(self.decisions[identity]),
                                  idle_decisions=sum(d['idle'] for d in self.decisions[identity])))
        decisions = [d for rows in self.decisions.values() for d in rows]
        idle_decisions = [d for d in decisions if d['idle']]
        best = [d['best'] for d in idle_decisions if d['best'] is not None]
        availability = Counter(f'{activity}: {flag}' for d in idle_decisions for activity, flag in d['availability'])
        return dict(total_ticks=sum(overall.values()), modes=dict(overall), idle_locations=dict(idle_locations),
                    idle_reasons=dict(idle_reasons), idle_flags=dict(idle_flags),
                    idle_episodes=distribution(idle_lengths), stationary_episodes=distribution(stationary_lengths),
                    prolonged_idle=sum(t >= PROLONGED for t in idle_lengths),
                    prolonged_stationary=sum(t >= PROLONGED for t in stationary_lengths),
                    decisions=len(decisions), decision_seconds=sum(d['seconds'] for d in decisions),
                    idle_decisions=len(idle_decisions), idle_decision_seconds=sum(d['seconds'] for d in idle_decisions),
                    consecutive_idle=sum(d['consecutive'] for d in idle_decisions),
                    unchanged_world=sum(d['same_world'] for d in idle_decisions),
                    small_motive_drift=sum(d['small_drift'] for d in idle_decisions),
                    stable_idle=sum(d['stable'] for d in idle_decisions),
                    stable_seconds=sum(d['seconds'] for d in idle_decisions if d['stable']),
                    best_idle_score=distribution(best), no_best=len(idle_decisions)-len(best),
                    near_threshold=sum(IDLE_UTILITY-score <= .02 for score in best),
                    unavailable_activity_decisions=dict(availability), residents=residents)


def analyze(seed, number, demo, ticks, lead_in=0):
    seeds = GenerationSeeds(seed)
    engine = Engine(deepcopy(entity_factories.player), seeds.rng(Stream.SIMULATION))
    engine.game_world = GameWorld(engine=engine, seeds=seeds, map_shape=TOWER_SHAPE,
                                 tower_floors=TOWER_STORIES, household_demo=number if demo else None)
    floor = engine.game_world.tower[number-1]
    engine.activate_floor(floor)
    if lead_in:
        advance_residents(floor, lead_in)
        for actor in floor.actors:
            if isinstance(actor.ai, HouseholdAI):
                actor.ai.sync()
    before = [(a.schedule_id, a.x, a.y, a.next_ready - engine.time)
              for a in floor.actors if not isinstance(a.ai, HouseholdAI)]
    observation = Observation(floor, ticks)
    start = perf_counter()
    observation.run()
    seconds = perf_counter() - start
    after = [(a.schedule_id, a.x, a.y, a.next_ready - engine.time)
             for a in floor.actors if not isinstance(a.ai, HouseholdAI)]
    assert before == after
    assert engine.time == lead_in + ticks
    return dict(seed=seed, floor=number, demo=demo, lead_in_ticks=lead_in, elapsed_ticks=ticks, diagnostic_seconds=seconds,
                **observation.summary())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', nargs=2, type=int, metavar=('SEED', 'FLOOR'))
    parser.add_argument('--demo', action='store_true', help='use the demonstration population for --case')
    parser.add_argument('--ticks', type=int, default=100_000)
    parser.add_argument('--lead-in-ticks', type=int, default=0, help='optional resident observation lead-in')
    args = parser.parse_args()
    if args.ticks <= 0 or args.lead_in_ticks < 0:
        parser.error('observation must be positive and lead-in nonnegative')
    cases = [(args.case[0], args.case[1], args.demo)] if args.case else CASES
    for case in cases:
        print(json.dumps(analyze(*case, args.ticks, args.lead_in_ticks)), flush=True)


if __name__ == '__main__':
    main()
