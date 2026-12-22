"""Plot an optional Household Lab trace or the Experiment 3 scoring curves."""
import argparse
import gzip
import json
from math import exp
from pathlib import Path
import sys
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from household.discomfort import Curve, Scoring, SCORING, ORIGINAL, UNIFORM, URGENCY
from household.decision import NEEDS, MOVE_TICKS, IDLE_UTILITY
from household.habituation import ACTIVITIES

NEED_COLORS = ("#c83d3d", "#335db5", "#ce8200", "#178574")
MODE_COLORS = {"Idle": "#d6d9df", "Travel": "#606d80", "Eat": "#c83d3d",
               "Rest": "#73a5df", "Sleep": "#335db5", "Read": "#ce8200", "Company": "#178574", "Walk": "#a15dc0"}
EXTRA_COLORS = ("#ce8200", "#936229", "#a15dc0")


def curves(output: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.3), layout="constrained")
    x = np.linspace(0, 1, 201)
    for i, (name, color) in enumerate(zip(NEEDS, NEED_COLORS)):
        curve = URGENCY.curves[i]
        axes[0].plot(x, [curve.value(n) for n in x], color=color, label=name)
        axes[1].plot(x, [curve.marginal(n) for n in x], color=color)
        axes[2].plot(x, [URGENCY.benefit(i, n, 1., .25) for n in x], color=color)
    axes[0].plot(x, x*x, "k--", label="Uniform")
    axes[1].plot(x, 2*x, "k--")
    axes[2].plot(x, [UNIFORM.benefit(0, n, 1., .25) for n in x], "k--")
    axes[2].plot(x, [ORIGINAL.benefit(0, n, 1., .25) for n in x], color="#737373", linestyle=":", label="Original")
    axes[2].axhline(IDLE_UTILITY, color="#737373", linewidth=.8, linestyle="-.", label="Idle utility")
    for ax, title, ylabel in zip(axes, ("Total discomfort", "Marginal urgency", "Relief of .25"),
                                 ("D(n)", "dD/dn", "Anticipated benefit (weight 1)")):
        ax.set(title=title, xlabel="Need magnitude", ylabel=ylabel, xlim=(0, 1), ylim=(0, None))
        ax.grid(alpha=.2)
    axes[0].legend(fontsize=8)
    axes[2].legend(fontsize=8)
    fig.suptitle("Household Lab · Experiment 3 scoring curves")
    fig.savefig(output, dpi=150)
    plt.close(fig)


def load_trace(path: Path) -> dict[str, Any]:
    if path.suffix == ".gz":
        with gzip.open(path, "rt") as stream:
            data: dict[str, Any] = json.load(stream)
            return data
    data = json.loads(path.read_text())
    return data


def runs(segments: list[list[Any]], start: float, end: float, index: int) -> list[tuple[float, float, Any]]:
    """Merge adjacent equal-valued spans, clipped to the requested window."""
    result: list[tuple[float, float, Any]] = []
    for row in segments:
        a, b = max(start, row[0] / MOVE_TICKS), min(end, row[1] / MOVE_TICKS)
        if b <= a:
            continue
        label = row[index]
        if result and result[-1][2] == label and result[-1][1] == a:
            result[-1] = (result[-1][0], b, label)
        else:
            result.append((a, b, label))
    return result


