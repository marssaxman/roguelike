"""Experimental catalogue policies. Production code is imported read-only."""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from math import exp
from random import Random
from time import perf_counter_ns
from typing import Any

from floor_analysis import RoomAnalysis, SIDES
from furnishing import (
    ActivityVector, AssemblyKind, BedPose, FurnishedRoom, FurnishingFloor,
    FurnitureAssembly, InventorySettings, Kind, Placement, Pose, RectSite, Site,
    furnish_assigned_room, occupied_tiles, interaction_tiles, SizedOffering,
)
from furnishing.assemblies import OfferingKind
from furnishing.assessment import assess_activities
from furnishing.catalogue import Candidate, Partition, RoomCatalogue, ids, lottery
from furnishing.floor import physical_placement
from furnishing.geometry import RoomAccess, size_of, RECTANGULAR_SIZES
from furnishing.inventory import SAFETY_DRAWS, demand_weights, local_floor
from furnishing.model import WALL_KINDS
from furnishing.placement import acquire
from furnishing.use import chair_approachable
from maze.basemap import Position

MODES = ("A", "B", "C", "D")
# Log-weight coefficients. The lock records these along with the source hashes.
PRESSURE = 2.4
BALANCE = 1.1
TERRITORY = 2.8
SHORTLIST = 8
MIN_GAIN = .25
SEAT_PENALTY = 2.2
MOVE_LIMIT = 6
RADII = (1., .65, .4, .25)
SURFACES = {Kind.WORKTABLE, Kind.DESK}
WALL = WALL_KINDS | {Kind.SETTEE}
SIDES_BY_NAME = [name for name, _, _ in SIDES]


@dataclass
class Work:
    builds: int = 0
    hits: int = 0
    candidates: int = 0
    scored: int = 0
    splits: int = 0
    tries: int = 0
    accepted: int = 0
    rejected_access: int = 0
    rejected_utility: int = 0
    acquisitions: int = 0
    retries: int = 0
    compile_ns: int = 0
    reflow_ns: int = 0
    fallback: bool = False
    prior: FurnishedRoom | None = None
    # Only populated during diagnostic replay.
    trace: list[dict[str, Any]] = field(default_factory=list)


def group_items(items: Sequence[Placement], assemblies: Sequence[FurnitureAssembly]) -> list[tuple[Placement, ...]]:
    by_id = {p.offering.id: p for p in items}
    groups = {a.members[0]: tuple(by_id[i] for i in a.members) for a in assemblies}
    chairs = {i for a in assemblies for i in a.members[1:]}
    return [groups.get(i, (p,)) for i, p in by_id.items() if i not in chairs]


def middle(site: Site) -> tuple[float, float]:
    x, y = site.position
    if isinstance(site, RectSite):
        return x + (site.pose.width - 1) / 2, y + (site.pose.height - 1) / 2
    return x, y


def edge_masks(cat: RoomCatalogue, anchor: Position, pose: Pose) -> tuple[int, ...]:
    """Boundary source bits, in N E S W order. The room mask clips rays."""
    x, y = anchor
    w, h = pose.width, pose.height
    first = cat.bits.bits[x, y]
    row = (1 << w) - 1
    col = sum(1 << (j * cat.bits.stride) for j in range(h))
    return (first * row, first * (col << (w-1)),
            first * (row << ((h-1)*cat.bits.stride)), first * col)


