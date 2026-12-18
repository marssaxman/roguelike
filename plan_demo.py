#!/usr/bin/env python3
"""Inspect the room graph of a generated castle floor."""

import argparse
from collections import Counter
from math import isfinite, log
from statistics import mean
from textwrap import wrap

import numpy as np
from numpy.typing import NDArray

from maze_demo import to_chars  # Shares the maze demo's terminal tiles and src import path.
from generation_seeds import GenerationSeeds, Stream, choose_seed, parse_seed
from maze.basemap import BaseMap, Position
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from floor_analysis import FloorAnalysis, RoomAnalysis, analyze_floor
from floor_planner import FloorPlan, plan_floor
from furnishing_experiment import (
    AFFINITIES, SYMBOLS, DEFAULT_CONDITIONS, SPATIAL_TARGETS, Condition, Decision, ExperimentFloor, Kind, Layout, MatchedComparison,
    Separation, WeightedSite, compare_conditions, interior_area,
    measure_separations, prepare_floor,
)
from furnishing_observations import measure_arrangements, nearest_matrix, summarize
from room_recipes import RECIPES, eligible_recipes


def _label_tiles(room: RoomAnalysis, reserved: set[Position]) -> tuple[Position, ...]:
    (left, top), (right, bottom) = room.bounds
    count = len(str(room.id))
    free = room.tiles - reserved
    for x, y in sorted(free, key=lambda p: (abs(2 * p[0] - left - right) + abs(2 * p[1] - top - bottom), p)):
        for dx, dy in ((1, 0), (0, 1)):
            positions = tuple((x + dx * offset, y + dy * offset) for offset in range(count))
            if free.issuperset(positions):
                return positions
    return ()


def _print_map(
    base_map: BaseMap, analysis: FloorAnalysis, plan: FloorPlan,
    selected: int | None, exterior_door: Position | None,
) -> None:
    chars = to_chars(base_map, exterior_door)
    marks = {analysis.arrival: "A"}
    if exterior_door is not None:
        marks[exterior_door] = "E"
    if analysis.destination is not None:
        marks[analysis.destination] = "=" if analysis.destination == analysis.arrival else "U"
    route_rooms = {room_id for route in plan.routes for room_id in route.rooms}
    route_edges = {
        frozenset((first, second))
        for route in plan.routes for first, second in zip(route.rooms, route.rooms[1:])
    }
    for room in analysis.rooms.values():
        fill = "*" if room.id == selected else "·" if room.id in route_rooms else "."
        for tile in room.tiles:
            chars[tile] = ord(fill)
        for edge in room.openings:
            if edge.neighbor is not None:
                if frozenset((room.id, edge.neighbor)) in route_edges:
                    chars[edge.position] = ord("●" if edge.kind == "door" else "•")
                else:
                    chars[edge.position] = ord("+" if edge.kind == "door" else ":")
        for digit, position in zip(str(room.id), _label_tiles(room, set(marks))):
            chars[position] = ord(digit)
    for point, mark in marks.items():
        chars[point] = ord(mark)

    xs, ys = (chars != ord(" ")).nonzero()
    left, right = int(xs.min()), int(xs.max())
    top, bottom = int(ys.min()), int(ys.max())
    for y in range(top, bottom + 1):
        line = "".join(chr(int(chars[x, y])) for x in range(left, right + 1))
        print(f"{y:2} {line.rstrip()}")
    print(f"Map starts at x={left}. Numbers are room IDs. A arrival, U up, E outside, = both landings.")
    print("+ door, : passage, ● route door, • route passage, · reserved room, * selected room.")


def _distance(value: int | None) -> str:
    return "—" if value is None else str(value)


def _traffic(room: RoomAnalysis) -> str:
    labels = []
    if room.from_arrival == 0:
        labels.append("arrival")
    if room.from_destination == 0:
        labels.append("goal")
    if room.degree >= 3:
        labels.append("junction")
    if not labels and room.degree == 1 and len(room.openings) == 1:
        labels.append("dead end")
    if room.cuts_journey:
        labels.append("required for journey")
    elif room.cuts_floor:
        labels.append("separates parts of floor")
    return ", ".join(labels) or "—"


