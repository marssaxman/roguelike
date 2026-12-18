from collections import Counter
from unittest import TestCase

from floor_analysis import analyze_floor
from furnishing_experiment import (
    AFFINITIES, Decision, Draw, Influence, Kind, Layout, Offering, Placement, Site, WeightedSite, affinity_influences,
    architectural_factors, compare_layouts, generate_layout, legal_sites, measure_separations, prepare_draws, prepare_floor,
    proximity,
)
from generation_seeds import GenerationSeeds, Stream
from maze.basemap import Builder


def rectangular_floor(width: int = 7, height: int = 7) -> Builder:
    builder = Builder((width + 2, height + 2))
    for x in range(1, width + 1):
        for y in range(1, height + 1):
            builder.place_floor(x, y, 1)
        builder.place_pillar(x, 0)
        builder.place_pillar(x, height + 1)
    for y in range(1, height + 1):
        builder.place_pillar(0, y)
        builder.place_pillar(width + 1, y)
    return builder


class FurnishingGeometryTests(TestCase):
    def test_wall_fixtures_have_one_working_face_and_leave_the_lane_clear(self) -> None:
        base = rectangular_floor().build()
        base.entry, base.exit = (1, 1), (7, 1)
        floor = prepare_floor(analyze_floor(base))
        self.assertEqual(floor.lane, tuple((x, 1) for x in range(1, 8)))
        sites = legal_sites(floor, Kind.RANGE, ())
        self.assertTrue(sites)
        self.assertEqual(sites, legal_sites(floor, Kind.RANGE, ()))
        self.assertEqual(len({site.position for site in sites}), len(sites))
        self.assertEqual(list(sites), sorted(sites, key=lambda site: (site.room_id, site.position)))
        for site in sites:
            x, y = site.position
            self.assertTrue(x in (1, 7) or y in (1, 7))
            self.assertNotIn(site.position, floor.lane)
            self.assertEqual(sum(abs(a - b) for a, b in zip(site.position, site.working_face)), 1)
        self.assertIn((4, 4), {site.position for site in legal_sites(floor, Kind.WORKTABLE, ())})

    def test_chair_can_share_a_working_face_and_remains_walkable(self) -> None:
        base = rectangular_floor().build()
        base.entry, base.exit = (1, 1), (7, 1)
        floor = prepare_floor(analyze_floor(base))
        desk = next(site for site in legal_sites(floor, Kind.DESK, ()) if site.position == (4, 4))
        first = Placement(Offering(1, Kind.DESK), desk)
        blockers = legal_sites(floor, Kind.WORKTABLE, (first,))
        self.assertNotIn(desk.working_face, {site.position for site in blockers})
        chair = next(site for site in legal_sites(floor, Kind.CHAIR, (first,)) if site.position == desk.working_face)
        second = Placement(Offering(2, Kind.CHAIR), chair)
        self.assertEqual(chair.position, chair.working_face)
        self.assertEqual(
            blockers, legal_sites(floor, Kind.WORKTABLE, (first, second)),
        )
        self.assertNotIn(chair.position, {site.position for site in legal_sites(floor, Kind.CHAIR, (first, second))})
        self.assertFalse(floor.landings & {site.position for site in legal_sites(floor, Kind.CHAIR, ())})

    def test_off_lane_choke_point_between_openings_remains_passable(self) -> None:
        builder = Builder((7, 13))
        for room, top, bottom in ((1, 1, 3), (3, 9, 11)):
            for x in range(1, 6):
                for y in range(top, bottom + 1):
                    builder.place_floor(x, y, room)
        for y in range(5, 8):
            builder.place_floor(3, y, 2)
        for y, first, second in ((4, 1, 2), (8, 2, 3)):
            builder.place_horz_wall(3, y, first, second)
            builder.open_door(3, y, first, second)
        base = builder.build()
        base.entry, base.exit = (1, 1), (5, 1)
        floor = prepare_floor(analyze_floor(base))
        self.assertNotIn((3, 6), floor.lane)
        self.assertIn((3, 5), floor.approaches)
        self.assertIn((3, 7), floor.approaches)
        self.assertNotIn((3, 4), {site.position for site in legal_sites(floor, Kind.CHAIR, ())})
        self.assertNotIn((3, 6), {site.position for site in legal_sites(floor, Kind.DESK, ())})
        self.assertIn((3, 6), {site.position for site in legal_sites(floor, Kind.CHAIR, ())})

    def test_blocker_cannot_cut_off_a_previous_working_face(self) -> None:
        builder = Builder((7, 7))
        for x in range(1, 6):
            for y in range(1, 4):
                builder.place_floor(x, y, 1)
        builder.place_floor(3, 4, 1)
        for x in range(2, 5):
            for y in range(5, 7):
                builder.place_floor(x, y, 1)
        base = builder.build()
        base.entry, base.exit = (1, 1), (5, 1)
        floor = prepare_floor(analyze_floor(base))
        self.assertIn((3, 4), {site.position for site in legal_sites(floor, Kind.DESK, ())})
        desk = next(site for site in legal_sites(floor, Kind.DESK, ()) if site.position == (2, 6))
        placed = (Placement(Offering(1, Kind.DESK), desk),)
        self.assertNotIn((3, 4), {site.position for site in legal_sites(floor, Kind.WORKTABLE, placed)})
        self.assertEqual(placed, (Placement(Offering(1, Kind.DESK), desk),))

    def test_impossible_room_has_no_legal_placements(self) -> None:
        base = rectangular_floor(1, 1).build()
        base.entry = base.exit = (1, 1)
        floor = prepare_floor(analyze_floor(base))
        self.assertEqual(floor.lane, ((1, 1),))
        for kind in Kind:
            self.assertEqual(legal_sites(floor, kind, ()), ())


