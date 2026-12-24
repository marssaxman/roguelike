"""Development scenario and decision inspection for an off-duty archer."""
from __future__ import annotations

from typing import TYPE_CHECKING

from art_ids import SpriteId
from components.appearance import Appearance
from components.combat import RangedCombat
from engine import RunOutcome
from entity import CreatureKind
from household.ai import HouseholdAI
from household.environment import environment
from household.motivation import Activity, Capability, Need

if TYPE_CHECKING:
    from engine import Engine
    from entity import Actor


def configure_demo(engine: Engine) -> None:
    floor = engine.game_map
    player = engine.player
    # Isolate the encounter on the selected demo floor so ordinary monsters
    # cannot end the observation before the archer has settled into a meal.
    for actor in list(floor.actors):
        if actor.hostile_toward(player):
            floor.entities.remove(actor)
    candidates = [actor for actor in floor.actors
                  if isinstance(actor.ai, HouseholdAI) and actor.creature_kind is not CreatureKind.CAT]
    if not candidates:
        raise ValueError("This floor has no humanoid resident for the hostility demonstration.")
    archer = min(candidates, key=lambda actor: (not floor.visible[actor.x, actor.y],
                                               actor.distance(player.x, player.y), actor.schedule_id))
    archer.name = "Off-duty archer"
    archer.household_identity = None
    archer.appearance = Appearance(SpriteId.ARCHER)
    archer.fighter.base_power = 2
    archer.combat = RangedCombat()
    # Give this demonstration a hungry resident at the high end of the ordinary
    # need scale. All activity decisions use the ordinary chooser.
    assert isinstance(archer.ai, HouseholdAI)
    archer.ai.levels.update({need: 0 for need in archer.ai.levels})
    archer.ai.levels[Need.HUNGER] = 980_000
    # Start beside a visible dining seat in bow range when one is available.
    # The archer still must select that seat and climb onto it normally.
    env = environment(floor)
    occupied = {(entity.x, entity.y) for entity in floor.entities if entity is not archer}
    approaches = [
        point for opportunity in env.opportunities
        if opportunity.capability is Capability.DINE and opportunity.position not in occupied
        and floor.visible[opportunity.position]
        and 3 <= max(abs(opportunity.position[0]-player.x), abs(opportunity.position[1]-player.y)) <= 6
        for point, _ in env.furniture_approaches.get(opportunity.position, ())
        if floor.walkable[point] and floor.visible[point] and point not in occupied
        and point not in (floor.entry_location, floor.exit_location)
    ]
    assert player.ai is not None
    routes = [(len(path), point) for point in approaches if (path := player.ai.get_path_to(*point))]
    if routes:
        _, position = min(routes)
        archer.place(*position)
        archer.ai.room = 0
        archer.ai.last_visits.clear()
        archer.ai.observe_room()
    engine.hostility_demo_archer = archer


def toggle_archer(engine: Engine) -> str:
    archer = engine.hostility_demo_archer
    if (engine.outcome is not RunOutcome.IN_PROGRESS or archer is None
            or not archer.is_alive or archer not in engine.game_map.entities):
        return "The off-duty archer is unavailable on this floor."
    if archer.hostile_toward(engine.player):
        archer.clear_hostility_toward(engine.player)
        engine.player.clear_hostility_toward(archer)
        return "Off-duty archer is neutral toward the player."
    archer.become_hostile_toward(engine.player)
    return "Off-duty archer is hostile toward the player."


def describe_actor(actor: Actor) -> str:
    household = actor.household_controller
    ordinary = type(household).__name__ if household is not None else type(actor.ai).__name__
    behavior = household.describe_decision() if household is not None else actor.name
    combat = actor.combat
    target = combat.target if combat is not None else None
    report = actor.alarm
    now = actor.gamemap.local_time
    alarm = "none"
    if report is not None:
        alarm = (f"{report.culprit.name} at {report.position}, age {now-report.observed_at} ticks, "
                 f"intensity {report.intensity(now):.2f}, expires {report.expires_at}")
    investigation = combat.investigation.position if combat and combat.investigation else None
    station = None
    if household and household.goal and household.goal.activity in (Activity.WATCH, Activity.SEEK):
        if household.goal.furnishing is not None:
            station = household.goal.furnishing.site.position
    seen = str(combat.last_seen if combat else None)
    if combat and combat.last_seen is not None and combat.observed_at >= 0:
        seen += f", age {now-combat.observed_at} ticks"
    return (f"{behavior}\n  ordinary {ordinary}; combat {type(combat).__name__ if combat else 'none'}; "
            f"hostile toward player {actor.hostile_toward(actor.gamemap.engine.player)}; "
            f"target {target.name if target else 'none'}; "
            f"last seen {seen}; alarm {alarm}; investigation {investigation}; station {station}")
