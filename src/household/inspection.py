"""Describe a resident's current decisions for the F9 inspector."""
from __future__ import annotations

from typing import TYPE_CHECKING

from household.motivation import Activity

if TYPE_CHECKING:
    from entity import Actor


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
    if (household and household.goal and household.goal.activity in (Activity.WATCH, Activity.SEEK)
            and household.goal.furnishing is not None):
        station = household.goal.furnishing.site.position
    seen = str(combat.last_seen if combat else None)
    if combat and combat.last_seen is not None and combat.observed_at >= 0:
        seen += f", age {now-combat.observed_at} ticks"
    return (f"{behavior}\n  ordinary {ordinary}; combat {type(combat).__name__ if combat else 'none'}; "
            f"hostile toward player {actor.hostile_toward(actor.gamemap.engine.player)}; "
            f"target {target.name if target else 'none'}; "
            f"last seen {seen}; alarm {alarm}; investigation {investigation}; station {station}")