def timeline(data: dict[str, Any], start: float, end: float, output: Path) -> None:
    if not 0 <= start < end <= data["ticks"] / MOVE_TICKS:
        raise ValueError("Choose an interval within the recorded horizon.")
    recorded_curves = data.get("scoring_curves")
    model = Scoring(data["scoring"], tuple(Curve(**curve) for curve in recorded_curves)) if recorded_curves else SCORING[data["scoring"]]
    segments = [s for s in data["segments"] if s[1] > start * MOVE_TICKS and s[0] < end * MOVE_TICKS]
    hab_enabled = data["habituation"] != "baseline"
    ratios = [2, 2, .8, 1.6, 1.5, .8] if hab_enabled else [2, 2, .8, 1.5, .8]
    fig, axes = plt.subplots(len(ratios), 1, figsize=(15, 10 if hab_enabled else 8.5), sharex=True,
                             gridspec_kw={"height_ratios": ratios}, layout="constrained")
    need_ax, pressure_ax, mode_ax = axes[:3]
    hab_ax = axes[3] if hab_enabled else None
    score_ax, room_ax = axes[-2:]
    times, needs, habituation = [], [], []
    scale = data["need_scale"]
    for a, b, levels, rates, _, hab, mode, _, _, _ in segments:
        # Include exact clipping and saturation points, and sample nonlinear
        # pressure/habituation within each actual constant-rate segment.
        lo, hi = max(a, start * MOVE_TICKS), min(b, end * MOVE_TICKS)
        ticks = set(np.linspace(lo, hi, 3))
        for level, rate in zip(levels, rates):
            if rate:
                bound = scale if rate > 0 else 0
                hit = a + (bound - level) / rate
                if lo < hit < hi:
                    ticks.add(hit)
        for tick in sorted(ticks):
            dt = tick - a
            times.append(tick / MOVE_TICKS)
            needs.append(tuple(max(0., min(1., (n + rate * dt) / scale)) for n, rate in zip(levels, rates)))
            habituation.append(tuple(1 - (1 - h) * exp(-dt / data["rise_ticks"])
                                     if activity.value == mode else h * exp(-dt / data["recovery_ticks"])
                                     for h, activity in zip(hab, ACTIVITIES)))
    pressures = np.array([model.pressures(n, tuple(data["weights"])) for n in needs])
    names = data.get("need_names", NEEDS)
    present = data.get("present", (True,)*len(names))
    for i, (name, color) in enumerate(zip(names, (*NEED_COLORS, *EXTRA_COLORS))):
        if not present[i]:
            continue
        need_ax.plot(times, np.array(needs)[:, i], color=color, label=name, linewidth=1.2)
        pressure_ax.plot(times, pressures[:, i], color=color, linewidth=1.2)
    need_ax.set(ylabel="Need magnitude", ylim=(-.025, 1.025))
    need_ax.axhline(.8, color="#888888", linestyle="--", linewidth=.8)
    need_ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.01), ncol=min(6,sum(present)), fontsize=9)
    pressure_ax.set(ylabel="Weighted need\n(original)" if model.name == "original" else "Weighted marginal\nurgency (w·dD/dn)", ylim=(0, None))
    if hab_ax is not None:
        for i, activity in enumerate(ACTIVITIES):
            hab_ax.plot(times, np.array(habituation)[:, i], color=MODE_COLORS[activity.value],
                        label=activity.value, linewidth=1.2)
        hab_ax.set(ylabel="Habituation", ylim=(-.025, 1.025))
        hab_ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.01), ncol=5, fontsize=8)
    mode_colors = {name: color for name, color in MODE_COLORS.items() if name != "Walk" or "variant" in data}
    mode_runs = runs(segments, start, end, 6)
    travel_runs = runs([s for s in segments if s[6] == "Travel"], start, end, 7)
    for mode, color in mode_colors.items():
        mode_ax.broken_barh([(a, b-a) for a, b, label in mode_runs if label == mode],
                            (1, .8), facecolors=color, linewidth=0)
        mode_ax.broken_barh([(a, b-a) for a, b, label in travel_runs if label == mode],
                            (0, .8), facecolors=color, linewidth=0)
    mode_ax.set(yticks=[.4, 1.4], yticklabels=["Travel goal", "Activity"], ylim=(0, 1.8))
    mode_ax.legend(handles=[Patch(color=c, label=m) for m, c in mode_colors.items()],
                   loc="lower center", bbox_to_anchor=(.5, 1.01), ncol=len(mode_colors), fontsize=8)
    decisions = [d for d in data["decisions"] if start <= d["tick"] / MOVE_TICKS <= end]
    chosen_times = [d["tick"] / MOVE_TICKS for d in decisions]
    chosen = [d["alternatives"][0] for d in decisions]
    runner_times = [d["tick"] / MOVE_TICKS for d in decisions if len(d["alternatives"]) > 1]
    runner_scores = [d["alternatives"][1]["utility"] for d in decisions if len(d["alternatives"]) > 1]
    top_scores = [d["alternatives"][0]["utility"] for d in decisions if len(d["alternatives"]) > 1]
    score_ax.vlines(runner_times, runner_scores, top_scores, color="#aeb7c4", linewidth=.6)
    score_ax.scatter(runner_times, runner_scores, color="#727b8a", s=7)
    score_ax.scatter(chosen_times, [c["utility"] for c in chosen], c=[MODE_COLORS[c["activity"]] for c in chosen],
                     edgecolors="#333333", linewidths=.3, s=15)
    score_ax.axhline(IDLE_UTILITY, linestyle="--", color="#888888", linewidth=.8)
    score_ax.set(ylabel="Decision utility")
    score_ax.legend(handles=[Line2D([], [], marker="o", linestyle="", color="#333333", label="Selected (activity color)"),
                             Line2D([], [], marker="o", linestyle="", color="#727b8a", label="Runner-up"),
                             Line2D([], [], linestyle="--", color="#888888", label="Idle utility")],
                    loc="lower center", bbox_to_anchor=(.5, 1.01), fontsize=8, ncol=3)
    for tick, message, *_ in data["events"]:
        t = tick / MOVE_TICKS
        if start <= t <= end and message.startswith("abandoned"):
            mode_ax.axvline(t, color="#151515", linestyle=":", linewidth=1)
    room_runs = runs(segments, start, end, 8)
    room_ax.hlines([r for a, b, r in room_runs], [a for a, b, r in room_runs],
                   [b for a, b, r in room_runs], color="#45566c", linewidth=1.7)
    room_ax.set(ylabel="Room ID", xlabel="Simulation time (movement units)", xlim=(start, end))
    for ax in axes:
        ax.grid(axis="x", alpha=.18)
        ax.spines[["top", "right"]].set_visible(False)
    variant = f"{data['variant']} · " if "variant" in data else ""
    fig.suptitle(f"{data['person']} · seed {data['seed']}, floor {data['floor']} · {variant}"
                 f"{data['scoring']} / {data['habituation']} · {start:g}–{end:g} movement units")
    fig.savefig(output, dpi=145)
    plt.close(fig)


