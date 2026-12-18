"""Prescribed and variable-size furnishing experiments, using the legacy draw records."""

from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from math import isfinite
from numpy.random import default_rng

from floor_analysis import FloorAnalysis, SIDES
from furnishing_experiment import (
    AFFINITIES, INVENTORY, Condition, Decision, Draw, ExperimentFloor, Kind, Layout, Offering, Placement,
    Site, SpatialInfluence, WeightedSite, architectural_factors, affinity_influences,
    proximity, strongest_spatial, _record_spatial_opportunities, _select, prepare_draws,
    prepare_density_draws, interior_area,
)
from furnishing_geometry import (
    PoseRejections, RectSite, SizedOffering, aligned_ends, area_of, interaction_tiles, legal_rectangular_sites,
    occupied_tiles, size_of, sizes_for, walkable_after,
)
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import Position


@dataclass(frozen=True)
class InventoryPlan:
    draws: tuple[Draw, ...]
    budget: int | None = None
    budget_stop: Offering | None = None

    @property
    def offered_area(self) -> int:
        return sum(area_of(draw.offering) for draw in self.draws)

    @property
    def unused_budget(self) -> int | None:
        return None if self.budget is None else self.budget - self.offered_area


def order_draws(draws: Sequence[Draw], order: str, seeds: GenerationSeeds, floor: int) -> tuple[Draw, ...]:
    if order == "reverse":
        return tuple(reversed(draws))
    if order == "largest":
        return tuple(sorted(draws, key=lambda draw: -area_of(draw.offering)))
    if order == "shuffled":
        rng = seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=floor)
        return tuple(draws[int(i)] for i in rng.permutation(len(draws)))
    if order != "standard":
        raise ValueError(f"Unknown offering order {order}")
    return tuple(draws)


def prescribed_inventory(seeds: GenerationSeeds, floor: int, overrides: Mapping[int, tuple[int, int]],
                         order: str = "standard") -> InventoryPlan:
    draws = prepare_draws(seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=floor))
    unknown = overrides.keys() - {draw.offering.id for draw in draws}
    if unknown:
        raise ValueError(f"Unknown prescribed offering identities: {sorted(unknown)}")
    sized = tuple(replace(draw, offering=SizedOffering(draw.offering.id, draw.offering.kind,
                                                       overrides.get(draw.offering.id, (1, 1)))) for draw in draws)
    return InventoryPlan(order_draws(sized, order, seeds, floor))


def explicit_inventory(seeds: GenerationSeeds, floor: int, offerings: Sequence[Offering],
                       order: str = "standard") -> InventoryPlan:
    # Assign each identity its own deterministic draw, even when comparing inventories
    # with different numbers of tables and the same chair identities.
    draws = tuple(Draw(item, float(default_rng([seeds.seed, floor, int(Stream.FURNISHING_EXPERIMENT), item.id]).random()))
                  for item in offerings)
    return InventoryPlan(order_draws(draws, order, seeds, floor))


def choose_size(seeds: GenerationSeeds, floor: int, offering: Offering) -> SizedOffering:
    sizes = sizes_for(offering.kind)
    if len(sizes) == 1:
        return SizedOffering(offering.id,offering.kind)
    rng = default_rng([int(Stream.FURNISHING_SIZE_EXPERIMENT),seeds.seed,floor,offering.id])
    quantile = float(rng.random())
    return SizedOffering(offering.id,offering.kind,sizes[int(quantile*len(sizes))],quantile)


