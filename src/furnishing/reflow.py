"""One bounded, deterministic reconsideration of a room's acquired furnishings."""
from collections.abc import Sequence
from heapq import nlargest

from floor_analysis import SIDES
from furnishing.assemblies import (FurnitureAssembly, Group, associated_seats, groups_for, member_anchors,
                                    member_positions, members_approachable, relocate)
from furnishing.assessment import RealizedActivities, assess_activities
from furnishing.catalogue import Candidate, RoomCatalogue, ids
from furnishing.connectivity import Distances
from furnishing.geometry import DIRECTIONS, Pose, RectSite, RoomAccess, interaction_tiles, occupied_tiles, size_of
from furnishing.model import Placement, Site
from furnishing.spatial import SPATIAL, unrelated
from furnishing.pressure import Pressure, edge_masks, shifted
from maze.basemap import Position

VISITS = 4
SHORTLIST = 5
MIN_GAIN = .25


def _supported(cat: RoomCatalogue, item: Placement) -> bool:
    site = item.site
    assert isinstance(site, RectSite)
    side = list(DIRECTIONS).index(site.pose.back)
    head = edge_masks(cat.bits, site.position, site.pose)[side]
    return head & cat.support[site.pose.back] == head


def _imbalance(site: RectSite, bare: frozenset[Position]) -> float:
    """Use two-cell strips for priority. Full pressure is reserved for visits."""
    severity = 0.
    for dx, dy in ((1, 0), (0, 1)):
        if site.pose.back and abs(DIRECTIONS[site.pose.back][0]) == dx:
            continue
        reach = []
        for sign in (-1, 1):
            u, v = dx * sign, dy * sign
            strip = [(x+u, y+v) for x, y in site.occupied if (x+u, y+v) not in site.occupied]
            depth = sum(1 + ((x+u, y+v) in bare) for x, y in strip if (x, y) in bare)
            reach.append(depth / len(strip))
        if abs(reach[0] - reach[1]) >= 1.75:
            severity += .95
    return severity


def _visits(cat: RoomCatalogue, groups: list[Group]) -> list[int]:
    occupied = {q: p for group in groups for p in group for q in occupied_tiles(p.site)}
    bare = cat.room.tiles - occupied.keys()

    def priority(index: int) -> tuple[float, int]:
        group = groups[index]
        primary = group[0]
        kind, site = primary.offering.kind, primary.site
        preference = SPATIAL[kind]
        area = sum(len(occupied_tiles(p.site)) for p in group)
        if not preference.diagnose:
            return 0., area
        severity = 0.
        # Only external objects can be undesirable contacts. Keep the full
        # occupancy for clearance and usable frontage below.
        for neighbor in {occupied[q] for q in site.perimeter & occupied.keys()}:
            if neighbor in group:
                continue
            other = neighbor.offering.kind
            if unrelated(kind, other):
                if preference.large and SPATIAL[other].large:
                    severity += 4.
                elif preference.sensitive or SPATIAL[other].sensitive:
                    severity += 1.65
                else:
                    severity += .85
        if preference.sensitive:
            edge = interaction_tiles(site) - cat.floor.landings
            used = len(edge & bare)
            if preference.surface:
                used += sum(SPATIAL[occupied[q].offering.kind].seat and bool(occupied[q].site.perimeter & bare)
                            for q in edge & occupied.keys())
            loss = 1 - used / max(1, len(interaction_tiles(site)))
            if loss >= .25:
                severity += 4 * loss
            if isinstance(site, RectSite) and len(site.occupied) >= 3:
                severity += _imbalance(site, bare)
        for member in group[1:]:
            if not SPATIAL[member.offering.kind].seat:
                continue
            exits = len(member.site.perimeter & bare)
            if exits < 2:
                severity += 2.5 if not exits else .55
        return (severity if severity >= .9 else 0.), area

    # Stable ties follow acquisition order. Even unflagged groups can improve.
    eligible = [i for i, group in enumerate(groups)
                if SPATIAL[group[0].offering.kind].movable]
    return sorted(eligible, key=priority, reverse=True)[:VISITS]


def _neighbors(cat: RoomCatalogue, cells: set[Position]) -> tuple[int, ...]:
    mask = cat.bits.encode(cells)
    return tuple(shifted(mask, dx + dy * cat.bits.stride) for _, dx, dy in SIDES)


def _pose(item: Placement) -> Pose:
    return item.site.pose if isinstance(item.site, RectSite) else Pose()