class Pressure:
    """At each depth, mark every source from which the next k cells are clear."""
    def __init__(self, cat: RoomCatalogue, items: Sequence[Placement]) -> None:
        self.cat = cat
        bits = cat.bits
        solid = {p for item in items if item.offering.kind != Kind.CHAIR for p in occupied_tiles(item.site)}
        chairs = {p.site.position for p in items if p.offering.kind == Kind.CHAIR}
        self.solid = bits.encode(solid)
        self.chairs = bits.encode(chairs)
        self.clear = bits.all_mask & ~self.solid
        self.fields = []
        self.touch = []
        self.seats = []
        self.support = []
        for name, dx, dy in SIDES:
            offset = dx + dy * bits.stride

            def shift(mask: int) -> int:
                return mask >> offset if offset > 0 else mask << -offset

            ray = self.clear
            layers = []
            for _ in RADII:
                ray = shift(ray) & self.clear
                layers.append(ray)
            self.fields.append(layers)
            self.touch.append(shift(self.solid))
            self.seats.append(shift(self.chairs))
            self.support.append(cat.support[name])

    def value(self, kind: Kind, pose: Pose, edges: tuple[int, ...]) -> float:
        if kind == Kind.CHAIR:
            # Retain surface attraction, without treating a chair as a wall.
            return 0.
        back = SIDES_BY_NAME.index(pose.back) if pose.back else -1
        if kind in WALL_KINDS and back < 0:
            # A single-cell wall object can have multiple possible backings.
            back = next((i for i, m in enumerate(self.support) if m & edges[i]), -1)
        values = []
        contact = 0.
        for i, edge in enumerate(edges):
            count = edge.bit_count()
            if i == back:
                values.append(0.)
                continue
            depth = sum(weight * (edge & layer).bit_count()
                        for weight, layer in zip(RADII, self.fields[i])) / count
            # A neighboring seat is usable space for a surface. Other
            # furniture prefers a bare working strip.
            if kind not in SURFACES:
                depth -= .6 * (edge & self.seats[i]).bit_count() / count
            values.append(depth / sum(RADII))
            if kind not in WALL or back < 0 or i == (back + 2) % 4:
                contact += (edge & self.touch[i]).bit_count() / count
        if back >= 0:
            front = (back + 2) % 4
            sides = values[(back + 1) % 4], values[(back - 1) % 4]
            if kind == Kind.BED:
                clearance = .4 * values[front] + .3 * sum(sides)
                imbalance = abs(sides[0] - sides[1])
                wall = (edges[back] & self.support[back]).bit_count() / edges[back].bit_count()
            else:
                clearance = values[front]
                imbalance = wall = 0.
        else:
            clearance = sum(values) / 4
            imbalance = (abs(values[0]-values[2]) + abs(values[1]-values[3])) / 2
            wall = 0.
        strength = 1. if kind == Kind.WORKTABLE or kind == Kind.BED else .55
        if kind in (Kind.BEDSIDE_STAND, Kind.CHEST):
            strength = .22
        return strength * (PRESSURE * clearance - BALANCE * imbalance - .85 * contact + .8 * wall)

    def item(self, item: Placement) -> float:
        pose = item.site.pose if isinstance(item.site, RectSite) else Pose()
        return self.value(item.offering.kind, pose, edge_masks(self.cat, item.site.position, pose))


@dataclass(frozen=True)
class Territory:
    center: tuple[float, float]
    span: Position
    cells: frozenset[Position]

    def value(self, anchor: Position, pose: Pose) -> float:
        x, y = anchor
        cx, cy = self.center
        w, h = self.span
        dx = abs(x + (pose.width - 1) / 2 - cx) / max(2, w)
        dy = abs(y + (pose.height - 1) / 2 - cy) / max(2, h)
        # Let the object cross the partition. Its center is a soft target.
        return -TERRITORY * (dx + dy + .5 * max(dx, dy))


@dataclass(frozen=True)
class Claim:
    identity: int
    center: tuple[float, float]
    appetite: float
    size: Position


