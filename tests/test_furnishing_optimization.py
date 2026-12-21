"""Exact numerical and spatial invariants protected by the optimization passes."""
from statistics import mean
from unittest import TestCase

from furnishing import Kind
from furnishing.geometry import SizedOffering, poses_for, sizes_for
from furnishing.space import mean_slot_quality


class ExactClearanceMeanTests(TestCase):
    def test_every_catalogue_slot_count_combination(self) -> None:
        # Every possible perimeter is bounded by the largest rectangle's
        # perimeter; fixed and head/wall-backed objects expose fewer slots.
        max_slots = max(len(p.perimeter_offsets) for kind in Kind for size in sizes_for(kind)
                        for p in poses_for(SizedOffering(1,kind,size)))
        self.assertEqual(max_slots,20)
        for total in range(1,max_slots+1):
            for partial in range(total+1):
                for full in range(total-partial+1):
                    qualities = [(2*False+False)/3]*(total-partial-full)+[(2*True+False)/3]*partial+[(2*True+True)/3]*full
                    original=mean(qualities)
                    self.assertEqual(mean_slot_quality(total,partial,full).hex(),original.hex())
                    self.assertEqual(mean_slot_quality(total,partial,full).hex(),mean(list(reversed(qualities))).hex())


class CachedGeometryTests(TestCase):
    def test_perimeter_and_slots_at_translated_poses(self) -> None:
        from furnishing.geometry import RectSite, occupied_tiles, interaction_tiles
        from furnishing.space import DIRECTIONS, shifted
        for kind in Kind:
            for size in sizes_for(kind):
                for pose in poses_for(SizedOffering(1,kind,size)):
                    site = RectSite(1,(12,14),(12,13),pose)
                    occupied = occupied_tiles(site)
                    self.assertEqual(site.perimeter,
                        frozenset(shifted(point,d) for point in occupied for d in DIRECTIONS)-occupied)
                    self.assertEqual(site.interaction_slots,
                        tuple((p,d) for p in sorted(interaction_tiles(site)) for d in DIRECTIONS
                              if (p[0]-d[0],p[1]-d[1]) in occupied))
                    self.assertEqual(site.clearance_slots,
                        tuple((point,shifted(point,d)) for point,d in site.interaction_slots))


    def test_surface_directions_preserve_prefix_order(self) -> None:
        from furnishing import Placement, Site
        from furnishing.geometry import RectSite, Pose
        from furnishing.space import seat_directions, seat_index
        first = Placement(SizedOffering(1,Kind.WORKTABLE),RectSite(1,(4,4),(4,3),Pose()))
        second = Placement(SizedOffering(2,Kind.DESK),Site(1,(4,2),(4,3)))
        items = (first,second)
        index = seat_index(items)
        self.assertEqual(index[(4,3)],((0,-1),(0,1)))
        for point in index:
            self.assertEqual(index[point],seat_directions(point,items))


class IncrementalScoringTests(TestCase):
    def test_incremental_and_full_scoring_with_changed_reachability(self) -> None:
        from unittest.mock import patch
        from furnishing import Placement, Site
        from furnishing.geometry import RoomAccess, Pose
        from furnishing.space import RoomSpace
        from test_furnishing_geometry import fixture
        floor = fixture()
        room = floor.analysis.rooms[1]
        state = RoomAccess(floor,room,())
        table = state.inspect(Kind.WORKTABLE,(4,4),Pose())
        assert isinstance(table,Site)
        prefix = (Placement(SizedOffering(1,Kind.WORKTABLE),table),
                  Placement(SizedOffering(2,Kind.CHAIR),Site(1,(4,3),(4,3))),
                  Placement(SizedOffering(3,Kind.CHAIR),Site(1,(9,5),(9,5))))
        state = RoomAccess(floor,room,prefix)
        context = RoomSpace(state,prefix)
        site = state.inspect(Kind.DESK,(4,2),Pose())
        assert isinstance(site,Site)
        candidate = Placement(SizedOffering(4,Kind.DESK),site)
        for reached in (state.candidate_reached, frozenset(state.candidate_reached)-{(9,4)}):
            incremental = context.score(candidate,reached)
            with patch.object(context,'affected_indices',return_value=range(len(prefix))):
                self.assertEqual(incremental,context.score(candidate,reached))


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