def _print_summary(analysis: FloorAnalysis, plan: FloorPlan) -> None:
    print("ID  Size   From arrival  From goal  Openings (+ door, : passage)  Traffic")
    for room in analysis.rooms.values():
        width, height = room.size
        edges = " ".join(
            "outside" if edge.neighbor is None else f"{'+' if edge.kind == 'door' else ':'}{edge.neighbor}"
            for edge in room.openings
        ) or "—"
        print(f"{room.id:>2}  {f'{width}×{height}':<5}  {_distance(room.from_arrival):>12}  "
              f"{_distance(room.from_destination):>9}  {edges:<28}  {_traffic(room)}")
    print()
    print("Room uses")
    for room_id, use in sorted(plan.uses.items()):
        labels = ", ".join(plan.landmarks.get(room_id, ())) or (use.recipe_id or use.function.value).replace("-", " ")
        print(f"{room_id:>2}  {labels} — {use.function.value}, {use.formality.name.lower()}, {use.access.value}")


def _print_room(room: RoomAnalysis, plan: FloorPlan) -> None:
    width, height = room.size
    print(f"Room {room.id} · {width}×{height} · {len(room.tiles)} floor tiles")
    print(f"Bounds {room.bounds[0]} to {room.bounds[1]}. Exterior wall tiles {room.exterior_wall_tiles}.")
    print(f"Room steps from arrival {_distance(room.from_arrival)}, from goal {_distance(room.from_destination)}.")
    print(f"Traffic: {_traffic(room)}. On a shortest route: {'yes' if room.on_shortest_route else 'no'}.")
    print(f"Shared walls without openings: {', '.join(map(str, room.shared_walls_only)) or 'none'}.")
    use = plan.uses.get(room.id)
    if use is None:
        print("Use: awaiting neighborhood assignment.")
    else:
        print(f"Landmarks: {', '.join(plan.landmarks.get(room.id, ())) or 'none'}.")
        print(f"Use: {use.function.value}, {use.formality.name.lower()}, {use.access.value}.")
        print(f"Recipe: {use.recipe_id or 'story role'}.")
        print(f"Reason: {use.reason}.")
        print(f"Reserved routes: {', '.join(route.name for route in plan.routes if room.id in route.rooms) or 'none'}.")
        if use.choices:
            total = sum(choice.weight for choice in use.choices)
            print("Candidate weights at the time of assignment")
            for choice in sorted(use.choices, key=lambda candidate: -candidate.weight):
                selected = choice.recipe_id == use.recipe_id and choice.formality == use.formality
                mark = "*" if selected else " "
                print(f"  {mark} {choice.recipe_id}, {choice.formality.name.lower()}: "
                      f"{choice.weight:.3g} ({choice.weight / total:.1%})")
                factors = sorted(choice.factors, key=lambda factor: -abs(log(factor[1])))
                influences = factors if selected else factors[:2]
                for name, weight in influences:
                    if weight != 1:
                        print(f"      {name} ×{weight:.3g}")
    print(f"Openings ({len(room.openings)})")
    for edge in room.openings:
        target = f"room {edge.neighbor}" if edge.neighbor is not None else "outside"
        print(f"  {edge.side} {edge.kind} at {edge.position} to {target}, approach {edge.approach}")
    print("Candidate wall runs (door approaches and landings reserved)")
    for run in room.wall_runs:
        print(f"  {run.side} {len(run.tiles):>2} tiles, {run.tiles[0]} to {run.tiles[-1]}")
    if not room.wall_runs:
        print("  none")
    print("Recipe candidates (basic space requirements)")
    for recipe_id in eligible_recipes(room):
        recipe = RECIPES[recipe_id]
        first, last = recipe.formality
        rank = first.name.lower() if first == last else f"{first.name.lower()} to {last.name.lower()}"
        print(f"  {recipe_id}: {recipe.function.value}, {rank}, {recipe.access.value}. {recipe.cue}.")


