"""Guard stations and a small independently seeded security population."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import numpy as np

import entity_factories
from furnishing import FurnishedFloor, Kind, Placement, Pose, Site, SizedOffering
from furnishing.geometry import RoomAccess
from generation_seeds import GenerationSeeds, Stream
from household.ai import HouseholdAI
from household.environment import adjacent, environment
from household.motivation import Activity, GUARD
from household.population import reachable_count, residential_space

if TYPE_CHECKING:
    from entity import Actor
    from game_map import GameMap
    from maze.basemap import Position
    from numpy.random import Generator


def add_station(floor: GameMap, furnished: FurnishedFloor, rng: Generator) -> Placement | None:
    """Add a single solid, accessible station after ordinary furniture and loot placement."""
    architecture = furnished.architecture
    blocked = {(e.x, e.y) for e in floor.entities}
    reserved = set(architecture.approaches | architecture.landings)
    reserved.update(p for point in tuple(reserved) for p in adjacent(point))
    candidates = []
    access = {}
    for room in sorted(floor.base_map.rooms, key=lambda r: r.id):
        information = architecture.analysis.rooms[room.id]
        tiles = information.tiles
        if room.is_corridor() or len(tiles) < 20:
            continue
        openings = [opening.approach for opening in information.openings]
        for point in sorted(tiles - reserved - blocked):
            if not floor.walkable[point]:
                continue
            clear = [p for p in adjacent(point) if p in tiles and floor.walkable[p]
                     and p not in reserved and p not in blocked]
            if len(clear) < 2:
                continue
            distance = min((abs(point[0]-p[0])+abs(point[1]-p[1]) for p in openings), default=5)
            # Tuck furniture against an edge near, but outside, circulation.
            edge = sum(p not in tiles or not floor.walkable[p] for p in adjacent(point))
            candidates.append((abs(distance-4) - .5*edge + float(rng.random()), room.id, point))
    for _, room_id, point in sorted(candidates):
        room_record = furnished.rooms[room_id]
        if room_id not in access:
            access[room_id] = RoomAccess(architecture, architecture.analysis.rooms[room_id], room_record.placements)
        inspected = access[room_id].inspect(Kind.GUARD_STATION, point, Pose())
        if not isinstance(inspected, Site):
            continue
        clear = [p for p in sorted(inspected.perimeter) if p in access[room_id].ordinary_clear
                 and p not in reserved and p not in blocked]
        if len(clear) < 2:
            continue
        # The post must be a clear, standable tile with at least two exits.
        post = next((p for p in clear if sum(q in access[room_id].ordinary_clear and q != point
                                            for q in adjacent(p)) >= 2
                     and access[room_id]._ordinary_failure(frozenset({point, p})) is None), None)
        if post is None:
            continue
        identity = max((p.offering.id for p in room_record.placements), default=0) + 1
        station = Placement(SizedOffering(identity, Kind.GUARD_STATION), Site(room_id, point, post))
        furnished.rooms[room_id] = replace(room_record, placements=room_record.placements + (station,))
        floor._derive_terrain_masks()
        return station
    return None


def configure_guard(actor: Actor, personality_rng: Generator, levels_rng: Generator) -> None:
    actor.security = actor.protected = actor.can_report = True
    actor.hostile_to_player = False
    actor.ai = HouseholdAI(actor)
    actor.ai.configure(GUARD, GUARD.sample(personality_rng), levels_rng)


def populate_security(floor: GameMap, number: int, seeds: GenerationSeeds) -> None:
    posts = [op.position for op in environment(floor).opportunities if op.activity is Activity.WATCH]
    if not posts:
        return
    rng = seeds.rng(Stream.SECURITY, floor=number, key=(1,))
    # Repurpose one existing soldier or archer where possible. The other hostile
    # monsters retain their existing stats and positions.
    available = [actor for actor in floor.actors if actor.security]
    if available:
        guard = min(available, key=lambda a: (min(a.distance(*p) for p in posts), a.schedule_id))
    else:
        space = residential_space(floor)
        cost = np.array(floor.walkable, dtype=np.int8)
        for actor in floor.actors:
            if actor.household_controller is not None and cost[actor.x, actor.y]:
                cost[actor.x, actor.y] = 0
        entry = floor.entry_location
        if entry is None:
            return
        reachable = reachable_count(cost, entry)
        position = None
        for point in sorted(space.points, key=lambda p: (min(abs(p[0]-q[0])+abs(p[1]-q[1]) for q in posts), p)):
            cost[point] = 0
            if reachable_count(cost, entry) == reachable - 1:
                position = point
                break
            cost[point] = 1
        if position is None:
            return
        prototype = entity_factories.soldier if rng.integers(2) else entity_factories.archer
        guard = prototype.spawn(floor, *position)
    configure_guard(guard, seeds.rng(Stream.SECURITY, floor=number, key=(2,)),
                    seeds.rng(Stream.SECURITY, floor=number, key=(3,)))
