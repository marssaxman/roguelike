"""Choose the landmarks and circulation of a floor before filling its rooms."""

from collections.abc import Mapping
from dataclasses import dataclass
from heapq import heappop, heappush

from numpy.random import Generator

from floor_analysis import FloorAnalysis, RoomAnalysis
from room_layout import KITCHEN_FIXTURES, PANTRY_FIXTURES, wall_layouts
from room_recipes import Access, Formality, Function, RECIPES, RoomRecipe, eligible_recipes


@dataclass(frozen=True)
class RoomUse:
    function: Function
    formality: Formality
    access: Access
    recipe_id: str | None
    reason: str


@dataclass(frozen=True)
class Route:
    name: str
    rooms: tuple[int, ...]
    access: Access


@dataclass(frozen=True)
class FloorPlan:
    # Rooms absent from uses are available for later neighborhood assignment.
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


def _kitchen_neighborhood(
    analysis: FloorAnalysis, reserved: set[int], recipes: Mapping[str, RoomRecipe],
) -> dict[int, str]:
    """Keep the existing ground-floor prototype where its fixtures can fit off the public routes."""
    distances = {
        room.id: room.from_arrival for room in analysis.rooms.values()
        if room.from_arrival is not None and room.id not in reserved
    }
    candidates = sorted(
        (analysis.rooms[room_id] for room_id in distances),
        key=lambda room: (distances[room.id], room.id),
    )
    pantries = {
        room.id: room for room in candidates
        if "pantry" in eligible_recipes(room, recipes=recipes) and wall_layouts(room, PANTRY_FIXTURES)
    }
    for kitchen in candidates:
        if "kitchen" not in eligible_recipes(kitchen, recipes=recipes):
            continue
        neighbors = [
            pantries[edge.neighbor] for edge in kitchen.openings
            if edge.neighbor is not None and edge.neighbor in pantries
            and distances[edge.neighbor] > distances[kitchen.id]
        ]
        if neighbors and wall_layouts(kitchen, KITCHEN_FIXTURES):
            pantry = min(neighbors, key=lambda room: (room.degree, len(room.tiles), room.id))
            return {kitchen.id: "kitchen", pantry.id: "pantry"}
    return {next(iter(pantries)): "pantry"} if pantries else {}


def plan_floor(
    analysis: FloorAnalysis, floor: int, rng: Generator, *, recipes: Mapping[str, RoomRecipe] = RECIPES,
) -> FloorPlan:
    """Assign fixed and sampled landmarks, then reserve their public approaches."""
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

    if ground:
        kitchen = _kitchen_neighborhood(analysis, set(uses), recipes)
        for room_id, recipe_id in kitchen.items():
            uses[room_id] = _use_recipe(
                recipe_id, Formality.HOUSEHOLD, "Near entrance, off public routes, prototype furnishings fit", recipes,
            )
            landmarks[room_id] = (recipe_id,)
        if "kitchen" not in kitchen.values():
            notes.append("No off-route kitchen and pantry pair fits the prototype furnishings.")

    return FloorPlan(uses, landmarks, tuple(routes), tuple(notes))
