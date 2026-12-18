#!/usr/bin/env python3
"""Inspect the room graph of a generated castle floor."""

import argparse
from math import log

from maze_demo import to_chars  # Shares the maze demo's terminal tiles and src import path.
from generation_seeds import GenerationSeeds, Stream, choose_seed, parse_seed
from maze.basemap import BaseMap, Position
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower
from floor_analysis import FloorAnalysis, RoomAnalysis, analyze_floor
from floor_planner import FloorPlan, plan_floor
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-s", "--seed", type=parse_seed, help="reuse a 32-bit tower seed")
    parser.add_argument("-f", "--floor", type=int, choices=range(1, TOWER_STORIES + 1), default=1)
    parser.add_argument("-r", "--room", type=int, help="inspect one room by its displayed ID")
    args = parser.parse_args()

    seeds = GenerationSeeds(choose_seed(args.seed))
    base_tower = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
    base_map = base_tower.levels[args.floor - 1]
    exterior_door = base_tower.exterior_door if args.floor == 1 else None
    analysis = analyze_floor(base_map, exterior_door=exterior_door)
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