def territories(cat: RoomCatalogue, groups: Sequence[tuple[Placement, ...]], work: Work,
                incoming: tuple[Kind, Position] | None = None) -> dict[int, Territory]:
    """Slice the actual free interior, keeping wall furniture on its boundary."""
    cells = set(cat.room.tiles)
    claims = []
    for group in groups:
        item = group[0]
        kind = item.offering.kind
        if kind in WALL or kind in (Kind.BEDSIDE_STAND, Kind.CHEST):
            cells.difference_update(occupied_tiles(item.site))
            continue
        if kind == Kind.CHAIR:
            continue
        w, h = size_of(item.offering)
        claims.append(Claim(item.offering.id, middle(item.site), (w+2)*(h+2) + len(group)-1, (w, h)))
    if incoming:
        kind, (w, h) = incoming
        if kind not in WALL and kind not in (Kind.CHAIR, Kind.BEDSIDE_STAND, Kind.CHEST):
            (x, y), (u, v) = cat.room.bounds
            claims.append(Claim(0, ((x+u)/2, (y+v)/2), (w+2)*(h+2), (w, h)))
    result: dict[int, Territory] = {}

    def split(space: set[Position], parts: list[Claim]) -> None:
        if not space or not parts:
            return
        lo = tuple(min(p[i] for p in space) for i in (0, 1))
        hi = tuple(max(p[i] for p in space) for i in (0, 1))
        span = (hi[0]-lo[0]+1, hi[1]-lo[1]+1)
        if len(parts) == 1 or max(span) == 1:
            center = (sum(p[0] for p in space)/len(space), sum(p[1] for p in space)/len(space))
            zone = Territory(center, span, frozenset(space))
            for claim in parts:
                result[claim.identity] = zone
            return
        # Long axis, unless the existing groups are better separated across
        # the other axis. Choose an ordered break close to half the appetite.
        def spread(i: int) -> float:
            centers = [p.center[i] for p in parts]
            return span[i] + .6*(max(centers)-min(centers))
        axis = max((i for i in (0, 1) if span[i] > 1), key=spread)
        parts.sort(key=lambda c: (c.center[axis], c.identity))
        total = sum(c.appetite for c in parts)
        k = min(range(1, len(parts)), key=lambda n: abs(sum(c.appetite for c in parts[:n])-total/2))
        left, right = parts[:k], parts[k:]
        target = len(space) * sum(c.appetite for c in left) / total
        histogram = Counter(p[axis] for p in space)
        # A short stripe should at least accommodate its largest item if
        # possible. This is a preference, never a physical exclusion.
        min_left = max(min(c.size) for c in left)
        min_right = max(min(c.size) for c in right)
        running = 0
        options = []
        for end in sorted(histogram)[:-1]:
            running += histogram[end]
            deficit = max(0, min_left-(end-lo[axis]+1)) + max(0, min_right-(hi[axis]-end))
            options.append((abs(running-target) + deficit * len(space)/span[axis], end))
        cut = min(options)[1]
        a = {p for p in space if p[axis] <= cut}
        work.splits += 1
        split(a, left)
        split(space-a, right)

    split(cells, claims)
    return result


class Catalogue(RoomCatalogue):
    """Keep production geometry, hard constraints, local fields and lottery."""
    def __init__(self, floor: FurnishingFloor, room: RoomAnalysis, mode: str, work: Work) -> None:
        super().__init__(floor, room)
        self.mode = mode
        self.work = work
        self.assemblies: list[FurnitureAssembly] = []
        self.cache: dict[int, list[float]] = {}
        self.edges: dict[int, tuple[int, ...]] = {}

    def compile(self, kind: Kind, size: Position) -> Partition:
        if (kind, size) in self.partitions:
            self.work.hits += 1
            return self.partitions[kind, size]
        start = perf_counter_ns()
        part = super().compile(kind, size)
        self.work.compile_ns += perf_counter_ns() - start
        self.work.builds += 1
        self.work.candidates += len(part.candidates)
        return part

    def commit(self, members: Sequence[Placement]) -> None:
        super().commit(members)
        self.cache.clear()

    def edges_for(self, candidate: Candidate) -> tuple[int, ...]:
        key = id(candidate)
        if key not in self.edges:
            self.edges[key] = edge_masks(self, candidate.anchor, candidate.pose)
        return self.edges[key]

    def scores(self, kind: Kind, part: Partition, mask: int, zone: Territory | None = None,
               moving: bool = False) -> list[float]:
        field = self.influence(kind)
        pressure = Pressure(self, self.placed) if self.mode != "C" and kind != Kind.CHAIR else None
        if self.mode == "C" and not moving and part.candidates:
            pose = part.candidates[0].pose
            groups = group_items(self.placed, self.assemblies)
            zone = territories(self, groups, self.work, (kind, (pose.width, pose.height))).get(0)
        # A single-cell approach is vulnerable even to an unrelated chair.
        # Leave the lottery open to crowded arrangements when alternatives fail.
        bare = self.room.tiles - {q for p in self.placed for q in occupied_tiles(p.site)}
        exits = [p.site.perimeter & bare for p in self.placed if p.offering.kind == Kind.CHAIR]
        exits = [options for options in exits if options]
        scores = [float("-inf")] * len(part.candidates)
        for i in ids(mask):
            c = part.candidates[i]
            extra = 0.
            if pressure is not None:
                extra = pressure.value(kind, c.pose, self.edges_for(c))
            elif zone:
                extra = zone.value(c.anchor, c.pose)
            if any(options <= c.footprint for options in exits):
                extra -= SEAT_PENALTY
            scores[i] = c.base + max(-8., min(8., field.get(c.center, 0.))) + extra
            self.work.scored += 1
        return scores

    def sample(self, kind: Kind, partition: Partition, mask: int, rng: Random) -> int:
        if id(partition) not in self.cache:
            self.cache[id(partition)] = self.scores(kind, partition, partition.available)
        scores = self.cache[id(partition)]
        eligible = list(ids(mask))
        return eligible[lottery([exp(scores[i]) for i in eligible], rng)]


