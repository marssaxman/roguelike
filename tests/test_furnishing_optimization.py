"""Bitboard component and bounded distance invariants."""
from unittest import TestCase

class RoomBitsTests(TestCase):
    def test_all_three_by_three_subsets(self) -> None:
        from furnishing.connectivity import RoomBits
        from furnishing.model import _walk
        tiles = frozenset((x,y) for x in range(12,15) for y in range(20,23))
        bits = RoomBits(tiles)
        ordered = sorted(tiles)
        for i in range(1<<len(ordered)):
            remaining = frozenset(p for j,p in enumerate(ordered) if (i>>j)&1)
            mask = bits.encode(remaining)
            self.assertEqual(bits.decode(mask),remaining)
            for root in ordered:
                reached,_ = _walk(root,remaining)
                self.assertEqual(bits.decode(bits.component(mask,bits.bits[root])),reached.keys())

    def test_irregular_masks_and_obstructions(self) -> None:
        from random import Random
        from furnishing.connectivity import RoomBits
        from furnishing.model import _walk
        rng = Random(57)
        for _ in range(100):
            tiles = frozenset((x,y) for x in range(8) for y in range(10) if rng.random()<.8)
            remaining = frozenset(p for p in sorted(tiles) if rng.random()<.8)
            bits = RoomBits(tiles)
            for root in sorted(tiles)[:5]:
                reached,_ = _walk(root,remaining)
                self.assertEqual(bits.decode(bits.component(bits.encode(remaining),bits.bits[root])),reached.keys())
        empty = RoomBits(frozenset())
        self.assertEqual(empty.component(0,0),0)