class FurnishingSamplingTests(TestCase):
    def test_large_and_small_rooms_contribute_individual_sites(self) -> None:
        builder = Builder((13, 9))
        for room_id, left, right, top, bottom in ((1, 1, 4, 3, 6), (2, 5, 12, 1, 8)):
            for x in range(left, right):
                for y in range(top, bottom):
                    builder.place_floor(x, y, room_id)
        builder.place_vert_wall(4, 4, 1, 2)
        builder.open_door(4, 4, 1, 2)
        base = builder.build()
        base.entry, base.exit = (2, 4), (10, 4)
        floor = prepare_floor(analyze_floor(base))
        sites = legal_sites(floor, Kind.DESK, ())
        counts = Counter(site.room_id for site in sites)
        self.assertGreater(counts[1], 0)
        self.assertGreater(counts[2], counts[1])

    def test_inventory_and_reverse_order_retain_the_same_draws(self) -> None:
        seeds = GenerationSeeds(42)
        normal = prepare_draws(seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=9))
        self.assertEqual(Counter(draw.offering.kind for draw in normal), {
            Kind.RANGE: 1, Kind.WORKTABLE: 1, Kind.CUPBOARD: 2,
            Kind.BOOKCASE: 3, Kind.DESK: 1, Kind.CHAIR: 3,
        })
        self.assertEqual({draw.offering.kind for draw in normal[:2]}, {Kind.RANGE, Kind.DESK})
        reverse = prepare_draws(seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=9), reverse=True)
        self.assertEqual(reverse, normal[::-1])
        self.assertEqual(normal, prepare_draws(seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=9)))
        self.assertTrue(all(0 <= draw.quantile < 1 for draw in normal))

    def test_control_layout_and_historical_alternative_are_reproducible(self) -> None:
        base = rectangular_floor().build()
        base.entry, base.exit = (1, 1), (7, 1)
        floor = prepare_floor(analyze_floor(base))
        seeds = GenerationSeeds(42)
        draws = prepare_draws(seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=1))
        layout = generate_layout(floor, draws)
        self.assertEqual(layout, generate_layout(floor, draws))
        self.assertEqual(len(layout.decisions), len(draws))
        earlier: list[Placement] = []
        for decision in layout.decisions:
            kind = decision.draw.offering.kind
            candidates = legal_sites(floor, kind, earlier)
            self.assertEqual(decision.candidate_count, len(candidates))
            if decision.selected is not None:
                self.assertIn(decision.selected.site, candidates)
                self.assertGreater(decision.selected.architectural_weight, 0)
                self.assertEqual(decision.selected.architectural_factors,
                                 architectural_factors(floor, kind, decision.selected.site))
                if len(candidates) > 1:
                    assert decision.alternative is not None
                    self.assertIn(decision.alternative.site, candidates)
                    self.assertNotEqual(decision.selected.site, decision.alternative.site)
                earlier.append(Placement(decision.draw.offering, decision.selected.site))
            else:
                self.assertTrue(decision.skip_reason)

    def test_a_skipped_blocker_keeps_the_next_offering_quantile(self) -> None:
        base = rectangular_floor(5, 1).build()
        base.entry, base.exit = (1, 1), (5, 1)
        floor = prepare_floor(analyze_floor(base))
        blocker = Draw(Offering(1, Kind.RANGE), 0.1)
        chair = Draw(Offering(2, Kind.CHAIR), 0.8)
        layout = generate_layout(floor, (blocker, chair))
        self.assertIsNone(layout.decisions[0].selected)
        self.assertIsNotNone(layout.decisions[0].skip_reason)
        self.assertEqual(layout.decisions[1:], generate_layout(floor, (chair,)).decisions)
        self.assertEqual(layout.placements[0].site.position, (4, 1))


