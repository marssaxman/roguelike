"""Spatial affinities, pose scoring and geometry-sensitive placement lotteries."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from statistics import mean

from floor_analysis import FloorAnalysis, SIDES
from furnishing.model import (
    Decision, Draw, FurnishingFloor, Kind, Layout, Offering, Placement, Site, SizeChoice,
    SpatialInfluence, WeightedSite, Influence, WALL_KINDS, SpaceFactors,
)
from furnishing.geometry import (
    BedPose, DIRECTIONS, PoseRejections, RectSite, RoomAccess, SizedOffering, aligned_ends, interaction_tiles,
    legal_rectangular_sites, nearby_steps, occupied_tiles, size_of, sizes_for, walkable_after,
)
from furnishing.space import RoomSpace
from furnishing.connectivity import RoomBits
from maze.basemap import Position

AFFINITIES: Mapping[Kind, Mapping[Kind, float]] = {
    Kind.RANGE: {Kind.WORKTABLE: 4.0},
    Kind.WORKTABLE: {Kind.RANGE: 6.0},
    Kind.CUPBOARD: {Kind.WORKTABLE: 6.0, Kind.RANGE: 3.0},
    Kind.BOOKCASE: {Kind.DESK: 4.0, Kind.BOOKCASE: 1.5, Kind.RANGE: 0.2},
    Kind.DESK: {Kind.BOOKCASE: 4.0, Kind.RANGE: 0.2},
    Kind.CHAIR: {Kind.DESK: 6.0, Kind.WORKTABLE: 6.0},
    Kind.BEDSIDE_STAND: {Kind.BED: 3.0},
    Kind.BED: {Kind.BEDSIDE_STAND: 2.0},
}


def architectural_factors(floor: FurnishingFloor, kind: Kind, site: Site) -> tuple[tuple[str, float], ...]:
    """Positive preferences using measured geometry, independent of furniture kinds."""
    room = floor.analysis.rooms[site.room_id]
    x, y = site.position
    neighbors = {(x + dx, y + dy) for _, dx, dy in SIDES}
    factors = [("base", 1.0)]
    if kind in WALL_KINDS:
        length = max(len(run.tiles) for run in room.wall_runs if site.position in run.tiles)
        factors.append(("wall run length", 1 + 0.25 * min(4, length - 1)))
    if kind is not Kind.CHAIR:
        factors.append(("space around site", 1 + 0.25 * (len(neighbors & room.tiles) - 1)))
    if kind in (Kind.BOOKCASE, Kind.DESK):
        factors.append(("quiet room", 1 / (1 + 0.3 * max(0, room.degree - 1))))
        factors.append(("distance from through lane", 0.7 if neighbors.intersection(floor.lane) else 1.0))
    if kind is Kind.CHAIR:
        factors.append(("outside through lane and approaches",
                        0.25 if site.position in floor.lane or site.position in floor.approaches else 1.0))
    return tuple(factors)


def proximity(analysis: FloorAnalysis, first: Site, second: Site) -> float:
    """Coarse distance exponent for neighboring objects within a room."""
    if first.room_id == second.room_id:
        x, y = first.position
        other_x, other_y = second.position
        return 1.0 if abs(x - other_x) + abs(y - other_y) == 1 else 0.6
    return 0.0


def affinity_influences(
    analysis: FloorAnalysis, kind: Kind, site: Site, placed: Sequence[Placement],
    affinities: Mapping[Kind, Mapping[Kind, float]],
    *, site_proximity: Callable[[FloorAnalysis, Site, Site], float] = proximity,
) -> tuple[Influence, ...]:
    """Apply only the closest instance of each explicitly preferred kind."""
    influences = []
    preferences = affinities.get(kind, {})
    for other_kind, multiplier in sorted(preferences.items()):
        if multiplier == 1:
            continue
        nearest = None
        nearest_proximity = 0.0
        for item in placed:
            if item.offering.kind is not other_kind:
                continue
            exponent = site_proximity(analysis, site, item.site)
            if exponent > nearest_proximity:
                nearest, nearest_proximity = item, exponent
        if nearest is not None:
            influences.append(Influence(nearest, nearest_proximity, multiplier))
    return tuple(influences)


def strongest_spatial(matches: Sequence[SpatialInfluence]) -> tuple[SpatialInfluence, ...]:
    best: dict[Kind, SpatialInfluence] = {}
    for match in matches:
        kind = match.source.offering.kind
        if kind not in best or match.multiplier > best[kind].multiplier:
            best[kind] = match
    return tuple(best[kind] for kind in sorted(best))


def _select(candidates: Sequence[WeightedSite], draw: Draw) -> Decision:
    """Use the preassigned quantile and retain draw-time evidence."""
    total = sum(candidate.weight for candidate in candidates)
    target = draw.quantile * total
    accumulated = 0.0
    selected = candidates[-1]
    for candidate in candidates:
        accumulated += candidate.weight
        if target < accumulated:
            selected = candidate
            break
    alternative = max((candidate for candidate in candidates if candidate != selected),
                      key=lambda candidate: candidate.weight, default=None)
    return Decision(draw, selected, alternative, len(candidates), total)


def footprint_perimeter(site: Site) -> frozenset[Position]:
    return site.perimeter


def rectangular_architecture(floor: FurnishingFloor, kind: Kind, site: Site) -> tuple[tuple[str, float], ...]:
    if not isinstance(site, RectSite):
        return architectural_factors(floor, kind, site)
    room = floor.analysis.rooms[site.room_id]
    perimeter = footprint_perimeter(site)
    factors = [("base", 1.0)]
    if isinstance(site.pose, BedPose):
        dx,dy = DIRECTIONS[site.pose.back]
        head = {p for p in site.occupied if (p[0]+dx,p[1]+dy) not in site.occupied}
        support = {p for run in room.wall_runs if run.side == site.pose.back for p in run.tiles}
        factors.append(("head against wall", 2.0 if head <= support else 1.0))
    elif site.pose.back:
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


def rectangular_matches(kind: Kind, site: Site, placed: Sequence[Placement],
                        walkable: frozenset[Position], bits: RoomBits | None = None) -> tuple[SpatialInfluence, ...]:
    matches = []
    if kind is Kind.CHAIR:
        for item in placed:
            if item.offering.kind is Kind.DESK and site.position == item.site.working_face:
                matches.append(SpatialInfluence(item, 40.0, "seat at desk working face"))
            elif (item.offering.kind is Kind.WORKTABLE and site.room_id == item.site.room_id
                  and site.position in (interaction_tiles(item.site) if isinstance(item.site, RectSite)
                                        else footprint_perimeter(item.site))):
                matches.append(SpatialInfluence(item, 12.0, "usable perimeter seat"))
    elif kind is Kind.WORKTABLE:
        ranges = [item for item in placed if item.offering.kind is Kind.RANGE]
        if ranges:
            starts = tuple(site.available) if isinstance(site, RectSite) else (site.working_face,)
            if bits is None:
                distances = nearby_steps(starts,walkable-occupied_tiles(site))
            else:
                remaining = bits.all_mask & ~bits.encode(occupied_tiles(site) & walkable)
                sources = bits.encode(p for p in starts if p in walkable)
                distances = bits.distances_to(remaining,sources,
                                              (item.site.working_face for item in ranges),5)
            for item in ranges:
                steps = distances.get(item.site.working_face)
                if steps is not None:
                    matches.append(SpatialInfluence(item, 8.0 if steps <= 2 else 3.0,
                                                    f"{steps} walking steps from reachable table edge"))
    elif kind is Kind.BOOKCASE:
        for item in placed:
            if item.offering.kind is Kind.BOOKCASE and aligned_ends(site,item.site):
                matches.append(SpatialInfluence(item,4.0,"compatible end-to-end shelving"))
    return tuple(matches)


def rectangular_score(floor: FurnishingFloor, kind: Kind, site: Site, placed: Sequence[Placement],
                      matches: Sequence[SpatialInfluence], space: SpaceFactors | None = None) -> WeightedSite:
    return WeightedSite(site, rectangular_architecture(floor, kind, site),
                        affinity_influences(floor.analysis, kind, site, placed,
                                            AFFINITIES,
                                            site_proximity=footprint_proximity),
                        strongest_spatial(matches),space)


RectObserver = Callable[[Decision, Sequence[WeightedSite], PoseRejections], None]


def evaluate_poses(floor: FurnishingFloor, offering: Offering, placed: Sequence[Placement], *,
                   room_id: int,
                   rejected: PoseRejections | None = None,
                   checkpoint: Callable[[], None] | None = None,
                   contexts: dict[int, RoomSpace] | None = None,
                   access_contexts: dict[int, RoomAccess] | None = None
                   ) -> list[WeightedSite]:
    spaces = contexts if contexts is not None else {}
    candidates: list[WeightedSite] = []
    walkable = walkable_after(floor, placed)
    bits = (RoomBits(walkable) if offering.kind is Kind.WORKTABLE
            and any(item.offering.kind is Kind.RANGE for item in placed) else None)

    def visit(state: RoomAccess, site: Site) -> None:
        if state.room.id not in spaces:
            spaces[state.room.id] = RoomSpace(state, placed)
        factors = spaces[state.room.id].score(Placement(offering, site), state.candidate_reached)
        sources = rectangular_matches(offering.kind,site,placed,walkable,bits)
        candidates.append(rectangular_score(floor,offering.kind,site,placed,sources,factors))

    legal_rectangular_sites(floor, offering, placed, room_id=room_id, rejected=rejected,
                            visit=visit, checkpoint=checkpoint,
                            access_contexts=access_contexts)
    return candidates


def size_summary(size: tuple[int, int], prior: float, candidates: Sequence[WeightedSite],
                 quality_factor: Callable[[WeightedSite], float] = lambda _: 1.) -> SizeChoice:
    anchors: dict[Position, float] = {}
    total = sum(candidate.weight for candidate in candidates)
    expected = 0.0
    maximum = 0.0
    for candidate in candidates:
        quality = (candidate.space.total_factor if candidate.space else 1.0) * quality_factor(candidate)
        point = candidate.site.position
        anchors[point] = max(anchors.get(point, 0.0), quality)
        maximum = max(maximum, quality)
        expected += candidate.weight * quality
    best = sorted(anchors.values(), reverse=True)[:3]
    return SizeChoice(size, prior, len(candidates), len(anchors), maximum,
                      mean(best) if best else 0.0, expected / total if total else 0.0, 0.0)


def size_weights(summaries: Sequence[SizeChoice]) -> list[float]:
    return [s.prior * (.05 + (1 - .05) * s.suitability)
            if s.poses else 0.0 for s in summaries]


def place_offering(floor: FurnishingFloor, draw: Draw, *,
                   room_id: int, observer: RectObserver | None = None,
                   initial: Sequence[Placement] = (),
                   checkpoint: Callable[[], None] | None = None) -> Layout:
    """Choose the size and pose of an already selected physical furnishing."""
    if checkpoint:
        checkpoint()
    kind = draw.offering.kind
    offering = draw.offering
    catalog = sizes_for(kind)
    quantile = offering.size_quantile if isinstance(offering, SizedOffering) else None
    choices: tuple[SizeChoice, ...] = ()
    contexts: dict[int, RoomSpace] = {}
    access_contexts: dict[int, RoomAccess] = {}

    def evaluate(item: Offering, rejected: PoseRejections | None) -> list[WeightedSite]:
        return evaluate_poses(floor, item, initial, room_id=room_id,
                              rejected=rejected, checkpoint=checkpoint, contexts=contexts,
                              access_contexts=access_contexts)

    rejected: PoseRejections | None = {} if observer else None
    if quantile is not None and len(catalog) > 1:
        summaries = []
        evaluated = []
        for size in catalog:
            item = SizedOffering(offering.id, kind, size, quantile)
            reasons: PoseRejections | None = {} if observer else None
            candidates = evaluate(item, reasons)
            summaries.append(size_summary(size, 1 / len(catalog), candidates))
            evaluated.append((item, candidates, reasons))
        weights = size_weights(summaries)
        total = sum(weights)
        choices = tuple(replace(s, probability=w / total if total else 0.0)
                        for s, w in zip(summaries, weights))
        if total:
            target = quantile * total
            accumulated = 0.0
            chosen = max(i for i, w in enumerate(weights) if w > 0)
            for i, weight in enumerate(weights):
                accumulated += weight
                if target < accumulated:
                    chosen = i
                    break
            offering, candidates, rejected = evaluated[chosen]
        else:
            offering, candidates, rejected = next(
                row for row in evaluated if row[0].size == size_of(draw.offering))
    else:
        candidates = evaluate(offering, rejected)
    if candidates:
        decision = _select(candidates, draw)
    else:
        w, h = size_of(offering)
        decision = Decision(draw, None, None, 0, 0.0, f"No legal {w}×{h} {kind.value} pose.")
    if offering != draw.offering or choices:
        decision = replace(decision, resolved_offering=offering, size_choices=choices)
    if observer:
        observer(decision, candidates, rejected or {})
    placements = tuple(initial)
    if decision.selected:
        placements += (Placement(offering, decision.selected.site),)
    return Layout(placements, (decision,))