def _experiment_chars(
    base_map: BaseMap, floor: ExperimentFloor, layout: Layout, exterior_door: Position | None,
    show_constraints: bool,
) -> NDArray[np.uint32]:
    chars = to_chars(base_map, exterior_door)
    faces = {item.site.working_face for item in layout.placements}
    lane = set(floor.lane)
    for room in floor.analysis.rooms.values():
        for position in room.tiles:
            mark = "."
            if show_constraints:
                marks = tuple(symbol for symbol, points in (("~", lane), ("o", floor.approaches), ("w", faces))
                              if position in points)
                if marks:
                    mark = marks[0] if len(marks) == 1 else "*"
            chars[position] = ord(mark)
        for edge in room.openings:
            if edge.neighbor is not None:
                chars[edge.position] = ord("+" if edge.kind == "door" else ":")
    for item in layout.placements:
        chars[item.site.position] = ord(SYMBOLS[item.offering.kind])
    chars[floor.analysis.arrival] = ord("A")
    destination = floor.analysis.destination
    if destination is not None:
        chars[destination] = ord("=" if destination == floor.analysis.arrival else "U")
    if exterior_door is not None:
        chars[exterior_door] = ord("E")
    return chars


def _print_constraint_coordinates(floor: ExperimentFloor, pair: MatchedComparison) -> None:
    print()
    print("Reserved lane (both maps)" if len(pair.layouts) == 2 else "Reserved lane (all maps)")
    for line in wrap(", ".join(map(str, floor.lane)), width=96):
        print(f"  {line}")
    print("Opening approaches")
    for line in wrap(", ".join(map(str, sorted(floor.approaches))), width=96):
        print(f"  {line}")
    for name, layout in zip("ABC", pair.layouts):
        print(f"Working faces in map {name}")
        for item in layout.placements:
            print(f"  {item.offering.id:2} {item.offering.kind.value:<9} {item.site.position} uses {item.site.working_face}")


def _print_blind_pair(
    base_map: BaseMap, floor: ExperimentFloor, pair: MatchedComparison, exterior_door: Position | None,
    show_constraints: bool, stacked: bool = False,
) -> None:
    maps = [_experiment_chars(base_map, floor, layout, exterior_door, show_constraints) for layout in pair.layouts]
    xs, ys = (maps[0] != ord(" ")).nonzero()
    left, right = int(xs.min()), int(xs.max())
    top, bottom = int(ys.min()), int(ys.max())
    width = right - left + 1
    if stacked:
        for name, chars in zip("ABC", maps):
            print(f"Map {name}")
            for y in range(top, bottom + 1):
                print(f"{y:2}  " + "".join(chr(int(chars[x, y])) for x in range(left, right + 1)).rstrip())
    else:
        print("    " + "   ".join(f"{f'Map {name}':^{width}}" for name in "ABC"[:len(maps)]))
        for y in range(top, bottom + 1):
            lines = ["".join(chr(int(chars[x, y])) for x in range(left, right + 1)) for chars in maps]
            print(f"{y:2}  " + "   ".join((*lines[:-1], lines[-1].rstrip())))
    print(f"{'Both' if len(maps)==2 else 'All'} maps start at x={left}. A arrival, U up, E outside, = both landings, + door, : passage.")
    print("Furniture: " + ", ".join(f"{symbol} {kind.value}" for kind, symbol in SYMBOLS.items()) + ".")
    print("  ".join(f"Map {name}: {len(layout.placements)}/{len(layout.decisions)} placed"
                    for name, layout in zip("ABC", pair.layouts)))
    if show_constraints:
        print("~ reserved lane, o approach, w working face, * overlapping constraints. Furniture symbols take precedence.")
        _print_constraint_coordinates(floor, pair)


def _print_condition_labels(pair: MatchedComparison) -> None:
    labels = {Condition.ARCHITECTURE: "architectural preferences alone", Condition.AFFINITY: "affinities enabled",
              Condition.SPATIAL: "affinities and spatial preferences enabled"}
    print()
    for name, result in zip("ABC", pair.results):
        print(f"Map {name} — {labels[result.condition]}")


def _print_offerings(pair: MatchedComparison) -> None:
    for name, layout in zip("ABC", pair.layouts):
        print(f"Offerings in map {name}, in placement order")
        for decision in layout.decisions:
            offering = decision.draw.offering
            outcome = (f"room {decision.selected.site.room_id} at {decision.selected.site.position}"
                       if decision.selected else f"skipped — {decision.skip_reason}")
            print(f"  {offering.id:2} {offering.kind.value:<9} {outcome}")
            for opportunity in decision.opportunities:
                mass = opportunity.mass
                before = f"{mass.before:.1%}" if mass.before is not None else "—"
                after = f"{mass.after:.1%}" if mass.after is not None else "—"
                print(f"     toward {opportunity.target_kind.value}: {opportunity.status}, "
                      f"{mass.preferred_sites} preferred sites, mass {before} → {after}")