def sequential(floor: FurnishingFloor, rid: int, intent: ActivityVector, seed: int,
               mode: str, work: Work, observe: bool) -> FurnishedRoom:
    """Production demand and retry loop with a local catalogue dependency.

    Keep all random draws on the original stream. Only the site lottery differs.
    """
    settings = InventorySettings(intent, seed)
    floor = local_floor(floor, rid)
    cat = Catalogue(floor, floor.analysis.rooms[rid], mode, work)
    rng = Random((seed << 32) | 0x504C4142)
    counts: Counter[OfferingKind] = Counter()
    dining: set[int] = set()
    for index in range(SAFETY_DRAWS + 1):
        demands, stop, _, _ = demand_weights(floor, rid, cat.placed, settings, counts, frozenset(dining))
        options = [d for d in demands if d.weight > 0]
        reason = "safety bound" if index == SAFETY_DRAWS else "no feasible demand"
        acquired = False
        while options and index < SAFETY_DRAWS:
            choice = lottery([d.weight for d in options] + [stop], rng)
            if choice == len(options):
                reason = "STOP drawn"
                break
            d = options.pop(choice)
            identity = len(cat.placed) + 1
            members = acquire(cat, d.kind, identity, sum(d.contributions)+d.induced, intent[1], rng)
            if not members:
                work.retries += 1
                continue
            cat.commit(members)
            counts[d.kind] += 1
            work.acquisitions += 1
            acquired = True
            if isinstance(d.kind, AssemblyKind):
                cat.assemblies.append(FurnitureAssembly(d.kind, tuple(p.offering.id for p in members)))
                if d.kind == AssemblyKind.DINING_SET:
                    dining.add(identity)
            if observe:
                work.trace.append({"step": d.kind.value, "items": pack_items(cat.placed)})
            break
        if not acquired:
            return FurnishedRoom(rid, intent, seed, tuple(map(physical_placement, cat.placed)),
                                 tuple(cat.assemblies), reason)
    raise AssertionError("inventory bound")


def pack_items(items: Sequence[Placement]) -> list[list[Any]]:
    return [[p.offering.id, p.offering.kind.value, *size_of(p.offering), *p.site.position,
             *p.site.working_face, p.site.pose.back if isinstance(p.site, RectSite) else "",
             p.site.pose.width if isinstance(p.site, RectSite) else 1,
             p.site.pose.height if isinstance(p.site, RectSite) else 1] for p in items]


def unpack_items(rid: int, rows: list[list[Any]]) -> tuple[Placement, ...]:
    items = []
    for identity, name, w, h, x, y, u, v, back, width, height in rows:
        kind = Kind(name)
        site: Site
        if kind in RECTANGULAR_SIZES:
            pose = (BedPose if kind == Kind.BED else Pose)(width, height, back)
            site = RectSite(rid, (x, y), (u, v), pose)
        else:
            site = Site(rid, (x, y), (u, v))
        items.append(Placement(SizedOffering(identity, kind, (w, h)), site))
    return tuple(items)


def pack_room(room: FurnishedRoom) -> dict[str, Any]:
    return {"id": room.room_id, "seed": room.seed, "intent": room.intended, "stop": room.stop_reason,
            "items": pack_items(room.placements), "groups": [[a.kind.value, *a.members] for a in room.assemblies]}