class OrdinaryBitboardTests(TestCase):
    def test_endpoint_removals_against_coordinate_flood(self) -> None:
        from itertools import combinations
        from furnishing.circulation import ordinary_network, RoomCirculation
        from furnishing.model import _walk
        tiles = tuple((x,y) for x in range(3) for y in range(3))
        for i in range(1<<len(tiles)):
            clear = frozenset(p for j,p in enumerate(tiles) if i>>j&1)
            for endpoints in combinations(tiles,2):
                required = frozenset(endpoints)
                network = ordinary_network(required,clear)
                for point in clear:
                    reached,_ = _walk(min(required),clear-{point})
                    critical = network.connected and point in network.reached and not required <= reached.keys()
                    self.assertEqual(network.critical(point),critical)
                    if network.connected and point not in required:
                        self.assertEqual(RoomCirculation(network).missing_after(frozenset({point})),required-reached.keys())
                    self.assertEqual(network.reached_after({point}),reached.keys())

    def test_potential_seats_against_original_walk(self) -> None:
        from furnishing.assemblies import SeatAccess
        from furnishing.circulation import endpoints
        from furnishing.geometry import RectSite, Pose, occupied_tiles, interaction_tiles
        from furnishing.model import _walk
        from test_furnishing_geometry import fixture
        floor = fixture(5,5)
        room = floor.analysis.rooms[1]
        required = endpoints(floor,room)
        for occupied in (frozenset(),frozenset({(3,1),(3,2),(3,4),(3,5)})):
            access = SeatAccess(floor,1,occupied)
            for pos in sorted(room.tiles-occupied):
                for pose in (Pose(),Pose(2,1),Pose(1,3)):
                    site = RectSite(1,pos,pos,pose)
                    remaining = room.tiles-occupied-occupied_tiles(site)
                    reached,_ = _walk(min(required),remaining)
                    seats = frozenset(p for p in interaction_tiles(site)&reached.keys()-required
                                      if not required <= reached.keys() or
                                      required <= _walk(min(required),remaining-{p})[0].keys())
                    self.assertEqual(access.potential(site),seats)


class InspectedGeometryTests(TestCase):
    def test_cached_geometry_preserves_full_interactions(self) -> None:
        from furnishing.geometry import RectSite, Pose, RoomAccess
        from test_furnishing_geometry import fixture
        floor = fixture()
        room = floor.analysis.rooms[1]
        site = RoomAccess(floor,room,()).inspect(Kind.WORKTABLE,(2,2),Pose(2,3))
        assert isinstance(site,RectSite)
        plain = RectSite(site.room_id,site.position,site.working_face,site.pose,site.available)
        self.assertEqual(site,plain)
        self.assertEqual(site.occupied,plain.occupied)
        self.assertEqual(site.interactions,plain.interactions)
        self.assertEqual(site.interaction_slots,plain.interaction_slots)
        self.assertEqual(site.clearance_slots,plain.clearance_slots)


class DistancesToTests(TestCase):
    def test_bounded_multi_source_distances_match_coordinate_walk(self) -> None:
        from random import Random
        from furnishing.connectivity import RoomBits
        from furnishing.geometry import nearby_steps
        rng = Random(518)
        for _ in range(100):
            tiles = frozenset((x,y) for x in range(9) for y in range(11) if rng.random()<.8)
            remaining = frozenset(p for p in sorted(tiles) if rng.random()<.85)
            starts = tuple(p for p in sorted(tiles) if rng.random()<.1)
            targets = tuple(p for p in sorted(tiles) if rng.random()<.15) + ((20,5),)
            bits = RoomBits(tiles)
            expected = nearby_steps(starts,remaining)
            self.assertEqual(bits.distances_to(bits.encode(remaining),bits.encode(starts),targets,5),
                             {p:expected[p] for p in targets if p in expected})