def _print_site_score(floor: ExperimentFloor, label: str, score: WeightedSite, decision: Decision) -> None:
    site = score.site
    print(f"{label} — room {site.room_id} at {site.position}, working face {site.working_face}")
    for name, points in (("reserved lane", floor.lane), ("opening approaches", floor.approaches)):
        print(f"  Site on {name}: {'yes' if site.position in points else 'no'}. "
              f"Working face on {name}: {'yes' if site.working_face in points else 'no'}.")
    print(f"  Architectural weight {score.architectural_weight:.4g}")
    for name, factor in score.architectural_factors:
        print(f"    {name} ×{factor:.4g}")
    if score.influences:
        for influence in score.influences:
            source = influence.source
            print(f"    {source.offering.kind.value} #{source.offering.id} in room {source.site.room_id} "
                  f"at {source.site.position}: {influence.multiplier:g}^{influence.proximity:g} = {influence.factor:.4g}")
    else:
        print("  Affinity multiplier ×1")
    if score.spatial_influences:
        print(f"  Spatial factors ({'applied' if score.spatial_enabled else 'inactive'})")
        for spatial in score.spatial_influences:
            print(f"    {spatial.source.offering.kind.value} #{spatial.source.offering.id}: "
                  f"{spatial.reason} ×{spatial.multiplier:g}")
    print(f"  Final weight {score.weight:.4g} ({score.weight / decision.total_weight:.2%} of candidates)")


def _print_decision(floor: ExperimentFloor, pair: MatchedComparison, inspection: tuple[int, int]) -> None:
    map_index, offering_id = inspection
    layout = pair.layouts[map_index]
    decision = next(item for item in layout.decisions if item.draw.offering.id == offering_id)
    order = layout.decisions.index(decision)
    print(f"Map {'ABC'[map_index]} — offering #{offering_id} ({decision.draw.offering.kind.value}), draw {order + 1}")
    print(f"Quantile {decision.draw.quantile:.6f}, legal sites {decision.candidate_count}, total weight {decision.total_weight:.4g}")
    def probability(value: float | None) -> str:
        return "—" if value is None else f"{value:.2%}"

    for opportunity in decision.opportunities:
        mass = opportunity.mass
        print(f"Spatial opportunity toward {opportunity.target_kind.value}: {opportunity.status}. "
              f"Previously placed {opportunity.previously_placed}, later {opportunity.offered_later}, "
              f"preferred legal sites {mass.preferred_sites}, possible targets {opportunity.possible_targets}.")
        print(f"  Aggregate probability before {probability(mass.before)}, after {probability(mass.after)}, "
              f"selected target {opportunity.selected_target or 'none'}")
    if decision.spatial_mass is not None:
        mass = decision.spatial_mass
        print(f"Any spatial match: {mass.preferred_sites} legal sites, probability before "
              f"{probability(mass.before)}, after {probability(mass.after)}.")
    if decision.selected is None:
        print(f"Skipped — {decision.skip_reason}")
        return
    earlier = [item.selected.site for item in layout.decisions[:order] if item.selected is not None]
    room_ids = {decision.selected.site.room_id}
    if decision.alternative is not None:
        room_ids.add(decision.alternative.site.room_id)
    for room_id in sorted(room_ids):
        faces = [site.working_face for site in earlier if site.room_id == room_id]
        print(f"Previously required working faces in room {room_id} at the draw: {faces or 'none'}")
    _print_site_score(floor, "Selected site", decision.selected, decision)
    if decision.alternative is not None:
        _print_site_score(floor, "Competing site", decision.alternative, decision)


def _print_separations(floor: ExperimentFloor, pair: MatchedComparison) -> None:
    def describe(item: Separation) -> str:
        distance = f"{item.steps} steps" if item.steps is not None else "—"
        factor = f", applied ×{item.applied_factor:.3g}" if item.applied_factor is not None else ""
        return f"{distance}, {item.relation}{factor}"

    separations = [measure_separations(floor, layout) for layout in pair.layouts]
    print()
    print("Distances between working faces, in cardinal steps")
    print("Explicit means an affinity is declared in either direction. Applied factors are from the actual draw.")
    for group in zip(*separations):
        a = group[0]
        first_name = f"{a.first.kind.value} #{a.first.id}"
        second_name = f"{a.second.kind.value} #{a.second.id}"
        relation = "explicit" if a.declared_affinity else "unweighted"
        print(f"  {first_name} / {second_name} ({relation})")
        print("    " + " · ".join(f"{name} {describe(item)}" for name, item in zip("ABC", group)))


