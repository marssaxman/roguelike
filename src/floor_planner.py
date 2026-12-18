"""Choose landmarks, circulation and related room uses for a floor."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from heapq import heappop, heappush
from math import prod, sqrt

from numpy.random import Generator

from floor_analysis import FloorAnalysis, RoomAnalysis
from room_layout import prototype_fits
from room_recipes import Access, Formality, Function, RECIPES, RoomRecipe, eligible_recipes


@dataclass(frozen=True)
class RoomChoice:
    recipe_id: str
    formality: Formality
    factors: tuple[tuple[str, float], ...]

    @property
    def weight(self) -> float:
        return prod((factor for _, factor in self.factors), start=1.0)


@dataclass(frozen=True)
class RoomUse:
    function: Function
    formality: Formality
    access: Access
    recipe_id: str | None
    reason: str
    choices: tuple[RoomChoice, ...] = ()


@dataclass(frozen=True)
class Route:
    name: str
    rooms: tuple[int, ...]
    access: Access


@dataclass(frozen=True)
class FloorPlan:
    uses: dict[int, RoomUse]
    landmarks: dict[int, tuple[str, ...]]
    routes: tuple[Route, ...]
    notes: tuple[str, ...] = ()

    @property
    def public_rooms(self) -> frozenset[int]:
        return frozenset(room_id for route in self.routes if route.access is Access.PUBLIC for room_id in route.rooms)


def _paths_from_arrival(analysis: FloorAnalysis) -> dict[int, tuple[int, ...]]:
    """Prefer short, open approaches with room to circulate. Ties use room IDs."""
    start = analysis.arrival_room
    paths: dict[int, tuple[int, ...]] = {start: (start,)}
    costs = {start: 0}
    pending = [(0, start)]
    while pending:
        cost, room_id = heappop(pending)
        if cost != costs[room_id]:
            continue
        for opening in analysis.rooms[room_id].openings:
            neighbor = opening.neighbor
            if neighbor is None:
                continue
            step = 10 + (2 if opening.kind == "door" else 0)
            if min(analysis.rooms[neighbor].size) < 3:
                step += 2
            new_cost = cost + step
            if neighbor not in costs or new_cost < costs[neighbor]:
                costs[neighbor] = new_cost
                paths[neighbor] = (*paths[room_id], neighbor)
                heappush(pending, (new_cost, neighbor))
    return paths


def _use_recipe(
    recipe_id: str, rank: Formality, reason: str, recipes: Mapping[str, RoomRecipe],
) -> RoomUse:
    recipe = recipes[recipe_id]
    rank = max(recipe.formality[0], min(recipe.formality[1], rank))
    return RoomUse(recipe.function, rank, recipe.access, recipe_id, reason)


def _gathering_space(room: RoomAnalysis) -> bool:
    short, long = sorted(room.size)
    return short >= 5 and long >= 7 and len(room.tiles) >= 35


def _choose_center(
    candidates: list[tuple[int, str, float, str]], rng: Generator,
) -> tuple[int, str, str]:
    weights = [candidate[2] for candidate in candidates]
    total = sum(weights)
    index = int(rng.choice(len(candidates), p=[weight / total for weight in weights]))
    room_id, recipe_id, weight, factors = candidates[index]
    return room_id, recipe_id, f"{factors}; weight {weight:.2f} among {len(candidates)} candidates"


def _summit(analysis: FloorAnalysis) -> FloorPlan:
    if len(analysis.rooms) != 3 or len(analysis.shortest_route) != 3:
        raise ValueError("The summit must have a three-room approach to the treasure.")
    arrival, ritual, treasure = analysis.shortest_route
    uses = {
        arrival: RoomUse(Function.CIRCULATION, Formality.ROYAL, Access.RESTRICTED, None, "Fixed lair antechamber"),
        ritual: RoomUse(Function.MAGIC, Formality.ROYAL, Access.RESTRICTED, None, "Fixed central ritual chamber"),
        treasure: RoomUse(Function.STORAGE, Formality.ROYAL, Access.RESTRICTED, None, "Fixed terminal amulet room"),
    }
    entrance = "entrance" if any(edge.neighbor is None for edge in analysis.rooms[arrival].openings) else "down stair"
    landmarks = {
        arrival: (entrance, "antechamber"),
        ritual: ("ritual chamber",),
        treasure: ("treasure room",),
    }
    return FloorPlan(uses, landmarks, (Route("Amulet approach", analysis.shortest_route, Access.RESTRICTED),))


def _affinity(recipe_id: str, other_id: str | None, recipes: Mapping[str, RoomRecipe]) -> float:
    """Use the candidate's preference, or the neighbor's preference when unspecified."""
    if other_id is None:
        return 1.0
    return recipes[recipe_id].affinities.get(other_id, recipes[other_id].affinities.get(recipe_id, 1.0))


def _shape_and_traffic(room: RoomAnalysis, recipe: RoomRecipe) -> tuple[float, float]:
    junction = max(0, room.degree - 2)
    if recipe.function is Function.CIRCULATION:
        short, long = sorted(room.size)
        shape = 1 + 0.25 * (long / short - 1)
    else:
        # Prefer enough working space for the suggested furnishings, especially
        # in small rooms, and give larger recipes more weight in spacious rooms.
        proportion = recipe.minimum_tiles / len(room.tiles)
        shape = min(1, 1 / (2 * proportion)) * (0.5 + sqrt(proportion))

    if recipe.access is Access.PUBLIC:
        traffic = 1.0
        if recipe.function is Function.CIRCULATION:
            traffic = (1 + 0.6 * junction) * (1.3 if room.cuts_floor else 1)
    elif recipe.access in (Access.PRIVATE, Access.RESTRICTED):
        traffic = 0.5**max(0, room.degree - 1) * (0.5 if room.cuts_floor else 1)
    else:
        traffic = 0.8**junction * (0.8 if room.cuts_floor else 1)
    return shape, traffic


def _neighbor_factors(
    room: RoomAnalysis, recipe_id: str, rank: Formality, uses: Mapping[int, RoomUse],
    recipes: Mapping[str, RoomRecipe],
) -> list[tuple[str, float]]:
    factors = []
    recipe = recipes[recipe_id]
    for edge in room.openings:
        if edge.neighbor is None or edge.neighbor not in uses:
            continue
        other = uses[edge.neighbor]
        affinity = _affinity(recipe_id, other.recipe_id, recipes)
        label = f"{edge.kind} to {edge.neighbor} ({other.recipe_id or other.function.value})"
        gap = abs(rank - other.formality)
        factors.append((f"affinity, {label}", affinity))
        factors.append((f"formality, {label}", (0.7 if edge.kind == "passage" else 0.9)**gap))
        if {recipe.access, other.access} == {Access.STAFF, Access.PUBLIC}:
            if edge.kind == "door" and affinity > 1:
                factors.append((f"serving entrance, {label}", 1.5))
            elif edge.kind == "passage":
                factors.append((f"access transition, {label}", 0.75))

    for neighbor_id in room.shared_walls_only:
        if neighbor_id in uses:
            other = uses[neighbor_id]
            # A shared wall suggests proximity without offering a direct route.
            affinity = _affinity(recipe_id, other.recipe_id, recipes)**0.25
            factors.append((f"shared wall with {neighbor_id} ({other.recipe_id or other.function.value})", affinity))
    return factors


def _choices(
    room: RoomAnalysis, candidates: tuple[str, ...], preferred_rank: Formality,
    uses: Mapping[int, RoomUse], pending: Mapping[int, tuple[str, ...]],
    counts: Counter[str], recipes: Mapping[str, RoomRecipe],
) -> tuple[RoomChoice, ...]:
    choices = []
    for recipe_id in candidates:
        recipe = recipes[recipe_id]
        shape, traffic = _shape_and_traffic(room, recipe)
        ranks = tuple(rank for rank in Formality if recipe.formality[0] <= rank <= recipe.formality[1])
        repeats = sum(
            uses[edge.neighbor].recipe_id == recipe_id
            for edge in room.openings if edge.neighbor is not None and edge.neighbor in uses
        )
        variety = 1.0
        if recipe.function is not Function.CIRCULATION:
            variety = 0.55**repeats / (1 + 0.12 * counts[recipe_id])
        # Give a small preference to sites where a related recipe could still
        # fit in an adjoining unassigned room.
        potential = max(
            (_affinity(recipe_id, other_id, recipes)
             for edge in room.openings if edge.neighbor is not None
             for other_id in pending.get(edge.neighbor, ())),
            default=1.0,
        )
        for rank in ranks:
            factors = [
                ("base frequency per rank", recipe.weight / len(ranks)),
                ("floor formality", 0.6**abs(rank - preferred_rank)),
                ("shape and available space", shape),
                ("traffic", traffic),
                ("variety", variety),
                ("potential connected neighbor", max(1.0, potential)**0.25),
            ]
            factors.extend(_neighbor_factors(room, recipe_id, rank, uses, recipes))
            choices.append(RoomChoice(recipe_id, rank, tuple(factors)))
    return tuple(choices)


def _grow_neighborhoods(
    analysis: FloorAnalysis, preferred_rank: Formality, uses: dict[int, RoomUse], notes: list[str],
    rng: Generator, recipes: Mapping[str, RoomRecipe],
) -> None:
    """Fill the connected frontier, considering the most constrained rooms first."""
    eligible = {
        room_id: eligible_recipes(room, recipes=recipes)
        for room_id, room in analysis.rooms.items() if room_id not in uses
    }
    pending = {
        room_id: tuple(recipe_id for recipe_id in candidates if prototype_fits(analysis.rooms[room_id], recipe_id))
        for room_id, candidates in eligible.items()
    }
    counts = Counter(use.recipe_id for use in uses.values() if use.recipe_id is not None)

    def priority(room_id: int) -> tuple[bool, int, int, int]:
        linked = sum(edge.neighbor in uses for edge in analysis.rooms[room_id].openings)
        return linked == 0, len(pending[room_id]), -linked, room_id

    while pending:
        room_id = min(pending, key=priority)
        candidates = pending.pop(room_id)
        room = analysis.rooms[room_id]
        choices = _choices(room, candidates, preferred_rank, uses, pending, counts, recipes)
        weights = [choice.weight for choice in choices]
        total = sum(weights)
        chosen = choices[int(rng.choice(len(choices), p=[weight / total for weight in weights]))]
        recipe = recipes[chosen.recipe_id]
        reason = f"Weighted draw among {len(choices)} recipe and rank choices ({chosen.weight / total:.1%})"
        rejected = sorted(set(eligible[room_id]) - set(candidates))
        fallback = candidates == ("hall",)
        if fallback:
            reason = "Hall fallback: no other recipe meets the space requirements"
        if rejected:
            reason += f". Prototype fixtures do not fit for {', '.join(rejected)}"
        if fallback:
            notes.append(f"Room {room_id}: {reason}.")
        uses[room_id] = RoomUse(
            recipe.function, chosen.formality, recipe.access, chosen.recipe_id, reason, choices,
        )
        counts[chosen.recipe_id] += 1


def plan_floor(
    analysis: FloorAnalysis, floor: int, rng: Generator, *, recipes: Mapping[str, RoomRecipe] = RECIPES,
) -> FloorPlan:
    """Assign landmarks, reserve their public approaches and grow neighboring uses."""
    # The generator supplies the three-room story geometry when there is no up stair.
    if analysis.destination is None:
        return _summit(analysis)

    arrival, destination = analysis.arrival_room, analysis.destination_room
    paths = _paths_from_arrival(analysis)
    ground = any(edge.neighbor is None for edge in analysis.rooms[arrival].openings)
    rank = Formality.HOUSEHOLD if floor <= 4 else Formality.DISTINGUISHED
    uses: dict[int, RoomUse] = {}
    landmarks: dict[int, tuple[str, ...]] = {}
    routes = [Route("Stair approach", paths[destination], Access.PUBLIC)]
    notes = []
    centers = set()

    landmarks[arrival] = ("entrance",) if ground else ("down stair",)
    landmarks[destination] = (*landmarks.get(destination, ()), "up stair")

    if ground:
        entrance = analysis.rooms[arrival]
        reception_reason = "The exterior door enters a spacious receiving room"
        if _gathering_space(entrance):
            reception = arrival
        else:
            landmarks[arrival] += ("vestibule",)
            uses[arrival] = _use_recipe("hall", Formality.DISTINGUISHED, "Formal entrance vestibule", recipes)
            candidates = []
            for room_id, room in sorted(analysis.rooms.items()):
                distance = room.from_arrival
                if distance is None or not 1 <= distance <= 3 or not _gathering_space(room):
                    continue
                area = len(room.tiles)
                weight = area * (1 + room.degree) / distance**2
                candidates.append((room_id, "hall", weight, f"area {area}, openings {room.degree}, entrance distance {distance}"))
            reception = None
            if candidates:
                reception, _, reception_reason = _choose_center(candidates, rng)
            if reception is None:
                notes.append("No spacious reception room within three steps of the entrance; use the vestibule.")
        if reception is not None:
            landmarks[reception] = (*landmarks.get(reception, ()), "reception hall")
            uses[reception] = _use_recipe(
                "hall", Formality.DISTINGUISHED, reception_reason, recipes,
            )
            routes.insert(0, Route("Reception approach", paths[reception], Access.PUBLIC))
            centers.add(reception)

    # Room count controls how many activity centers the floor can support.
    center_target = 1 + len(analysis.rooms) // 16
    banquet_preference = 0.5 if floor <= 4 else 2.0
    while len(centers) < center_target:
        options = []
        for room_id, room in sorted(analysis.rooms.items()):
            if room_id in centers or room_id in uses or room_id not in paths or not _gathering_space(room):
                continue
            area = len(room.tiles)
            traffic = 1 + room.degree
            # Prefer distributing centers across the floor on different branches of the approach tree.
            spacing = 1 + min(
                (len(set(paths[room_id]) ^ set(paths[center])) for center in centers), default=0,
            )
            for recipe_id in eligible_recipes(room, recipes=recipes, access=Access.PUBLIC):
                if recipe_id not in ("hall", "banquet-hall"):
                    continue
                theme = banquet_preference if recipe_id == "banquet-hall" else 1.0
                repeats = sum(use.recipe_id == recipe_id for use in uses.values()) if recipe_id != "hall" else 0
                variety = 1 / (1 + 3 * repeats)
                weight = recipes[recipe_id].weight * area * traffic * spacing * theme * variety
                factors = (f"area {area}, openings {room.degree}, center spacing {spacing}, "
                           f"floor theme {theme:g}, variety {variety:g}")
                options.append((room_id, recipe_id, weight, factors))
        if not options:
            notes.append(f"Fitted {len(centers)} of {center_target} gathering centers in the available rooms.")
            break
        room_id, recipe_id, reason = _choose_center(options, rng)
        uses[room_id] = _use_recipe(recipe_id, rank, reason, recipes)
        label = "banquet hall" if recipe_id == "banquet-hall" else "gathering hall"
        landmarks[room_id] = (*landmarks.get(room_id, ()), label)
        routes.append(Route(f"{label.capitalize()} approach", paths[room_id], Access.PUBLIC))
        centers.add(room_id)

    # Mark a compatible use for every room visitors must pass through.
    for route in routes:
        route_rank = Formality.DISTINGUISHED if route.name == "Reception approach" else rank
        for room_id in route.rooms:
            if room_id not in uses:
                uses[room_id] = _use_recipe("hall", route_rank, f"Reserved for {route.name.lower()}", recipes)

    _grow_neighborhoods(analysis, rank, uses, notes, rng, recipes)

    return FloorPlan(uses, landmarks, tuple(routes), tuple(notes))