class FurnishingAffinityTests(TestCase):
    def test_distances_include_unweighted_and_omitted_pairs(self) -> None:
        base = rectangular_floor().build()
        base.entry, base.exit = (1, 1), (7, 1)
        floor = prepare_floor(analyze_floor(base))
        first = Placement(Offering(1, Kind.RANGE), Site(1, (1, 2), (2, 2)))
        second = Placement(Offering(2, Kind.DESK), Site(1, (4, 4), (4, 3)))
        third = Placement(Offering(3, Kind.CHAIR), Site(1, (4, 3), (4, 3)))
        base_factors = (("base", 1.0),)
        decisions = (
            Decision(Draw(first.offering, 0.1), WeightedSite(first.site, base_factors), None, 1, 1.0),
            Decision(Draw(second.offering, 0.2),
                     WeightedSite(second.site, base_factors, (Influence(first, 0.6, 0.2),)), None, 1, 0.2**0.6),
            Decision(Draw(third.offering, 0.3), WeightedSite(third.site, base_factors), None, 1, 1.0),
            Decision(Draw(Offering(4, Kind.CUPBOARD), 0.4), None, None, 0, 0.0, "test omission"),
        )
        pairs = measure_separations(floor, Layout((first, second, third), decisions))
        self.assertEqual(len(pairs), 6)
        by_id = {(pair.first.id, pair.second.id): pair for pair in pairs}
        direct = by_id[1, 2]
        self.assertTrue(direct.declared_affinity)
        self.assertAlmostEqual(direct.applied_factor or 0.0, 0.2**0.6)
        self.assertEqual(direct.steps, 3)
        indirect = by_id[1, 3]
        self.assertFalse(indirect.declared_affinity)
        self.assertIsNone(indirect.applied_factor)
        self.assertEqual(indirect.steps, 3)
        self.assertEqual(by_id[2, 3].steps, 0)
        self.assertIsNone(by_id[1, 4].steps)
        self.assertEqual(by_id[1, 4].relation, "omitted")

    def test_proximity_distinguishes_passages_doors_and_shared_walls(self) -> None:
        builder = Builder((9, 9))
        for room_id, left, top in ((1, 1, 1), (2, 5, 1), (3, 1, 5), (4, 5, 5)):
            for x in range(left, left + 3):
                for y in range(top, top + 3):
                    builder.place_floor(x, y, room_id)
        for x, y, first_id, second_id in ((4, 2, 1, 2), (4, 6, 3, 4)):
            builder.place_vert_wall(x, y, first_id, second_id)
        for x, y, first_id, second_id in ((2, 4, 1, 3), (6, 4, 2, 4)):
            builder.place_horz_wall(x, y, first_id, second_id)
        builder.open_passage(4, 2, 1, 2)
        builder.open_door(2, 4, 1, 3)
        builder.open_door(4, 6, 3, 4)
        base = builder.build()
        base.entry, base.exit = (1, 1), (7, 7)
        a = analyze_floor(base)
        first = Site(1, (2, 2), (1, 2))
        second = Site(2, (6, 2), (5, 2))
        third = Site(3, (2, 6), (1, 6))
        fourth = Site(4, (6, 6), (5, 6))
        self.assertEqual(proximity(a, first, second), 0.35)
        self.assertEqual(proximity(a, first, third), 0.2)
        self.assertIn(4, a.rooms[2].shared_walls_only)
        self.assertEqual(proximity(a, second, fourth), 0)
        self.assertEqual(proximity(a, first, fourth), 0)

    def test_directed_attraction_and_repulsion_use_only_the_closest_instance(self) -> None:
        base = rectangular_floor().build()
        base.entry, base.exit = (1, 1), (7, 1)
        a = analyze_floor(base)
        near = Site(1, (3, 4), (3, 5))
        far = Site(1, (6, 6), (6, 5))
        range_1 = Placement(Offering(1, Kind.RANGE), Site(1, (3, 3), (2, 3)))
        range_2 = Placement(Offering(2, Kind.RANGE), Site(1, (7, 7), (7, 6)))
        base_factors = (("base", 1.0),)

        def score(kind: Kind, site: Site, placed: tuple[Placement, ...]) -> WeightedSite:
            return WeightedSite(site, base_factors, affinity_influences(a, kind, site, placed, AFFINITIES))

        closer = score(Kind.WORKTABLE, near, (range_1,))
        farther = score(Kind.WORKTABLE, far, (range_1,))
        self.assertGreater(closer.weight, farther.weight)
        self.assertEqual(closer, score(Kind.WORKTABLE, near, (range_2, range_1)))
        closer_book = score(Kind.BOOKCASE, near, (range_2, range_1))
        farther_book = score(Kind.BOOKCASE, far, (range_1,))
        self.assertLess(closer_book.weight, farther_book.weight)
        self.assertEqual(len(closer_book.influences), 1)
        self.assertEqual(closer_book.influences[0].source, range_1)
        self.assertEqual(closer_book.influences[0].proximity, 1.0)
        self.assertAlmostEqual(closer_book.weight, 0.2)
        cupboard = Placement(Offering(3, Kind.CUPBOARD), near)
        self.assertEqual(score(Kind.WORKTABLE, far, (cupboard,)).weight, 1)
        table = Placement(Offering(4, Kind.WORKTABLE), near)
        self.assertGreater(score(Kind.CUPBOARD, far, (table,)).weight, 1)

    def test_neutralizing_all_affinities_produces_identical_layouts(self) -> None:
        base = rectangular_floor().build()
        base.entry, base.exit = (1, 1), (7, 1)
        floor = prepare_floor(analyze_floor(base))
        seeds = GenerationSeeds(42)
        neutral = {kind: {other: 1.0 for other in row} for kind, row in AFFINITIES.items()}
        comparison = compare_layouts(floor, seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=1), affinities=neutral)
        self.assertEqual(comparison.control, comparison.with_affinities)
        active = compare_layouts(floor, seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=1))
        self.assertEqual(comparison.control, active.control)
        self.assertEqual([decision.draw for decision in active.control.decisions],
                         [decision.draw for decision in active.with_affinities.decisions])
        self.assertEqual(comparison.affinity_first, active.affinity_first)
        for layout in active.layouts:
            earlier: list[Placement] = []
            for placement in layout.placements:
                self.assertIn(placement.site, legal_sites(floor, placement.offering.kind, earlier))
                earlier.append(placement)
