"""Headless summaries for the same event simulation used by the viewer."""

from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import gzip
import json
from pathlib import Path
from time import perf_counter

from furnishing import FURNISHING_REVISION
from generation_seeds import GENERATOR_REVISION
from household.decision import MOVE_TICKS, NEED_SCALE, NEEDS
from household.discomfort import ORIGINAL, Scoring
from household.trace import Trace
from household.urgency_metrics import SUBSTANTIAL
from household.environment import Activity, Scene, generate_scene
from household.habituation import ACTIVITIES, BASELINE, HabituationConfig
from household.metrics import SELECTION_COLUMNS
from household.motivation import Variant, NOVELTY_RECOVERY, EXERCISE_RATE
from household.simulation import Simulation, make_people


def report(scene: Scene, simulation: Simulation, *, experiment2: bool = False) -> dict[str, object]:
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
                            "path": person.path, **metrics.report(simulation.time, person.need_names, person.present)})
    opportunities = {activity.value: sum(o.activity == activity for o in scene.environment.opportunities)
                     for activity in ACTIVITIES if activity is not Activity.COMPANY}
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
    if experiment2 or simulation.config.enabled or simulation.diagnostics:
        config = simulation.config
        room_ticks: Counter[int] = Counter()
        for person in simulation.people:
            room_ticks.update(person.metrics.room_ticks)
        total = max(1, simulation.time * len(simulation.people))
        data["experiment2"] = {
            "configuration": config.name, "rise_ticks": config.rise_ticks, "recovery_ticks": config.recovery_ticks,
            "strengths": {a.value: strength for a, strength in zip(ACTIVITIES, config.strengths)},
            "activity_order": [a.value for a in ACTIVITIES], "selection_columns": SELECTION_COLUMNS,
            "initial_people_columns": ("id", "name", "position", "levels_millionths", "growth_per_tick", "weights"),
            "initial_people": simulation.initial_people,
            "initial_population_fingerprint": sha256(json.dumps(simulation.initial_people).encode()).hexdigest(),
            "room_concentration": [[room, round(ticks / total, 8)] for room, ticks in room_ticks.most_common() if room],
            "inhabitants": [{"id": p.id, "name": p.name,
                             "habituation": [round(v, 8) for v in p.habituation.values_at(simulation.time, config)],
                             **p.metrics.variation_report()} for p in simulation.people],
        }
        data["experiment2_fingerprint"] = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    if simulation.diagnostics:
        people = [{"id": p.id, "name": p.name, **p.urgency_metrics.report(simulation.time, p.need_names, p.present)}
                  for p in simulation.people]
        data["experiment3"] = {
            "scoring": simulation.scoring.name,
            "curves": {name: asdict(curve) for name, curve in zip(simulation.people[0].need_names, simulation.scoring.curves)}
                      if simulation.scoring != ORIGINAL else None,
            "substantial_net_relief": SUBSTANTIAL,
            "inhabitants": people,
        }
        data["experiment3_fingerprint"] = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    if simulation.variant is not None:
        reachable = set(scene.environment.room_destinations)
        variant_parameters = asdict(simulation.variant)
        if simulation.variant.curiosity_multiplier == 1.:
            del variant_parameters["curiosity_multiplier"]
        data["experiment4"] = {
            "variant": variant_parameters,
            "need_names": simulation.people[0].need_names,
            "initial_motivations": simulation.initial_motivations,
            "novelty_recovery_ticks": NOVELTY_RECOVERY, "exercise_rate": EXERCISE_RATE,
            "people": [{"id": p.id, "name": p.name, "present": p.present, "last_visits": p.last_visits,
                        **p.spatial.report(simulation.time, reachable)} for p in simulation.people],
        }
        data["experiment4_fingerprint"] = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    return data


