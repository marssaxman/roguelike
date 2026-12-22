"""Headless summaries for the same event simulation used by the viewer."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from furnishing import FURNISHING_REVISION
from generation_seeds import GENERATOR_REVISION
from household.decision import MOVE_TICKS, NEED_SCALE
from household.environment import Activity, Scene, generate_scene
from household.simulation import Simulation, make_people


def report(scene: Scene, simulation: Simulation) -> dict[str, object]:
    totals: dict[str, Counter[str]] = {field: Counter() for field in
                                      ("mode_ticks", "selections", "completions", "abandonments", "furnishing_ticks")}
    inhabitants = []
    for person in simulation.people:
        metrics = person.metrics
        totals["mode_ticks"].update(metrics.mode_ticks)
        totals["selections"].update(metrics.selections)
        totals["completions"].update(metrics.completions)
        totals["abandonments"].update(metrics.abandonments)
        totals["furnishing_ticks"].update(metrics.furnishing_ticks)
        inhabitants.append({"id": person.id, "name": person.name, "position": person.position,
                            "current_needs": person.needs, "growth_per_tick": person.growth, "weights": person.weights,
                            "mode": person.mode, "ready": person.ready,
                            "destination": person.plan.position if person.plan else None,
                            "target": person.plan.label if person.plan else None,
                            "path": person.path, **metrics.report(simulation.time)})
    opportunities = {activity.value: sum(o.activity == activity for o in scene.environment.opportunities)
                     for activity in Activity if activity is not Activity.COMPANY}
    rooms = {rid: {"area": len(scene.furnished.architecture.analysis.rooms[rid].tiles),
                   "intentions": room.intended, "realized_capacities": scene.realized[rid].capacities,
                   "objects": len(room.placements),
                   "visits": sum(p.metrics.room_visits[rid] for p in simulation.people),
                   "person_ticks": sum(p.metrics.room_ticks[rid] for p in simulation.people)}
             for rid, room in scene.furnished.rooms.items()}
    data: dict[str, object] = {
        "experiment": 1, "generator_revision": GENERATOR_REVISION, "furnishing_revision": FURNISHING_REVISION,
        "seed": scene.seed, "floor": scene.floor, "population": len(simulation.people),
        "ticks": simulation.time, "actor_events": simulation.actions,
        "walkable_cells": len(scene.environment.walkable), "rooms": rooms,
        "furniture_types": dict(Counter(p.offering.kind.value for p in scene.furnished.placements)),
        "candidate_positions": opportunities,
        "missing_activities": [name for name, count in opportunities.items() if not count],
        "total_company_ticks": sum(p.metrics.company_ticks for p in simulation.people),
        "totals": {name: dict(counter) for name, counter in totals.items()},
        "inhabitants": inhabitants,
        "traffic": [[x, y, count] for (x, y), count in sorted(simulation.traffic.items())],
        "recent_events": list(simulation.events),
    }
    data["fingerprint"] = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    return data


def run_headless(seed: int, floor: int, population: int, duration: int, output: Path | None = None) -> None:
    started = perf_counter()
    scene = generate_scene(seed, floor)
    simulation = Simulation(scene.environment, make_people(scene.environment, seed, floor, population))
    generation_seconds = perf_counter() - started
    started = perf_counter()
    simulation.advance_to(duration * MOVE_TICKS)
    elapsed = perf_counter() - started
    data = report(scene, simulation)
    data.update(generation_seconds=generation_seconds, simulation_seconds=elapsed)
    total = max(1, simulation.time * population)
    print(f"Household Lab | seed {seed} floor {floor} | {population} inhabitants | {duration:,} movement units")
    print(f"{len(scene.furnished.rooms)} rooms, {len(scene.furnished.placements)} furnishings, "
          f"{len(scene.environment.walkable)} clear cells")
    print("Candidate positions:", data["candidate_positions"], "Missing:", data["missing_activities"])
    modes: Counter[str] = Counter()
    for person in simulation.people:
        modes.update(person.metrics.mode_ticks)
    print("Time allocation (% of person-time):", ", ".join(f"{name} {100*ticks/total:.1f}%" for name, ticks in sorted(modes.items())))
    print("Name           Mean needs (H/F/B/L)    Max needs            Severe %              Company %")
    for person in simulation.people:
        m = person.metrics
        average = [value / max(1, simulation.time) / NEED_SCALE for value in m.need_integrals]
        maxima = [value / NEED_SCALE for value in m.need_maxima]
        severe = [value * 100 / max(1, simulation.time) for value in m.severe_ticks]
        print(f"{person.name:<14} {' '.join(f'{v:.2f}' for v in average):<23} "
              f"{' '.join(f'{v:.2f}' for v in maxima):<20} {' '.join(f'{v:5.1f}' for v in severe):<23} "
              f"{100*m.company_ticks/max(1, simulation.time):6.1f}")
    print(f"Decisions {sum(p.metrics.decisions for p in simulation.people):,}, "
          f"blocked moves {sum(p.metrics.blocked_moves for p in simulation.people):,}, "
          f"failed routes {sum(p.metrics.failed_routes for p in simulation.people):,}")
    print("Selections/completions/abandonments:")
    for activity in Activity:
        name = activity.value
        print(f"  {name:<9} {sum(p.metrics.selections[name] for p in simulation.people):5d} / "
              f"{sum(p.metrics.completions[name] for p in simulation.people):5d} / "
              f"{sum(p.metrics.abandonments[name] for p in simulation.people):5d}")
    print(f"{simulation.actions:,} actor events in {elapsed:.3f}s (generation {generation_seconds:.3f}s)")
    print("Fingerprint:", data["fingerprint"])
    if output is not None:
        output.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        print(f"Wrote {output}")