def variable_inventory(seeds: GenerationSeeds, floor_number: int, floor: ExperimentFloor,
                       density: float | None, order: str = "standard") -> InventoryPlan:
    if density is None:
        draws = prepare_draws(seeds.rng(Stream.FURNISHING_EXPERIMENT,floor=floor_number))
        sized = tuple(replace(draw,offering=choose_size(seeds,floor_number,draw.offering)) for draw in draws)
        return InventoryPlan(order_draws(sized,order,seeds,floor_number))
    if not isfinite(density) or not 0 <= density <= 1:
        raise ValueError("Density must be a finite fraction from 0 to 1.")
    budget = round(interior_area(floor)*density)
    used = 0
    offerings: list[Offering] = []
    rng = seeds.rng(Stream.FURNISHING_EXPERIMENT,floor=floor_number)
    bag = deque((Kind.RANGE,Kind.DESK,*(INVENTORY[2:][int(i)] for i in rng.permutation(len(INVENTORY)-2))))
    stop = None
    while used < budget:
        if not bag:
            bag.extend(INVENTORY[int(i)] for i in rng.permutation(len(INVENTORY)))
        offering = choose_size(seeds,floor_number,Offering(len(offerings)+1,bag.popleft()))
        if used + area_of(offering) > budget:
            stop = offering
            break
        offerings.append(offering)
        used += area_of(offering)
    plan = explicit_inventory(seeds,floor_number,offerings,order)
    return replace(plan,budget=budget,budget_stop=stop)


def unit_density_inventory(seeds: GenerationSeeds, floor_number: int, floor: ExperimentFloor,
                           density: float, order: str) -> InventoryPlan:
    draws = prepare_density_draws(floor,density,seeds.rng(Stream.FURNISHING_EXPERIMENT,floor=floor_number),
                                  reverse=order=="reverse",shuffled=order=="shuffled")
    return InventoryPlan(draws,budget=round(interior_area(floor)*density))


def footprint_perimeter(site: Site) -> frozenset[Position]:
    if isinstance(site, RectSite):
        x,y = site.position
        return frozenset((x+dx,y+dy) for dx,dy in site.pose.perimeter_offsets)
    x,y = site.position
    return frozenset((x+dx,y+dy) for _,dx,dy in SIDES)


def rectangular_architecture(floor: ExperimentFloor, kind: Kind, site: Site) -> tuple[tuple[str, float], ...]:
    if not isinstance(site, RectSite):
        return architectural_factors(floor, kind, site)
    room = floor.analysis.rooms[site.room_id]
    perimeter = footprint_perimeter(site)
    factors = [("base", 1.0)]
    if site.pose.back:
        length = max(len(run.tiles) for run in room.wall_runs
                     if run.side == site.pose.back and site.occupied.issubset(run.tiles))
        factors.append(("wall run length", 1 + .25 * min(4, length - 1)))
    factors.append(("space around footprint", 1 + .25 * (4 * len(perimeter & room.tiles) / len(perimeter) - 1)))
    if kind is Kind.BOOKCASE:
        factors.append(("quiet room", 1 / (1 + .3 * max(0, room.degree - 1))))
        factors.append(("distance from through lane", .7 if perimeter.intersection(floor.lane) else 1.0))
    return tuple(factors)


def footprint_proximity(analysis: FloorAnalysis, first: Site, second: Site) -> float:
    if first.room_id != second.room_id:
        return proximity(analysis, first, second)
    if not isinstance(first, RectSite) and not isinstance(second, RectSite):
        return proximity(analysis, first, second)
    # Cardinal contact of two axis-aligned rectangles, without multiplying by
    # edge length or checking every pair of occupied tiles.
    ax,ay = first.position
    bx,by = second.position
    aw,ah = (first.pose.width, first.pose.height) if isinstance(first, RectSite) else (1,1)
    bw,bh = (second.pose.width, second.pose.height) if isinstance(second, RectSite) else (1,1)
    dx = max(0, bx-ax-aw+1, ax-bx-bw+1)
    dy = max(0, by-ay-ah+1, ay-by-bh+1)
    return 1.0 if dx + dy == 1 else .6


def nearby_steps(starts: Sequence[Position], walkable: frozenset[Position],
                 radius: int = 5) -> dict[Position, int]:
    distances = {point: 0 for point in starts if point in walkable}
    queue = deque(distances)
    while queue:
        x,y = point = queue.popleft()
        if distances[point] >= radius:
            continue
        for _,dx,dy in SIDES:
            neighbor = x+dx,y+dy
            if neighbor in walkable and neighbor not in distances:
                distances[neighbor] = distances[point]+1
                queue.append(neighbor)
    return distances