def print_decisions(data: dict[str, Any], start: float, end: float) -> None:
    """Print actual ranked decisions and actual start/completion/abandon events."""
    if "need_names" in data:
        print("Benefit order: " + " / ".join(data["need_names"]))
    records = [(d["tick"], "decision", d) for d in data["decisions"]]
    records.extend((event[0], "event", event) for event in data["events"])
    def ordering(record: tuple[int, str, Any]) -> tuple[int, int]:
        tick, kind, item = record
        # One event per actor at a tick: completion, choice, then start or abandon.
        order = 1 if kind == "decision" else 0 if item[1].startswith("finished") else 2
        return tick, order

    for tick, kind, record in sorted(records, key=ordering):
        if not start <= tick / MOVE_TICKS <= end:
            continue
        if kind == "event":
            print(f"{tick/MOVE_TICKS:8.2f}  {record[1]} @ {record[2]}  needs={record[3]}")
            continue
        print(f"{tick/MOVE_TICKS:8.2f}  Decision in room {record['room']}  needs={record['needs']}")
        for i, candidate in enumerate(record["alternatives"]):
            benefit_label = "benefits" if "need_names" in data else "H/F/B/L"
            details = " / ".join(f"{v:.3f}" for v in candidate["benefits"])
            print(f"  {'*' if i == 0 else ' '} {candidate['activity']:8} {candidate['target'] or '':24} "
                  f"room {str(candidate['destination_room']):>3}  U={candidate['utility']:+.3f} "
                  f"travel={candidate['travel_cost']:.3f}  effect={candidate['effectiveness']:.3f}  {benefit_label}={details}"
                  + (f"  exercise={candidate['exercise_benefit']:.3f}  curiosity={candidate['curiosity_benefit']:.3f}"
                     if "exercise_benefit" in candidate else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--trace", type=Path)
    source.add_argument("--curves", action="store_true")
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--end", type=float)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--decisions", action="store_true", help="Also print time-window decision and activity records")
    args = parser.parse_args()
    if args.curves:
        curves(args.output)
    else:
        data = load_trace(args.trace)
        end = args.end if args.end is not None else data["ticks"] / MOVE_TICKS
        timeline(data, args.start, end, args.output)
        if args.decisions:
            print_decisions(data, args.start, end)


if __name__ == "__main__":
    main()