def unpack_room(row: dict[str, Any]) -> FurnishedRoom:
    return FurnishedRoom(row["id"], tuple(row["intent"]), row["seed"], unpack_items(row["id"], row["items"]),
                         tuple(FurnitureAssembly(AssemblyKind(a[0]), tuple(a[1:])) for a in row["groups"]),
                         row["stop"])


def rearrange_group(cat: Catalogue, others: Sequence[Placement], group: tuple[Placement, ...],
                    candidate: Candidate) -> tuple[Placement, ...] | None:
    """Check the primary and each attached chair on a private transaction."""
    primary = group[0]
    state = RoomAccess(cat.floor, cat.room, others)
    site = state.inspect(primary.offering.kind, candidate.anchor, candidate.pose)
    if not isinstance(site, Site):
        return None
    moved = [Placement(primary.offering, site)]
    old = primary.site
    x, y = old.position
    for chair in group[1:]:
        u, v = chair.site.position
        dx, dy = u-x, v-y
        if isinstance(old, RectSite) and old.pose.width != candidate.pose.width:
            dx, dy = old.pose.height - 1 - dy, dx
        target = site.position[0]+dx, site.position[1]+dy
        if target not in interaction_tiles(site):
            return None
        state = RoomAccess(cat.floor, cat.room, [*others, *moved])
        chair_site = state.inspect(Kind.CHAIR, target, Pose())
        if not isinstance(chair_site, Site):
            return None
        moved.append(Placement(chair.offering, chair_site))
        if not all(chair_approachable(p.site.position, state.ordinary_clear - {target}) for p in moved[1:]):
            return None
    return tuple(moved)


def valid_change(floor: FurnishingFloor, room: FurnishedRoom, items: Sequence[Placement],
                 minimum: tuple[int, ...], seats: set[int], work: Work) -> bool:
    """Keep all formerly usable assembly seats and each activity capacity."""
    realized = assess_activities(floor, room.room_id, items)
    if not all(realized.affordances.uses[i].seated for i in seats):
        work.rejected_access += 1
        return False
    if any(v < m for v, m in zip(realized.capacities, minimum)):
        work.rejected_utility += 1
        return False
    return True


def usable_seats(room: FurnishedRoom, floor: FurnishingFloor) -> set[int]:
    clear = floor.analysis.rooms[room.room_id].tiles - {p for item in room.placements for p in occupied_tiles(item.site)}
    return {i for a in room.assemblies for i in a.members[1:]
            if chair_approachable(next(p.site.position for p in room.placements if p.offering.id == i), clear)}


def with_groups(room: FurnishedRoom, groups: Sequence[tuple[Placement, ...]]) -> FurnishedRoom:
    members = {p.offering.id: p for group in groups for p in group}
    return replace(room, placements=tuple(physical_placement(members[p.offering.id]) for p in room.placements))


def replay(floor: FurnishingFloor, room: FurnishedRoom, work: Work, observe: bool) -> FurnishedRoom:
    """B fixed-inventory replay. Preserve acquisition order and rigid groups."""
    cat = Catalogue(floor, floor.analysis.rooms[room.room_id], "B", work)
    rng = Random((room.seed << 32) | 0x46495842)
    groups = []
    for group in group_items(room.placements, room.assemblies):
        primary = group[0]
        kind = primary.offering.kind
        part = cat.compile(kind, size_of(primary.offering))
        mask = part.available
        for _ in range(min(32, mask.bit_count())):
            index = cat.sample(kind, part, mask, rng)
            mask &= ~(1 << index)
            work.tries += 1
            moved = rearrange_group(cat, cat.placed, group, part.candidates[index])
            if moved:
                cat.commit(moved)
                groups.append(moved)
                break
        else:
            work.fallback = True
            return room
        if observe:
            work.trace.append({"step": "replay", "items": pack_items(cat.placed)})
    result = with_groups(room, groups)
    original = assess_activities(floor, room.room_id, room.placements)
    if not valid_change(floor, room, result.placements, original.capacities, usable_seats(room, floor), work):
        work.fallback = True
        return room
    work.accepted = sum(a != b for a, b in zip(groups, group_items(room.placements, room.assemblies)))
    return result