def run_headless(seed: int, floor: int, population: int, duration: int, output: Path | None = None,
                 config: HabituationConfig | None = None, scoring: Scoring | None = None,
                 trace_path: Path | None = None, trace_person: str = "Edith", variant: Variant | None = None) -> None:
    started = perf_counter()
    scene = generate_scene(seed, floor)
    people = make_people(scene.environment, seed, floor, population)
    trace = None
    if trace_path is not None:
        matches = [p.id for p in people if p.name.casefold() == trace_person.casefold()]
        if not matches:
            raise ValueError(f"Unknown trace person {trace_person!r}. Choose from {', '.join(p.name for p in people)}.")
        trace = Trace(matches[0])
    simulation = Simulation(scene.environment, people, config or BASELINE, scoring or ORIGINAL,
                            diagnostics=scoring is not None, trace=trace, variant=variant, profile_seed=(seed, floor))
    generation_seconds = perf_counter() - started
    started = perf_counter()
    simulation.advance_to(duration * MOVE_TICKS)
    elapsed = perf_counter() - started
    data = report(scene, simulation, experiment2=config is not None)
    data.update(generation_seconds=generation_seconds, simulation_seconds=elapsed)
    if trace is not None and trace_path is not None:
        content = json.dumps({"seed": seed, "floor": floor, "population": population,
                              **trace.report(simulation)}, separators=(",", ":")) + "\n"
        if trace_path.suffix == ".gz":
            trace_path.write_bytes(gzip.compress(content.encode(), mtime=0))
        else:
            trace_path.write_text(content)
        print(f"Wrote trace {trace_path}")
    total = max(1, simulation.time * population)
    print(f"Household Lab | seed {seed} floor {floor} | {population} inhabitants | {duration:,} movement units")
    if config is not None:
        print(f"Configuration {config.name} | rise {config.rise_ticks} ticks, recovery {config.recovery_ticks} ticks")
    print(f"{len(scene.furnished.rooms)} rooms, {len(scene.furnished.placements)} furnishings, "
          f"{len(scene.environment.walkable)} clear cells")
    print("Candidate positions:", data["candidate_positions"], "Missing:", data["missing_activities"])
    modes: Counter[str] = Counter()
    for person in simulation.people:
        modes.update(person.metrics.mode_ticks)
    print("Time allocation (% of person-time):", ", ".join(f"{name} {100*ticks/total:.1f}%" for name, ticks in sorted(modes.items())))
    if variant is not None:
        print("Name           Active motivations: mean (maximum, severe %) | Company %")
    else:
        print("Name           Mean needs (H/F/B/L)    Max needs            Severe %              Company %")
    for person in simulation.people:
        m = person.metrics
        average = [value / max(1, simulation.time) / NEED_SCALE for value in m.need_integrals]
        maxima = [value / NEED_SCALE for value in m.need_maxima]
        severe = [value * 100 / max(1, simulation.time) for value in m.severe_ticks]
        if variant is not None:
            details = ", ".join(f"{name} {average[i]:.2f} ({maxima[i]:.2f}, {severe[i]:.1f}%)"
                                for i,name in enumerate(person.need_names) if person.present[i])
            print(f"{person.name:<14} {details} | {100*m.company_ticks/max(1, simulation.time):.1f}%")
            continue
        print(f"{person.name:<14} {' '.join(f'{v:.2f}' for v in average):<23} "
              f"{' '.join(f'{v:.2f}' for v in maxima):<20} {' '.join(f'{v:5.1f}' for v in severe):<23} "
              f"{100*m.company_ticks/max(1, simulation.time):6.1f}")
    print(f"Decisions {sum(p.metrics.decisions for p in simulation.people):,}, "
          f"blocked moves {sum(p.metrics.blocked_moves for p in simulation.people):,}, "
          f"failed routes {sum(p.metrics.failed_routes for p in simulation.people):,}")
    print("Selections/completions/abandonments:")
    for activity in (Activity if variant is not None else ACTIVITIES):
        name = activity.value
        print(f"  {name:<9} {sum(p.metrics.selections[name] for p in simulation.people):5d} / "
              f"{sum(p.metrics.completions[name] for p in simulation.people):5d} / "
              f"{sum(p.metrics.abandonments[name] for p in simulation.people):5d}")
    print(f"{simulation.actions:,} actor events in {elapsed:.3f}s (generation {generation_seconds:.3f}s)")
    print("Fingerprint:", data["fingerprint"])
    if config is not None or scoring is not None:
        print("Experiment 2 fingerprint:", data["experiment2_fingerprint"])
    if scoring is not None:
        print(f"Scoring {scoring.name} | Experiment 3 fingerprint: {data['experiment3_fingerprint']}")
    if variant is not None:
        print("Experiment 4 fingerprint:", data["experiment4_fingerprint"])
    if output is not None:
        output.write_text(json.dumps(data, indent=2 if config is None else None, sort_keys=True) + "\n")
        print(f"Wrote {output}")
