"""Compare bitboard reachability with a cardinal flood on irregular rooms."""
from unittest import TestCase

from furnishing.connectivity import RoomBits
from furnishing.model import _walk


class RoomBitsTests(TestCase):
    def test_edges_gaps_and_disconnected_components(self) -> None:
        tiles = frozenset((x, y) for x in range(12, 16) for y in range(20, 24) if (x, y) != (13, 21))
        bits = RoomBits(tiles)
        for removed in (set(), {(14, 20), (14, 21), (14, 22), (14, 23)}, {(12, 21), (13, 20)}):
            remaining = tiles - removed
            mask = bits.encode(remaining)
            self.assertEqual(bits.decode(mask), remaining)
            for root in tiles:
                reached, _ = _walk(root, remaining)
                self.assertEqual(bits.decode(bits.component(mask, bits.bits[root])), reached.keys())
        self.assertEqual(RoomBits(frozenset()).component(0, 0), 0)
