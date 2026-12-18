from collections import Counter
from hashlib import sha256
from unittest import TestCase

from floor_analysis import analyze_floor
from furnishing_experiment import (
    AFFINITIES, Condition, Decision, Draw, Influence, Kind, Layout, Offering, Placement, Site, SpatialInfluence, WeightedSite, affinity_influences,
    architectural_factors, compare_conditions, compare_layouts, density_inventory, generate_layout, legal_sites,
    measure_separations, prepare_density_draws, prepare_draws, prepare_floor,
    proximity, spatial_matches, strongest_spatial, _record_spatial_opportunities, _select,
)
from generation_seeds import GenerationSeeds, Stream
from furnishing_observations import functional_arrangements, nearest_matrix, summarize
from maze.basemap import Builder
from maze.create import TOWER_BOX_SIZE, TOWER_SHAPE, TOWER_STORIES, tower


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
    def test_three_conditions_share_draws_and_keep_independent_controls(self) -> None:
        base = rectangular_floor(10, 10).build()
        base.entry, base.exit = (1, 1), (10, 1)
        floor = prepare_floor(analyze_floor(base))
        seeds = GenerationSeeds(42)
        pair = compare_conditions(floor, seeds.rng(Stream.FURNISHING_EXPERIMENT), density=.2, reverse=True)
        triple = compare_conditions(floor, seeds.rng(Stream.FURNISHING_EXPERIMENT),
                                    conditions=tuple(Condition), density=.2, reverse=True)
        by_kind = {result.condition: result.layout for result in triple.results}
        for result in pair.results:
            self.assertEqual(result.layout.placements, by_kind[result.condition].placements)
        draws = tuple(d.draw for d in pair.layouts[0].decisions)
        for layout in triple.layouts:
            self.assertEqual(draws, tuple(d.draw for d in layout.decisions))
            self.assertEqual(summarize(floor, layout).missing_required, ())
        self.assertEqual(triple, compare_conditions(floor, seeds.rng(Stream.FURNISHING_EXPERIMENT),
                                                  conditions=tuple(Condition), density=.2, reverse=True))

    def test_density_counts_and_identity_matched_orders(self) -> None:
        base = rectangular_floor(10, 10).build()
        base.entry, base.exit = (1, 1), (10, 1)
        floor = prepare_floor(analyze_floor(base))
        self.assertEqual(len(density_inventory(floor, 0.05)), 5)
        self.assertEqual(Counter(density_inventory(floor, 0.11)), Counter({
            Kind.RANGE: 1, Kind.DESK: 1, Kind.WORKTABLE: 1, Kind.CUPBOARD: 2, Kind.BOOKCASE: 3, Kind.CHAIR: 3
        }))
        seeds = GenerationSeeds(42)
        normal = prepare_density_draws(floor, 0.20, seeds.rng(Stream.FURNISHING_EXPERIMENT))
        reverse = prepare_density_draws(floor, 0.20, seeds.rng(Stream.FURNISHING_EXPERIMENT), reverse=True)
        shuffled = prepare_density_draws(floor, 0.20, seeds.rng(Stream.FURNISHING_EXPERIMENT), shuffled=True)
        self.assertEqual(normal[0].offering.kind, Kind.RANGE)
        self.assertEqual(normal[1].offering.kind, Kind.DESK)
        self.assertEqual(reverse, normal[::-1])
        self.assertEqual(set(normal), set(shuffled))
        self.assertNotEqual(normal, shuffled)
        pair = compare_conditions(floor, seeds.rng(Stream.FURNISHING_EXPERIMENT), density=.2)
        self.assertEqual(tuple(d.draw for d in pair.layouts[0].decisions), normal)
        self.assertEqual(tuple(d.draw for d in pair.layouts[1].decisions), normal)
        self.assertTrue(all(not summarize(floor, layout).missing_required for layout in pair.layouts))

    def test_original_quantile_and_placement_fingerprints(self) -> None:
        for seed, number, reverse, digest in (
            (42, 1, False, "a7b2f96ba95f52ba84805e7c02c2aa2728f62244503c2312f0e600d288d62dfc"),
            (42, 9, False, "f057dff15af9498588d6d904e92d2c01b70985f7962d3c8e4904439baab1f96a"),
            (6, 9, False, "6989030ef34d4691e9635e8ef5432eb8f71f62691096fcb892ad39bc0084d62e"),
            (42, 9, True, "c464a362d2813d22c07f3a61590606fa786ef17aac5ccdb3907ad10f904c4711"),
        ):
            seeds = GenerationSeeds(seed)
            base = tower(TOWER_SHAPE, TOWER_STORIES, TOWER_BOX_SIZE, seeds.rng(Stream.GEOMETRY))
            floor = prepare_floor(analyze_floor(base.levels[number - 1],
                                    exterior_door=base.exterior_door if number == 1 else None))
            pair = compare_layouts(floor, seeds.rng(Stream.FURNISHING_EXPERIMENT, floor=number), reverse=reverse)
            signature = (pair.affinity_first, tuple(tuple(
                (d.draw.offering.id, d.draw.offering.kind.value, d.draw.quantile,
                 d.selected.site if d.selected else None, d.skip_reason)
                for d in layout.decisions) for layout in pair.layouts))
            self.assertEqual(sha256(repr(signature).encode()).hexdigest(), digest)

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
    def test_spatial_mass_is_aggregate_and_allows_high_probability_misses(self) -> None:
        desk = Placement(Offering(1, Kind.DESK), Site(1, (3, 2), (3, 3)))
        draw = Draw(Offering(2, Kind.CHAIR), .99)
        source = Decision(Draw(desk.offering, .1), WeightedSite(desk.site, (("base", 1.0),)), None, 1, 1)
        influence = SpatialInfluence(desk, 40, "seat at desk working face")
        preferred = WeightedSite(Site(1, (3, 3), (3, 3)), (("base", 1.0),), spatial_influences=(influence,), spatial_enabled=True)
        neutral = WeightedSite(Site(1, (4, 4), (4, 4)), (("base", 1.0),), spatial_enabled=True)
        decision = _record_spatial_opportunities(_select((preferred, neutral), draw),
                                                (preferred, neutral), ((influence,), ()), (source,), (source.draw, draw))
        opportunity = decision.opportunities[0]
        self.assertEqual(opportunity.status, "preferred missed")
        self.assertEqual(opportunity.mass.before, .5)
        self.assertAlmostEqual(opportunity.mass.after or 0, 40 / 41)
        self.assertEqual(opportunity.possible_targets, (1,))
        blocked = _record_spatial_opportunities(_select((neutral,), draw), (neutral,), ((),), (source,), (source.draw, draw))
        self.assertEqual(blocked.opportunities[0].status, "no legal preferred site")
        self.assertEqual(blocked.opportunities[0].mass.before, 0)

    def test_spatial_diagnostics_distinguish_order_and_skip_without_changing_control(self) -> None:
        base = rectangular_floor(5, 1).build()
        base.entry, base.exit = (1, 1), (5, 1)
        floor = prepare_floor(analyze_floor(base))
        chair = Draw(Offering(1, Kind.CHAIR), .1)
        desk = Draw(Offering(2, Kind.DESK), .5)
        later = Draw(Offering(3, Kind.CHAIR), .8)
        draws = (chair, desk, later)
        original = generate_layout(floor, draws, affinities=AFFINITIES)
        inspected = generate_layout(floor, draws, affinities=AFFINITIES, inspect_spatial=True)
        self.assertEqual(original.placements, inspected.placements)
        self.assertEqual(inspected.decisions[0].opportunities[0].status, "target offered later")
        self.assertEqual(inspected.decisions[2].opportunities[0].status, "earlier target skipped")

    def test_spatial_preferences_are_directed_and_do_not_stack_instances(self) -> None:
        desk = Placement(Offering(1, Kind.DESK), Site(1, (3, 2), (3, 3)))
        desk2 = Placement(Offering(2, Kind.DESK), Site(1, (3, 4), (3, 3)))
        table = Placement(Offering(3, Kind.WORKTABLE), Site(1, (4, 3), (5, 3)))
        seat = Site(1, (3, 3), (3, 3))
        matches = spatial_matches(Kind.CHAIR, seat, (desk, desk2, table), frozenset())
        strongest = strongest_spatial(matches)
        self.assertEqual({match.source.offering.kind: match.multiplier for match in strongest},
                         {Kind.DESK: 40, Kind.WORKTABLE: 12})
        self.assertIn(desk, [match.source for match in strongest])
        self.assertNotIn(desk2, [match.source for match in strongest])
        chair = Placement(Offering(4, Kind.CHAIR), seat)
        self.assertEqual(spatial_matches(Kind.DESK, desk.site, (chair,), frozenset()), ())
        score = WeightedSite(seat, (("base", 1.0),), spatial_influences=strongest, spatial_enabled=True)
        self.assertEqual(score.weight, 480)

    def test_range_distance_is_cardinal_and_excludes_candidate_blocker(self) -> None:
        source = Placement(Offering(1, Kind.RANGE), Site(1, (0, 1), (1, 1)))
        table = Site(2, (5, 2), (5, 1))
        walkable = frozenset((x, 1) for x in range(1, 6)) | {(5, 2)}
        matches = spatial_matches(Kind.WORKTABLE, table, (source,), walkable)
        self.assertEqual(matches[0].multiplier, 3)
        self.assertIn("4 walking steps", matches[0].reason)
        # A candidate whose own footprint blocks the only connection loses the preference.
        blocked = Site(2, (4, 1), (5, 1))
        self.assertEqual(spatial_matches(Kind.WORKTABLE, blocked, (source,), walkable), ())
        close = Site(2, (3, 2), (3, 1))
        self.assertEqual(spatial_matches(Kind.WORKTABLE, close, (source,), walkable)[0].multiplier, 8)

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
        matrix = nearest_matrix(floor, Layout((first, second, third), decisions))
        self.assertEqual(matrix[Kind.RANGE, Kind.RANGE].distances, ())
        self.assertEqual(matrix[Kind.RANGE, Kind.CHAIR].distances, (3,))
        self.assertEqual(matrix[Kind.DESK, Kind.CHAIR].distances, (0,))
        self.assertEqual(matrix[Kind.CHAIR, Kind.CUPBOARD].distances, ())
        summary = summarize(floor, Layout((first, second, third), decisions))
        self.assertEqual(summary.blockers, 2)
        self.assertEqual(summary.occupancy, 3 / 49)
        self.assertEqual(summary.skips[Kind.CUPBOARD, "test omission"], 1)
        self.assertEqual(summary.missing_required, ())
        functional = functional_arrangements(floor, Layout((first, second, third), decisions))
        self.assertEqual(functional["Desks with a chair at the working face"], (1, 1))
        self.assertEqual(functional["Chairs serving neither"], (0, 1))
        extra_chair = Placement(Offering(5, Kind.CHAIR), Site(1, (6, 3), (6, 3)))
        directional = nearest_matrix(floor, Layout((first, second, third, extra_chair), decisions))
        self.assertEqual(directional[Kind.DESK, Kind.CHAIR].distances, (0,))
        self.assertEqual(directional[Kind.CHAIR, Kind.DESK].distances, (0, 2))
        self.assertEqual(directional[Kind.CHAIR, Kind.CHAIR].distances, (2, 2))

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