def _shortlist(cat: RoomCatalogue, state: RoomAccess, group: Group,
               others: list[Placement]) -> tuple[float, list[tuple[float, Candidate]]]:
    primary = group[0]
    kind = primary.offering.kind
    preference = SPATIAL[kind]
    part = cat.compile(kind, size_of(primary.offering))
    # Start from the immutable geometry. Acquisition exclusions include the
    # moving group itself and may also refer to a vacated earlier position.
    mask = (1 << len(part.candidates)) - 1
    for q in state.occupied.keys() | state.faces.keys():
        mask &= ~part.occupies.get(q, 0)
    field: dict[Position, float] = {}
    for item in others:
        cat._influence(kind, field, item)
    pressure = Pressure(cat, others)
    contact = {q for p in others if unrelated(kind, p.offering.kind) for q in occupied_tiles(p.site)}
    heavy = {q for p in others if preference.large and SPATIAL[p.offering.kind].large for q in occupied_tiles(p.site)}
    bad_edges, heavy_edges = _neighbors(cat, contact), _neighbors(cat, heavy)
    old, old_pose = primary.site, _pose(primary)
    keep_back = bool(preference.support) and _supported(cat, primary)
    forbid_contact = not old.perimeter & contact
    member_masks: dict[Pose, int] = {}
    exits = [p.site.perimeter & state.ordinary_clear for p in others if SPATIAL[p.offering.kind].seat]
    exits = [s for s in exits if s]
    current = float("-inf")
    options = []
    for i in ids(mask):
        c = part.candidates[i]
        same = c.anchor == old.position and c.pose == old_pose
        if len(group) > 1 and not same:
            if c.pose not in member_masks:
                member_masks[c.pose] = member_anchors(cat, state, group, c)
            if not cat.bits.bits[c.anchor] & member_masks[c.pose]:
                continue
        edges = edge_masks(cat.bits, c.anchor, c.pose)
        if keep_back:
            side = list(DIRECTIONS).index(c.pose.back)
            if edges[side] & cat.support[c.pose.back] != edges[side]:
                continue
        if not same:
            if heavy and any(a & b for a, b in zip(edges, heavy_edges)):
                continue
            if forbid_contact and contact and any(a & b for a, b in zip(edges, bad_edges)):
                continue
        score = c.base + max(-8., min(8., field.get(c.center, 0.))) + pressure.value(preference, c.pose, edges)
        if any(s <= c.footprint for s in exits):
            score -= 2.2
        if same:
            current = score
        else:
            options.append((score, c))
    return current, nlargest(SHORTLIST, options, key=lambda x: x[0])


def _proposals(cat: RoomCatalogue, state: RoomAccess, group: Group,
               others: list[Placement]) -> list[tuple[Candidate, tuple[Position, ...]]]:
    """Order the shortlist by combined gain before expensive physical checks."""
    current, options = _shortlist(cat, state, group, others)
    if not options or current == float("-inf"):
        return []
    neighbors = [(SPATIAL[p.offering.kind], _pose(p), edge_masks(cat.bits, p.site.position, _pose(p)))
                 for p in others if SPATIAL[p.offering.kind].strength]
    before = Pressure(cat, [*others, *group])
    baseline = sum(before.value(*args) for args in neighbors)
    ranked = []
    for score, candidate in options:
        positions = member_positions(group, candidate)
        if positions and not members_approachable(state, candidate, positions):
            continue
        if neighbors:
            # Only footprints matter to pressure. Relocation resolves the working faces.
            rid = cat.room.id
            primary = Placement(group[0].offering, RectSite(rid, candidate.anchor, candidate.anchor, candidate.pose))
            members = [Placement(p.offering, Site(rid, s, s)) for p, s in zip(group[1:], positions)]
            after = Pressure(cat, [*others, primary, *members])
            score += .7 * (sum(after.value(*args) for args in neighbors) - baseline)
        gain = score - current
        if gain >= MIN_GAIN:
            ranked.append((gain, candidate, positions))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return [(candidate, positions) for _, candidate, positions in ranked]


def _severe(old: int, new: int) -> bool:
    return new - old >= 8 or (new - old >= 4 and new >= old * 1.5)


def reflow(cat: RoomCatalogue, items: tuple[Placement, ...],
           assemblies: Sequence[FurnitureAssembly]) -> tuple[Placement, ...]:
    """Try each selected group once. Commit only a complete, qualifying move."""
    if not items:
        return items
    groups = groups_for(items, assemblies)
    visits = _visits(cat, groups)
    seats = associated_seats(groups)
    minimum: RealizedActivities | None = None
    initial: Distances | None = None
    paths: Distances | None = None
    for index in visits:
        group = groups[index]
        others = [p for j, g in enumerate(groups) if j != index for p in g]
        state = RoomAccess(cat.floor, cat.room, others)
        if state.invalid_ordinary or not state.valid_mechanical:
            continue
        for candidate, positions in _proposals(cat, state, group, others):
            moved = relocate(state, others, group, candidate, positions)
            if moved is None:
                continue
            trial = [*others, *moved]
            if minimum is None:
                minimum = assess_activities(cat.floor, cat.room.id, items)
            result = assess_activities(cat.floor, cat.room.id, trial)
            if any(minimum.affordances.uses[i].seated and not result.affordances.uses[i].seated for i in seats):
                continue
            if any(a > b for a, b in zip(minimum.capacities, result.capacities)):
                continue
            if len(cat.protected) >= 2:
                if paths is None:
                    clear = cat.bits.all_mask & ~cat.bits.encode(q for p in items for q in occupied_tiles(p.site))
                    initial = paths = cat.bits.distances(clear, cat.protected)
                assert initial is not None
                clear = state.ordinary_mask & ~cat.bits.encode(candidate.footprint | set(positions))
                proposed = cat.bits.distances(clear, cat.protected)
                if any(_severe(initial[p], n) or _severe(paths[p], n) for p, n in proposed.items()):
                    continue
                paths = proposed
            groups[index] = moved
            minimum = result
            break
    by_id = {p.offering.id: p for group in groups for p in group}
    return tuple(by_id[p.offering.id] for p in items)
