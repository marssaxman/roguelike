#!/usr/bin/env python3
"""Observe or measure Household Lab experiments."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from generation_seeds import parse_seed
from maze.create import TOWER_STORIES
from household.report import run_headless
from household.habituation import BASELINE, CONFIGURATIONS
from household.discomfort import ORIGINAL, SCORING, URGENCY
from household.motivation import VARIANTS


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Expected a positive integer.")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headless", action="store_true", help="Run the experiment and report metrics without graphics")
    parser.add_argument("--seed", type=parse_seed, default=42)
    parser.add_argument("--floor", type=int, choices=range(1, TOWER_STORIES + 1), default=8)
    parser.add_argument("--population", type=positive_int, default=6)
    parser.add_argument("--config", choices=CONFIGURATIONS, help="Experiment 2 habituation configuration (default: original baseline)")
    parser.add_argument("--scoring", choices=SCORING, help="Experiment 3 scoring (default: original)")
    parser.add_argument("--variant", choices=VARIANTS, help="Experiment 4 paired motivation variant")
    parser.add_argument("--trace", type=Path, help="Record one person's exact headless timeline as JSON")
    parser.add_argument("--trace-person", default="Edith", help="Name of person to trace")
    parser.add_argument("--duration", type=positive_int, default=10_000, help="Headless duration in ordinary movement units (100 ticks each)")
    parser.add_argument("--json", type=Path, help="Write the headless report as JSON")
    parser.add_argument("--screenshot", type=Path, help="Render and save a viewer frame, then quit")
    parser.add_argument("--at", type=positive_int, default=100, help="Movement units to advance for a screenshot")
    args = parser.parse_args()
    config = CONFIGURATIONS[args.config] if args.config is not None else None
    scoring = SCORING[args.scoring] if args.scoring is not None else None
    variant = VARIANTS[args.variant] if args.variant else None
    if variant is not None:
        config = config or CONFIGURATIONS[variant.habituation]
        scoring = scoring or URGENCY
    if args.trace and not args.headless:
        parser.error("--trace requires --headless")
    try:
        if args.headless:
            run_headless(args.seed, args.floor, args.population, args.duration, args.json, config, scoring, args.trace, args.trace_person, variant)
        else:
            from household.viewer import run_viewer
            run_viewer(args.seed, args.floor, args.population, args.screenshot, args.at, config or BASELINE, scoring or ORIGINAL, variant)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