def _print_stats(floor: ExperimentFloor, pair: MatchedComparison) -> None:
    for name, result in zip("ABC", pair.results):
        summary = summarize(floor, result.layout)
        print(f"Map {name} — {sum(summary.placed.values())}/{sum(summary.offered.values())} offerings, "
              f"{summary.occupancy:.2%} achieved occupancy of {summary.area} tiles, "
              f"{summary.blockers / summary.area:.2%} blocking, placement {result.seconds:.3f}s")
        print("  Placed/offered: " + ", ".join(
            f"{kind.value} {summary.placed[kind]}/{summary.offered[kind]}" for kind in Kind
        ))
        for (kind, reason), count in sorted(summary.skips.items()):
            print(f"  Skipped {count} {kind.value} — {reason}")
        distribution = Counter(count for _, count, _ in summary.rooms)
        print("  Rooms by offering count: " + ", ".join(f"{count}: {n}" for count, n in sorted(distribution.items())))
        print("  Room ID occupied/area: " + ", ".join(f"{i} {n}/{area}" for i, n, area in summary.rooms))
        print(f"  Unreachable required cells: {summary.missing_required or 'none'}. "
              f"Isolated free interior cells: {summary.isolated_free}")
        arrangements = measure_arrangements(floor, result.layout)
        for label, (count, total) in arrangements.counts.items():
            percent = f"{count / total:.1%}" if total else "—"
            print(f"  {label}: {count}/{total} ({percent})")
        print(f"  Desk chair IDs: {arrangements.desk_chairs}")
        print(f"  Worktable chair IDs: {arrangements.table_chairs}")
        print(f"  Range to nearest worktable steps: {arrangements.range_steps}")
        for kind, targets in SPATIAL_TARGETS.items():
            for target in targets:
                opportunities = [op for decision in result.layout.decisions if decision.draw.offering.kind is kind
                                 for op in decision.opportunities if op.target_kind is target]
                if not opportunities:
                    continue
                counts = Counter(op.status for op in opportunities)
                available = [op for op in opportunities if op.mass.before is not None and op.mass.before > 0]
                status_summary = ", ".join(f"{status} {count}" for status, count in sorted(counts.items()))
                print(f"  {kind.value} toward {target.value}: {status_summary}")
                if available:
                    before = mean(op.mass.before or 0.0 for op in available)
                    after = mean(op.mass.after or 0.0 for op in available)
                    misses = sum(op.selected_target is None and
                                 ((op.mass.after if result.condition is Condition.SPATIAL else op.mass.before) or 0) >= .5
                                 for op in available)
                    print(f"    Available draws mean probability before {before:.1%}, after {after:.1%}, "
                          f"missed with actual probability ≥50%: {misses}")


def _print_density(floor: ExperimentFloor, pair: MatchedComparison, density: float) -> None:
    area = interior_area(floor)
    count = len(pair.layouts[0].decisions)
    print(f"Target density {density:.1%}, {count} offerings ({count / area:.2%}) on {area} interior cells")
    for name, layout in zip("ABC", pair.layouts):
        summary = summarize(floor, layout)
        print(f"Map {name}: achieved {summary.occupancy:.2%}. Placed/offered: " + ", ".join(
            f"{kind.value} {summary.placed[kind]}/{summary.offered[kind]}" for kind in Kind
        ))
        for (kind, reason), skipped in sorted(summary.skips.items()):
            print(f"  Skipped {skipped} {kind.value} — {reason}")