def rectangular_matches(kind: Kind, site: Site, placed: Sequence[Placement],
                        walkable: frozenset[Position], *, table_edges: bool = True,
                        alignment: bool = False) -> tuple[SpatialInfluence, ...]:
    matches = []
    if kind is Kind.CHAIR:
        for item in placed:
            if item.offering.kind is Kind.DESK and site.position == item.site.working_face:
                matches.append(SpatialInfluence(item, 40.0, "seat at desk working face"))
            elif (table_edges and item.offering.kind is Kind.WORKTABLE and site.room_id == item.site.room_id
                  and site.position in (interaction_tiles(item.site) if isinstance(item.site, RectSite)
                                        else footprint_perimeter(item.site))):
                matches.append(SpatialInfluence(item, 12.0, "usable perimeter seat"))
    elif kind is Kind.WORKTABLE and table_edges:
        ranges = [item for item in placed if item.offering.kind is Kind.RANGE]
        if ranges:
            starts = tuple(site.available) if isinstance(site, RectSite) else (site.working_face,)
            distances = nearby_steps(starts, walkable - occupied_tiles(site))
            for item in ranges:
                steps = distances.get(item.site.working_face)
                if steps is not None:
                    matches.append(SpatialInfluence(item, 8.0 if steps <= 2 else 3.0,
                                                    f"{steps} walking steps from reachable table edge"))
    elif kind is Kind.BOOKCASE and alignment:
        for item in placed:
            if item.offering.kind is Kind.BOOKCASE and aligned_ends(site,item.site):
                matches.append(SpatialInfluence(item,4.0,"compatible end-to-end shelving"))
    return tuple(matches)


def rectangular_score(floor: ExperimentFloor, kind: Kind, site: Site, placed: Sequence[Placement],
                      condition: Condition, matches: Sequence[SpatialInfluence]) -> WeightedSite:
    return WeightedSite(site, rectangular_architecture(floor, kind, site),
                        affinity_influences(floor.analysis, kind, site, placed,
                                            {} if condition is Condition.ARCHITECTURE else AFFINITIES,
                                            site_proximity=footprint_proximity),
                        strongest_spatial(matches), condition is Condition.SPATIAL)


RectObserver = Callable[[Decision, Sequence[WeightedSite], PoseRejections], None]


def generate_rectangular_layout(floor: ExperimentFloor, draws: Sequence[Draw], *,
                                condition: Condition = Condition.SPATIAL,
                                room_id: int | None = None, table_edges: bool = True,
                                alignment: bool = False,
                                observer: RectObserver | None = None) -> Layout:
    placed: list[Placement] = []
    decisions: list[Decision] = []
    targets = {Kind.CHAIR: (Kind.DESK, Kind.WORKTABLE), Kind.WORKTABLE: (Kind.RANGE,)}
    if not table_edges:
        targets = {Kind.CHAIR: (Kind.DESK,)}
    if alignment:
        targets[Kind.BOOKCASE] = (Kind.BOOKCASE,)
    for draw in draws:
        kind = draw.offering.kind
        rejected: PoseRejections | None = {} if observer else None
        sites = legal_rectangular_sites(floor, draw.offering, placed, room_id=room_id, rejected=rejected)
        walkable = walkable_after(floor, placed)
        matches = [rectangular_matches(kind, site, placed, walkable, table_edges=table_edges,
                                       alignment=alignment) for site in sites]
        candidates = [rectangular_score(floor, kind, site, placed, condition, sources)
                      for site,sources in zip(sites,matches)]
        if candidates:
            decision = _select(candidates, draw)
        else:
            w,h = size_of(draw.offering)
            decision = Decision(draw, None, None, 0, 0.0, f"No legal {w}×{h} {kind.value} pose.")
        if kind in targets:
            decision = _record_spatial_opportunities(decision, candidates, matches, decisions, draws, targets)
        if observer:
            observer(decision, candidates, rejected or {})
        decisions.append(decision)
        if decision.selected:
            placed.append(Placement(draw.offering, decision.selected.site))
    return Layout(tuple(placed), tuple(decisions))
