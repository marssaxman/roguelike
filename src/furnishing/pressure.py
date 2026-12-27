"""Directional clearance around a fixed set of room occupants."""
from collections.abc import Sequence

from floor_analysis import SIDES
from furnishing.catalogue import RoomCatalogue
from furnishing.connectivity import RoomBits
from furnishing.geometry import Pose, occupied_tiles
from furnishing.model import Placement
from furnishing.spatial import SPATIAL, Spatial
from maze.basemap import Position

SIDES_BY_NAME = tuple(name for name, _, _ in SIDES)
LAYERS = (1., .65, .4, .25)


def shifted(mask: int, offset: int) -> int:
    """Mark sources whose destination at offset belongs to the mask."""
    return mask >> offset if offset >= 0 else mask << -offset


def edge_masks(bits: RoomBits, anchor: Position, pose: Pose) -> tuple[int, ...]:
    """Boundary cells in north, east, south, west order."""
    first = bits.bits[anchor]
    w, h = pose.width, pose.height
    row = (1 << w) - 1
    column = sum(1 << (j * bits.stride) for j in range(h))
    return (first * row, first * (column << (w - 1)),
            first * (row << ((h - 1) * bits.stride)), first * column)


class Pressure:
    def __init__(self, cat: RoomCatalogue, items: Sequence[Placement]) -> None:
        bits = cat.bits
        solid = bits.encode(q for item in items if not SPATIAL[item.offering.kind].seat
                            for q in occupied_tiles(item.site))
        chairs = bits.encode(item.site.position for item in items if SPATIAL[item.offering.kind].seat)
        clear = bits.all_mask & ~solid
        self.fields: list[list[int]] = []
        self.touch: list[int] = []
        self.seats: list[int] = []
        self.support = [cat.support[name] for name in SIDES_BY_NAME]
        for _, dx, dy in SIDES:
            offset = dx + dy * bits.stride
            # Each successive layer requires one more unobstructed cell.
            ray = clear
            layers = []
            for _ in LAYERS:
                ray = shifted(ray, offset) & clear
                layers.append(ray)
            self.fields.append(layers)
            self.touch.append(shifted(solid, offset))
            self.seats.append(shifted(chairs, offset))

    def value(self, preference: Spatial, pose: Pose, edges: tuple[int, ...]) -> float:
        if not preference.strength:
            return 0.
        back = SIDES_BY_NAME.index(pose.back) if pose.back else -1
        if preference.requires_wall and back < 0:
            back = next((i for i, mask in enumerate(self.support) if mask & edges[i]), -1)
        front = (back + 2) % 4
        values = [0., 0., 0., 0.]
        contact = 0.
        for i, edge in enumerate(edges):
            if i == back or (back >= 0 and i != front and not preference.side):
                continue
            count = edge.bit_count()
            a, b, c, d = self.fields[i]
            depth = ((edge & a).bit_count() * LAYERS[0] + (edge & b).bit_count() * LAYERS[1]
                     + (edge & c).bit_count() * LAYERS[2] + (edge & d).bit_count() * LAYERS[3]) / count
            if not preference.surface:
                depth -= .6 * (edge & self.seats[i]).bit_count() / count
            values[i] = depth / sum(LAYERS)
            contact += (edge & self.touch[i]).bit_count() / count

        wall = imbalance = 0.
        if back < 0:
            clearance = (values[0] + values[1] + values[2] + values[3]) / 4
            if preference.balance:
                imbalance = (abs(values[0] - values[2]) + abs(values[1] - values[3])) / 2
        else:
            left, right = values[(back + 1) % 4], values[(back + 3) % 4]
            clearance = preference.front * values[front] + preference.side * (left + right)
            if preference.balance:
                imbalance = abs(left - right)
            if preference.support:
                wall = (edges[back] & self.support[back]).bit_count() / edges[back].bit_count()
        return preference.strength * (2.4 * clearance - 1.1 * imbalance - .85 * contact + preference.support * wall)