def _print_matrix(floor: ExperimentFloor, pair: MatchedComparison) -> None:
    kinds = tuple(Kind)
    print("Authored coarse affinities, row toward column (— absent in both directions, r reverse only)")
    print(" " * 12 + "".join(f"{kind.value:>11}" for kind in kinds))
    for source in kinds:
        values = []
        for target in kinds:
            weight = AFFINITIES.get(source, {}).get(target, 1.0)
            reverse = AFFINITIES.get(target, {}).get(source, 1.0)
            values.append(f"×{weight:g}" if weight != 1 else "r" if reverse != 1 else "—")
        print(f"{source.value:12}" + "".join(f"{value:>11}" for value in values))
    if any(result.condition is Condition.SPATIAL for result in pair.results):
        print("Authored spatial directions: " + ", ".join(
            f"{kind.value} toward {target.value}" for kind, targets in SPATIAL_TARGETS.items() for target in targets
        ))
    for name, layout in zip("ABC", pair.layouts):
        matrix = nearest_matrix(floor, layout)
        print(f"Map {name} directional nearest working-face distances")
        print("Mean steps | available/source count | share within 4 steps | same/directly connected rooms")
        print(" " * 12 + "".join(f"{kind.value:>22}" for kind in kinds))
        for source in kinds:
            values = []
            for target in kinds:
                cell = matrix[source, target]
                n = len(cell.distances)
                distance = f"{mean(cell.distances):.1f}" if n else "—"
                near = f"{sum(d <= 4 for d in cell.distances) / n:.0%}" if n else "—"
                values.append(f"{distance}|{n}/{cell.sources}|{near}|{cell.same_room}/{cell.connected_room}")
            print(f"{source.value:12}" + "".join(f"{value:>22}" for value in values))


def _identify(pair: MatchedComparison, identity: tuple[int, Position]) -> None:
    map_index, position = identity
    item = next((item for item in pair.layouts[map_index].placements if item.site.position == position), None)
    if item is None:
        print(f"Map {'ABC'[map_index]} — no offering at {position}")
    else:
        print(f"Map {'ABC'[map_index]} — #{item.offering.id} {item.offering.kind.value} at {position}, "
              f"working face {item.site.working_face}")


def _parse_identity(value: str) -> tuple[int, Position]:
    label, separator, coordinates = value.upper().partition(":")
    try:
        x, y = map(int, coordinates.split(","))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use A:12,23 to identify a furniture site.") from exc
    if label not in ("A", "B", "C") or not separator:
        raise argparse.ArgumentTypeError("Use A:12,23 to identify a furniture site.")
    return "ABC".index(label), (x, y)


def _parse_inspection(value: str) -> tuple[int, int]:
    label, separator, number = value.upper().partition(":")
    if label not in ("A", "B", "C") or not separator or not number.isdecimal():
        raise argparse.ArgumentTypeError("Use A:3 or B:3 to inspect an offering ID.")
    offering_id = int(number)
    if offering_id < 1:
        raise argparse.ArgumentTypeError("Offering IDs are positive.")
    return "ABC".index(label), offering_id


def _parse_conditions(value: str) -> tuple[Condition, ...]:
    try:
        conditions = tuple(Condition(name.strip()) for name in value.split(","))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Choose among architecture, affinity and spatial.") from exc
    if len(conditions) not in (2, 3) or len(set(conditions)) != len(conditions):
        raise argparse.ArgumentTypeError("Choose two or three distinct conditions.")
    return conditions