def relax(floor: FurnishingFloor, room: FurnishedRoom, mode: str, work: Work, observe: bool) -> FurnishedRoom:
    """One bounded visit to each selected group, committing only valid improvements."""
    groups = group_items(room.placements, room.assemblies)
    if not groups:
        return room
    cat = Catalogue(floor, floor.analysis.rooms[room.room_id], mode, work)
    original = assess_activities(floor, room.room_id, room.placements)
    minimum = original.capacities
    seats = usable_seats(room, floor)
    # Prioritize the largest groups. A small desk can still move with its seat.
    order = sorted(range(len(groups)), key=lambda i: -sum(len(occupied_tiles(p.site)) for p in groups[i]))
    for g in order[:MOVE_LIMIT]:
        group = groups[g]
        primary = group[0]
        kind = primary.offering.kind
        if kind == Kind.CHAIR:
            continue
        others = [p for j, other in enumerate(groups) if j != g for p in other]
        cat.placed = others
        cat.fields.clear()
        part = cat.compile(kind, size_of(primary.offering))
        state = RoomAccess(floor, cat.room, others)
        blocked = set(state.occupied) | set(state.faces)
        mask = part.available
        for point in blocked:
            mask &= ~part.occupies.get(point, 0)
        zone = None
        if mode == "C":
            zones = territories(cat, groups, work)
            zone = zones.get(primary.offering.id)
            if zone is None:
                continue
        scores = cat.scores(kind, part, mask, zone, moving=True)
        pose = primary.site.pose if isinstance(primary.site, RectSite) else Pose()
        current = next((i for i in ids(mask) if part.candidates[i].anchor == primary.site.position
                        and part.candidates[i].pose == pose), None)
        if current is None:
            continue
        best_score = scores[current]
        best = group
        # Account for damage to neighboring objects' clearance, using
        # the original complete layout as the reference for this move.
        old_pressure = 0.
        if mode == "D":
            field = Pressure(cat, [*others, *group])
            old_pressure = sum(field.item(p) for p in others)
        # Shortlist best soft candidates. Do not alter the catalogue's
        # permanent exclusion masks during these speculative trials.
        ranked = sorted(ids(mask), key=scores.__getitem__, reverse=True)
        for i in ranked[:SHORTLIST]:
            if i == current or scores[i] <= scores[current] - .5:
                continue
            work.tries += 1
            moved = rearrange_group(cat, others, group, part.candidates[i])
            if moved is None:
                work.rejected_access += 1
                continue
            value = scores[i]
            if mode == "D":
                field = Pressure(cat, [*others, *moved])
                value += .7 * (sum(field.item(p) for p in others) - old_pressure)
            if value <= best_score + (MIN_GAIN if best is group else 0.):
                continue
            trial = [*others, *moved]
            if valid_change(floor, room, trial, minimum, seats, work):
                best = moved
                best_score = value
        if best != group:
            groups[g] = best
            work.accepted += 1
            minimum = assess_activities(floor, room.room_id, [*others, *best]).capacities
            if observe:
                work.trace.append({"step": f"move {primary.offering.id}", "items": pack_items(with_groups(room, groups).placements),
                                   "gain": best_score - scores[current],
                                   "zones": {str(i): sorted(t.cells) for i, t in zones.items()} if mode == "C" else {}})
    if not work.accepted:
        work.fallback = True
        return room
    return with_groups(room, groups)


def generate(floor: FurnishingFloor, rid: int, intent: ActivityVector, seed: int, mode: str,
             *, fixed: FurnishedRoom | None = None, observe: bool = False) -> tuple[FurnishedRoom, Work]:
    work = Work()
    if mode == "A":
        return (fixed or furnish_assigned_room(floor, rid, intent, seed)), work
    if mode not in MODES:
        raise ValueError(mode)
    room = fixed or sequential(floor, rid, intent, seed, mode, work, observe)
    if mode == "B" and fixed is None:
        return room, work
    work.prior = room
    start = perf_counter_ns()
    if mode == "B":
        room = replay(floor, room, work, observe)
    else:
        room = relax(floor, room, mode, work, observe)
    work.reflow_ns = perf_counter_ns() - start
    return room, work
