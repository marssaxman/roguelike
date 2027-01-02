"""Plan cosmetic rugs from the finished furniture and room preferences."""
from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import product
from math import floor, log1p

from decoration import Preference
from furnishing import FurnishedFloor, FurnishedRoom, Kind, RectSite
from furnishing.assemblies import Group, groups_for
from furnishing.geometry import DIRECTIONS
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import Position


@dataclass(frozen=True, slots=True)
class Rect:
    """Inclusive tile bounds, as in RoomAnalysis."""
    left: int
    top: int
    right: int
    bottom: int

    @classmethod
    def around(cls, points: Iterable[Position]) -> Rect:
        xs, ys = zip(*points)
        return cls(min(xs), min(ys), max(xs), max(ys))

    def pad(self, n: int) -> Rect:
        return Rect(self.left-n, self.top-n, self.right+n, self.bottom+n)

    @property
    def area(self) -> int:
        return (self.right-self.left+1) * (self.bottom-self.top+1)

    def tiles(self) -> Iterator[Position]:
        return product(range(self.left, self.right+1), range(self.top, self.bottom+1))

    def fits(self, available: frozenset[Position]) -> bool:
        return (self.right-self.left >= 2 and self.bottom-self.top >= 2
                and available.issuperset(self.tiles()))

    def overlaps(self, other: Rect) -> bool:
        return (self.left <= other.right and other.left <= self.right
                and self.top <= other.bottom and other.top <= self.bottom)

    def join(self, other: Rect) -> Rect | None:
        """Matching spans may share a border or bridge one tile of bare floor."""
        if self.left == other.left and self.right == other.right:
            if max(self.top, other.top) <= min(self.bottom, other.bottom) + 2:
                return Rect(self.left, min(self.top, other.top), self.right, max(self.bottom, other.bottom))
        if self.top == other.top and self.bottom == other.bottom:
            if max(self.left, other.left) <= min(self.right, other.right) + 2:
                return Rect(min(self.left, other.left), self.top, max(self.right, other.right), self.bottom)
        return None


@dataclass(frozen=True, slots=True)
class Rug:
    rect: Rect
    style: int


def _compact(box: Rect, room: Rect, *, margin: bool = False) -> Rect:
    """Grow short spans to three, then slide each axis independently."""
    def fit(start: int, end: int, low: int, high: int) -> tuple[int, int]:
        length = end - start + 1
        if length < 3:
            start -= 1
            length = 3
        if margin and high - low + 1 >= length + 2:
            low, high = low+1, high-1
        start = max(low, min(start, high-length+1))
        return start, start+length-1

    left, right = fit(box.left, box.right, room.left, room.right)
    top, bottom = fit(box.top, box.bottom, room.top, room.bottom)
    return Rect(left, top, right, bottom)


def _proposals(group: Group, bounds: Rect) -> Iterator[Rect]:
    kind, site = group[0].offering.kind, group[0].site
    if kind is Kind.BED:
        assert isinstance(site, RectSite)
        dx, dy = DIRECTIONS[site.pose.back]
        foot = ((x, y) for x, y in site.occupied if (x-dx, y-dy) not in site.occupied)
        yield Rect.around(foot).pad(1)
    elif kind is Kind.DESK and len(group) > 1:
        yield Rect.around(group[1].site.occupied).pad(1)
    elif kind is Kind.WORKTABLE and len(group) > 1:
        table = Rect.around(point for item in group for point in item.site.occupied)
        yield table.pad(1)
        yield _compact(table, bounds)
    elif kind is Kind.SETTEE:
        assert isinstance(site, RectSite)
        dx, dy = DIRECTIONS[site.pose.back]
        front = Rect.around((x-i*dx, y-i*dy) for x, y in site.interactions for i in range(3))
        yield _compact(front, bounds, margin=True)
    elif kind is Kind.ARMCHAIR:
        yield Rect.around(site.occupied).pad(1)


def _local_rugs(room: FurnishedRoom, bounds: Rect, available: frozenset[Position],
                groups: list[Group], budget: int) -> list[Rect]:
    seating = frozenset(p.offering.id for p in room.placements if p.offering.kind in (Kind.SETTEE, Kind.ARMCHAIR))
    accepted: dict[Rect, frozenset[int]] = {}

    def valid(box: Rect, owners: frozenset[int]) -> bool:
        if not box.fits(available):
            return False
        allowed = seating if owners <= seating else owners
        tiles = set(box.tiles())
        return all(p.offering.id in allowed or p.site.occupied.isdisjoint(tiles) for p in room.placements)

    def fits(box: Rect, others: dict[Rect, frozenset[int]]) -> bool:
        return (box.area + sum(r.area for r in others) <= budget
                and not any(box.overlaps(r) for r in others))

    for group in groups:
        for box in _proposals(group, bounds):
            owners = frozenset(p.offering.id for p in group)
            if not valid(box, owners):
                continue
            # Stage the joins in placement order. A failed proposal changes nothing.
            remaining = accepted.copy()
            for old, previous in accepted.items():
                joined = box.join(old)
                if joined is None or not valid(joined, owners | previous):
                    continue
                others = remaining.copy()
                del others[old]
                if fits(joined, others):
                    box, owners, remaining = joined, owners | previous, others
            if fits(box, remaining):
                remaining[box] = owners
                accepted = remaining
                break
    return list(accepted)


def plan_carpets(furnished: FurnishedFloor, preferences: dict[int, Preference],
                 seeds: GenerationSeeds, level: int) -> tuple[Rug, ...]:
    floor_plan = furnished.architecture
    rugs = []
    for room_id, room in furnished.rooms.items():
        groups = groups_for(room.placements, room.assemblies)
        rng = seeds.rng(Stream.DECORATION, floor=level, key=(2, room_id))
        u, v = rng.random(2)
        groups.sort(key=lambda _: rng.random())
        style = int(6*v)
        allowance = -log1p(-u) * 56 * room.prestige**2
        mix = preferences[room_id].mix
        room_budget = floor(allowance * (1 - mix["cooking"] - mix["bathing"]) + 1e-8)

        info = floor_plan.analysis.rooms[room_id]
        bounds = Rect(*info.bounds[0], *info.bounds[1])
        available = info.tiles - floor_plan.approaches - floor_plan.landings
        for item in room.placements:
            if item.offering.kind in (Kind.BATHTUB, Kind.RANGE, Kind.WASHSTAND):
                available -= item.site.occupied
            if item.offering.kind in (Kind.RANGE, Kind.WASHSTAND):
                available -= {item.site.working_face}

        inset = bounds.pad(-1)
        if inset.area <= room_budget and inset.fits(available):
            rugs.append(Rug(inset, style))
        else:
            local = _local_rugs(room, bounds, available, groups, floor(allowance))
            rugs.extend(Rug(box, style) for box in local)
    return tuple(rugs)
