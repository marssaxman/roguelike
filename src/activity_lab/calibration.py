"""Allocation-only summary; all condition-specific results belong to the reveal."""

from collections import defaultdict
from dataclasses import asdict
from math import fsum
from statistics import median
from typing import Any

from activity_lab.allocation import Condition, Parameters
from activity_lab.experiment import PARAMETERS, DENSITY, Case, allocate_floor, architecture, intended_metrics


def summarize(rows: list[dict[str, float]]) -> dict[str, dict[str, float]]:
    return {metric: {"mean": fsum(row[metric] for row in rows) / len(rows),
                     "median": median(row[metric] for row in rows),
                     "min": min(row[metric] for row in rows), "max": max(row[metric] for row in rows)}
            for metric in rows[0]}


def calibrate() -> dict[str, Any]:
    cohorts: dict[str, list[dict[str, float]]] = defaultdict(list)
    graphs = {(seed, level): architecture(seed, level).floor.analysis
              for seed in (6, 17, 42, 109) for level in (8, 7, 4, 1)}
    for (seed, level), analysis in graphs.items():
        areas = {i: len(r.tiles) for i, r in sorted(analysis.rooms.items())}
        size = "small" if len(areas) <= 12 else "medium" if len(areas) <= 25 else "large"
        for allocation_seed in range(100, 112):
            for condition in Condition:
                result = allocate_floor(analysis, Case(seed, level, condition, allocation_seed))
                stats = intended_metrics(areas, result)
                cohorts[f"{size}/{condition.value}"].append(stats)
    sensitivity = {}
    variants = (
        ("primary", PARAMETERS, DENSITY),
        ("fine increments", Parameters(q=.125), DENSITY),
        ("coarse increments", Parameters(q=.5), DENSITY),
        ("weaker reinforcement", Parameters(alpha=1.), DENSITY),
        ("stronger reinforcement", Parameters(alpha=4.), DENSITY),
        ("weaker crowding", Parameters(crowding=PARAMETERS.crowding/2), DENSITY),
        ("stronger crowding", Parameters(crowding=PARAMETERS.crowding*2), DENSITY),
        ("lower density", PARAMETERS, .02),
        ("higher density", PARAMETERS, .04),
    )
    for name, params, density in variants:
        rows: dict[str, list[dict[str, float]]] = defaultdict(list)
        for level in (8, 1):
            analysis = graphs[42, level]
            areas = {i: len(r.tiles) for i, r in sorted(analysis.rooms.items())}
            for allocation_seed in range(200, 208):
                for condition in Condition:
                    result = allocate_floor(analysis, Case(42, level, condition, allocation_seed), params, density)
                    rows[f"{level}/{condition.value}"].append(intended_metrics(areas, result))
        sensitivity[name] = {"parameters": asdict(params), "density": density,
                             "statistics": {key: summarize(value) for key, value in rows.items()}}
    return {"primary_parameters": asdict(PARAMETERS), "density": DENSITY,
            "cohort": {"tower_seeds": [6, 17, 42, 109], "floors": [8, 7, 4, 1], "allocation_seeds": list(range(100,112)),
                       "samples": sum(map(len, cohorts.values())),
                       "architecture": [{"seed": seed, "floor": level, "rooms": len(analysis.rooms),
                                         "area": sum(len(r.tiles) for r in analysis.rooms.values())}
                                        for (seed, level), analysis in graphs.items()]},
            "statistics": {key: {"n": len(rows), "metrics": summarize(rows)} for key, rows in cohorts.items()},
            "sensitivity": sensitivity, "sensitivity_samples": len(variants)*2*8*len(Condition)}