def _parse_density(value: str) -> float:
    try:
        density = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use a fraction such as 0.10.") from exc
    if not isfinite(density) or not 0 <= density <= 1:
        raise argparse.ArgumentTypeError("Density must be a finite fraction from 0 to 1.")
    return density


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-s", "--seed", type=parse_seed, help="reuse a 32-bit tower seed")
    parser.add_argument("-f", "--floor", type=int, choices=range(1, TOWER_STORIES + 1), default=1)
    parser.add_argument("-r", "--room", type=int, help="inspect one room by its displayed ID")
    parser.add_argument("--experiment", action="store_true", help="compare matched furnishing layouts")
    parser.add_argument("--conditions", type=_parse_conditions, help="comparison conditions, e.g. architecture,affinity")
    parser.add_argument("--reverse-order", action="store_true", help="reverse the furnishing offering order")
    parser.add_argument("--order", choices=("standard", "reverse", "shuffled"), help="choose the offering order")
    parser.add_argument("--density", type=_parse_density, help="target fraction of interior cells, e.g. 0.10")
    parser.add_argument("--show-constraints", action="store_true", help="overlay the reserved lane, approaches and working faces")
    parser.add_argument("--reveal", action="store_true", help="reveal the comparison conditions and offerings")
    parser.add_argument("--inspect", type=_parse_inspection, metavar="A:ID", help="reveal and explain a furniture offering")
    parser.add_argument("--distances", action="store_true", help="reveal and measure distances between working faces")
    parser.add_argument("--stats", action="store_true", help="show blind occupancy, reachability and runtime")
    parser.add_argument("--matrix", action="store_true", help="show blind directional nearest-neighbor summaries")
    parser.add_argument("--identify", type=_parse_identity, metavar="A:X,Y", help="identify a furnishing without revealing the condition")
    parser.add_argument("--stack", action="store_true", help="stack the comparison maps vertically")
    args = parser.parse_args()
    if not args.experiment and (args.reverse_order or args.show_constraints or args.reveal or args.inspect or args.distances
                                or args.conditions or args.stats or args.matrix or args.identify or args.stack
                                or args.order or args.density is not None):
        parser.error("Furnishing comparison options require --experiment.")
    if args.experiment and args.room is not None:
        parser.error("Use --inspect to examine a furnishing decision in experimental mode.")
    if args.reverse_order and args.order not in (None, "reverse"):
        parser.error("--reverse-order conflicts with the specified --order.")
    if args.order == "shuffled" and args.density is None:
        parser.error("Fully shuffled order is available for density inventories.")

    conditions = args.conditions or DEFAULT_CONDITIONS
    for inspection in (args.inspect, args.identify):
        if inspection is not None and inspection[0] >= len(conditions):
            parser.error("That map label is unavailable in this comparison.")

    seeds = GenerationSeeds(choose_seed(args.seed))
    base_tower = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    base_map = base_tower.levels[args.floor - 1]
    exterior_door = base_tower.exterior_door if args.floor == 1 else None
    analysis = analyze_floor(base_map, exterior_door=exterior_door)
    if args.experiment:
        if analysis.destination is None:
            parser.error("The furnishing experiment is available on non-summit floors.")
        floor = prepare_floor(analysis)
        reverse = args.reverse_order or args.order == "reverse"
        shuffled = args.order == "shuffled"
        pair = compare_conditions(floor, seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=args.floor),
                                  reverse=reverse, conditions=conditions,
                                  density=args.density, shuffled=shuffled)
        order = "reversed offering order" if reverse else "fully shuffled offering order" if shuffled else "standard offering order"
        print(f"{seeds.label()} · floor {args.floor} of {TOWER_STORIES} · furnishing experiment · {order}")
        _print_blind_pair(base_map, floor, pair, exterior_door, args.show_constraints, args.stack)
        if args.density is not None:
            _print_density(floor, pair, args.density)
        if args.reveal or args.inspect is not None or args.distances:
            _print_condition_labels(pair)
        if args.reveal:
            _print_offerings(pair)
        if args.inspect is not None:
            if args.inspect[1] > len(pair.layouts[0].decisions):
                parser.error(f"Offering IDs range from 1 to {len(pair.layouts[0].decisions)}.")
            _print_decision(floor, pair, args.inspect)
        if args.distances:
            _print_separations(floor, pair)
        if args.stats:
            _print_stats(floor, pair)
        if args.matrix:
            _print_matrix(floor, pair)
        if args.identify is not None:
            _identify(pair, args.identify)
        return
    plan = plan_floor(analysis, args.floor, seeds.rng(Stream.ROOM_PLANNING, floor=args.floor))
    if args.room is not None and args.room not in analysis.rooms:
        parser.error(f"floor {args.floor} has no room {args.room}")

    print(f"{seeds.label()} · floor {args.floor} of {TOWER_STORIES} · floor plan")
    print(f"Arrival room {analysis.arrival_room} at {analysis.arrival}.")
    goal = f"up stair at {analysis.destination}" if analysis.destination is not None else "far room of the lair"
    print(f"Goal room {analysis.destination_room} ({goal}).")
    print(f"Shortest room route: {' → '.join(map(str, analysis.shortest_route)) or 'unreachable'}.")
    for route in plan.routes:
        print(f"{route.name} ({route.access.value}): {' → '.join(map(str, route.rooms))}.")
    for note in plan.notes:
        print(f"Planning note: {note}")
    print()
    _print_map(base_map, analysis, plan, args.room, exterior_door)
    print()
    if args.room is None:
        _print_summary(analysis, plan)
    else:
        _print_room(analysis.rooms[args.room], plan)


if __name__ == "__main__":
    main()
