"""Cardinal room reachability with exact integer masks."""
from collections.abc import Iterable, Set

from maze.basemap import Position

Distances = dict[tuple[Position, Position], int]

class RoomBits:
    """Map interior coordinates to bits within a padded bounding rectangle.

    Each row has one extra zero column. The allowed mask never includes
    that column, holes, or exterior cells, so horizontal shifts cannot
    wrap into adjacent rows. Vertical shifts are exactly one row stride.
    The mapping is immutable in use, scoped to an architectural room.
    """

    def __init__(self, tiles: Set[Position]) -> None:
        left = min((x for x,y in tiles),default=0)
        top = min((y for x,y in tiles),default=0)
        self.stride = max((x for x,y in tiles),default=left)-left+2
        self.bits = {p:1 << ((p[1]-top)*self.stride+p[0]-left) for p in tiles}
        self.all_mask = sum(self.bits.values())

    def encode(self, points: Iterable[Position]) -> int:
        mask = 0
        for p in points:
            # An out-of-room coordinate is an error, never silently clipped.
            mask |= self.bits[p]
        return mask

    def decode(self, mask: int) -> frozenset[Position]:
        return frozenset(p for p,bit in self.bits.items() if bit&mask)

    def distances(self, clear: int, endpoints: frozenset[Position]) -> Distances:
        """Shortest cardinal paths on connected clear floor, once per unordered pair."""
        ordered = sorted(endpoints)
        result: Distances = {}
        stride = self.stride
        for i, start in enumerate(ordered[:-1]):
            remaining = {self.bits[q]: q for q in ordered[i+1:]}
            reached = self.bits[start]
            depth = 0
            while remaining:
                depth += 1
                neighbors = (reached << 1) | (reached >> 1) | (reached << stride) | (reached >> stride)
                expanded = reached | (neighbors & clear)
                if expanded == reached:
                    raise ValueError("Disconnected circulation endpoints")
                reached = expanded
                for target, point in list(remaining.items()):
                    if reached & target:
                        result[start, point] = depth
                        del remaining[target]
        return result

    def component(self, remaining: int, root_bit: int, *, targets: int | None = None) -> int:
        """Return the component, or stop as soon as every supplied target is reached.

        If targets cannot all be reached, the returned component is complete.
        Callers needing every reachable cell omit targets.
        """
        reached = remaining & root_bit
        stride = self.stride
        while reached and reached != remaining:
            if targets is not None and reached & targets == targets:
                break
            neighbors = (reached<<1)|(reached>>1)|(reached<<stride)|(reached>>stride)
            expanded = reached | (neighbors&remaining)
            if expanded == reached:
                break
            reached = expanded
        return reached

