"""Arrange a small encounter on a real furnished floor; all turns are ordinary gameplay."""
from __future__ import annotations

from typing import TYPE_CHECKING

import furniture_movement as physical
from household.alarm import hearing_cells
from household.environment import adjacent, environment
from household.motivation import Activity, Capability, Need
from perception import sight_field

if TYPE_CHECKING:
    from engine import Engine


def configure_demo(engine: Engine) -> None:
    floor = engine.game_map
    player = engine.player
    residents = [a for a in floor.actors if a.household_controller is not None and a.can_report and not a.security]
    guards = [a for a in floor.actors if a.security and a.household_controller is not None
              and not a.hostile_toward(player)]
    env = environment(floor)
    posts = [op.position for op in env.opportunities if op.activity is Activity.WATCH]
    if len(residents) < 2 or not guards or not posts:
        raise ValueError("This floor needs two residents and a guard station for the witness demonstration.")
    victim, witness = residents[:2]
    guard = guards[0]
    post = posts[0]
    for actor in list(floor.actors):
        if actor not in (player, victim, witness, guard):
            floor.entities.remove(actor)
    guard.place(*post)
    # Stagger the watchman's recovery so the messenger can clear the narrow
    # approach before the guard sets out to investigate.
    guard.next_ready += 50
    guard_view = sight_field(guard)
    heard = hearing_cells(floor, post)
    reserved = {floor.entry_location, floor.exit_location}
    blocked = {(e.x, e.y) for e in floor.entities if e.blocks_movement and e not in (player, victim, witness)}
    seats = sorted({op.position for op in env.opportunities if op.capability is Capability.DINE
                    and op.position not in heard and not guard_view[op.position] and op.position not in blocked})
    options = []
    for seat in seats:
        for second in seats:
            if second == seat or env.room_at.get(seat) != env.room_at.get(second):
                continue
            if max(abs(seat[0]-second[0]), abs(seat[1]-second[1])) > 4:
                continue
            for approach in adjacent(seat):
                if (not floor.in_bounds(*approach) or not floor.walkable[approach] or approach in reserved
                        or approach in blocked or approach in heard or guard_view[approach]
                        or not physical.contact(floor, approach, seat)):
                    continue
                # Prefer the room near the original arrival and a witness close to the meal.
                options.append((player.distance(*approach), abs(seat[0]-second[0])+abs(seat[1]-second[1]),
                                seat, second, approach))
    if not options:
        raise ValueError("No suitable dining room outside the guard's sight and hearing; try seed 42, floor 8.")
    _, _, seat, second, approach = min(options)
    player.place(*approach)
    victim.place(*seat)
    witness.place(*second)
    for resident in (victim, witness, guard):
        ai = resident.household_controller
        assert ai is not None
        ai.levels.update({need: 0 for need in ai.levels})
        if resident is guard:
            ai.levels[Need.DUTY] = 950_000
        else:
            ai.levels[Need.HUNGER] = 980_000
        ai.room = 0
        ai.last_visits.clear()
        ai.observe_room()
    # Let the dining-room approach start open so the messenger reaches the
    # guard before settling in the narrow protection approach. Other doors
    # retain their ordinary initial state and all subsequent actions are live.
    assert guard.ai is not None
    path = guard.ai.get_path_to(*approach)
    approach_doors = [floor.door_at[point] for point in path if point in floor.door_at]
    if approach_doors:
        approach_doors[-1].set_open(True, refresh=False)
    engine.update_fov()
