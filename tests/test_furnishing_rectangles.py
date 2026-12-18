from unittest import TestCase

from floor_analysis import analyze_floor
from furnishing_experiment import ExperimentFloor, Kind, Offering, Placement, Rejection, Site, prepare_floor
from furnishing_geometry import (
    Pose, RectSite, RejectedPose, SizedOffering, inspect_pose, legal_rectangular_sites,
    occupied_tiles, poses_for, required_tiles, usable_interactions, walkable_after,
)
from furnishing_experiment import _walk
from test_furnishing_experiment import rectangular_floor


def fixture(width: int = 11, height: int = 7) -> ExperimentFloor:
    base = rectangular_floor(width, height).build()
    base.entry, base.exit = (1, 1), (width, 1)
    return prepare_floor(analyze_floor(base))


class RectangleGeometryTests(TestCase):
    def test_table_footprint_and_symmetry(self) -> None:
        floor = fixture()
        offering = SizedOffering(1, Kind.WORKTABLE, (2, 8))
        self.assertEqual(poses_for(offering), (Pose(2, 8), Pose(8, 2)))
        site = inspect_pose(floor, offering, (), (2, 3), Pose(8, 2))
        assert isinstance(site, RectSite)
        self.assertEqual(len(site.occupied), 16)
        self.assertEqual(len(site.interactions), 20)
        self.assertEqual(len(site.available), 20)
        self.assertEqual(required_tiles(site), frozenset())
        self.assertTrue(all(s.pose == Pose(8, 2) for s in legal_rectangular_sites(floor, offering, ()) if isinstance(s, RectSite)))
        self.assertEqual(poses_for(SizedOffering(1, Kind.WORKTABLE)), (Pose(),))

    def test_flexible_access_survives_blocked_original_face(self) -> None:
        floor = fixture()
        table = SizedOffering(1, Kind.WORKTABLE, (1, 2))
        site = inspect_pose(floor, table, (), (5, 4), Pose(2, 1))
        assert isinstance(site, RectSite)
        placed = (Placement(table, site),)
        desk = Offering(2, Kind.DESK)
        shifted = inspect_pose(floor, desk, placed, site.working_face, Pose())
        self.assertIsInstance(shifted, Site)
        assert isinstance(shifted, Site)
        all_placed = (*placed, Placement(desk, shifted))
        reached = set(_walk(floor.analysis.arrival, walkable_after(floor, all_placed))[0])
        self.assertTrue(usable_interactions(floor, site, reached))
        self.assertNotIn(site.working_face, reached)

    def test_last_access_and_full_front_are_protected(self) -> None:
        floor = fixture()
        table = SizedOffering(1, Kind.WORKTABLE)
        site = inspect_pose(floor, table, (), (5, 4), Pose())
        assert isinstance(site, RectSite)
        prior = (Placement(table, site),
                 Placement(Offering(2, Kind.DESK), Site(1, (4, 4), (3, 4))),
                 Placement(Offering(3, Kind.DESK), Site(1, (5, 3), (5, 2))),
                 Placement(Offering(4, Kind.DESK), Site(1, (6, 4), (7, 4))))
        result = inspect_pose(floor, Offering(5, Kind.DESK), prior, (5, 5), Pose())
        self.assertEqual(result, RejectedPose(Rejection.BLOCKS_ACCESS, furnishing=1))
        shelf = SizedOffering(6, Kind.BOOKCASE, (1, 6))
        site = inspect_pose(floor, shelf, (), (2, 7), Pose(6, 1, "south"))
        assert isinstance(site, RectSite)
        self.assertEqual(len(required_tiles(site)),6)
        result = inspect_pose(floor, Offering(7, Kind.DESK), (Placement(shelf,site),), (4,6), Pose())
        self.assertEqual(result, RejectedPose(Rejection.WORKING_FACE,(4,6),6))
        result = inspect_pose(floor, shelf, (), (2,5), Pose(6,1,"south"))
        self.assertIsInstance(result, RejectedPose)
        assert isinstance(result, RejectedPose)
        self.assertEqual(result.reason, Rejection.NEEDS_WALL)

    def test_entire_footprint_and_distinct_fronts(self) -> None:
        floor=fixture()
        table=SizedOffering(1,Kind.WORKTABLE,(2,4))
        result=inspect_pose(floor,table,(),(10,4),Pose(4,2))
        assert isinstance(result,RejectedPose)
        self.assertEqual(result.reason,Rejection.OUTSIDE_ROOM)
        corner=[site for site in legal_rectangular_sites(floor,SizedOffering(2,Kind.BOOKCASE),())
                if site.position==(1,7)]
        self.assertEqual(len(corner),2)
        self.assertEqual(len({site.working_face for site in corner}),2)
        self.assertTrue(all(len(occupied_tiles(site))==1 for site in corner))

    def test_prescribed_sampler_and_largest_order(self) -> None:
        from furnishing_rectangles import prescribed_inventory, generate_rectangular_layout
        from furnishing_experiment import Condition
        from generation_seeds import GenerationSeeds
        seeds = GenerationSeeds(6)
        floor = fixture()
        normal = prescribed_inventory(seeds,9,{3:(2,8),6:(1,4)})
        largest = prescribed_inventory(seeds,9,{3:(2,8),6:(1,4)},"largest")
        self.assertEqual(set(normal.draws),set(largest.draws))
        self.assertEqual(largest.draws[0].offering.id,3)
        layout = generate_rectangular_layout(floor,normal.draws,condition=Condition.SPATIAL)
        self.assertEqual(layout,generate_rectangular_layout(floor,normal.draws,condition=Condition.SPATIAL))
        reached = set(_walk(floor.analysis.arrival,walkable_after(floor,layout.placements))[0])
        for item in layout.placements:
            self.assertTrue(required_tiles(item.site).issubset(reached))
            self.assertTrue(usable_interactions(floor,item.site,reached))
        all_cells = [p for item in layout.placements for p in occupied_tiles(item.site)]
        self.assertEqual(len(all_cells),len(set(all_cells)))

    def test_observer_anchors_and_pose_weights(self) -> None:
        from tower_lab_model import Layer, Playback, Settings, run_generation
        playback = Playback()
        settings = Settings(seed=6,mode="prescribed",scenario="table-large")
        complete = run_generation(settings,lambda g:setattr(playback,"geometry",g),playback.history.append)
        assert complete is not None
        frame=playback.history[0]
        self.assertGreater(len(frame.sites),frame.anchor_count)
        self.assertAlmostEqual(sum(frame.field_points(Layer.PROBABILITY).values()),1.0)
        for i in range(len(frame.sites)):
            site=frame.site_at(i)
            assert frame.orientation is not None
            score=playback.explain(site.position,int(frame.orientation[i]))
            assert score is not None
            self.assertEqual(score.weight,frame.values[i,3])
        self.assertEqual(sum(frame.orientation_counts),frame.decision.candidate_count)
        playback.seek(len(playback.history))
        self.assertEqual(playback.placements,complete.placements)
        self.assertEqual(len(playback.objects[0].occupied),16)
        self.assertEqual(playback.feasibility(Kind.WORKTABLE,(2,8)).poses,
                         len(legal_rectangular_sites(playback.geometry.floor,SizedOffering(0,Kind.WORKTABLE,(2,8)),
                                                     playback.placements,room_id=1)) if playback.geometry else -1)

    def test_shared_seat_and_shelf_runs(self) -> None:
        from furnishing_experiment import Decision, Draw, Layout, WeightedSite
        from furnishing_rectangle_observations import summarize_rectangles
        floor=fixture()
        placed=(
            Placement(SizedOffering(1,Kind.WORKTABLE),RectSite(1,(3,4),(4,4),Pose())),
            Placement(SizedOffering(2,Kind.WORKTABLE),RectSite(1,(5,4),(4,4),Pose())),
            Placement(Offering(3,Kind.CHAIR),Site(1,(4,4),(4,4))),
            Placement(SizedOffering(4,Kind.BOOKCASE,(1,2)),RectSite(1,(2,7),(2,6),Pose(2,1,"south"))),
            Placement(SizedOffering(5,Kind.BOOKCASE,(1,3)),RectSite(1,(4,7),(4,6),Pose(3,1,"south"))),
        )
        decisions=tuple(Decision(Draw(p.offering,.5),WeightedSite(p.site,()),None,1,1.0) for p in placed)
        summary=summarize_rectangles(floor,Layout(placed,decisions),10)
        self.assertEqual(summary.occupied_area,8)
        self.assertEqual(summary.blocking_area,7)
        self.assertEqual(summary.unused_budget,2)
        self.assertEqual(summary.omitted_area,0)
        self.assertEqual([t.chair_ids for t in summary.tables],[(3,),(3,)])
        self.assertEqual(summary.distinct_table_chairs,1)
        self.assertEqual(summary.shared_capacity,7)
        self.assertEqual(summary.runs[0].identities,(4,5))
        self.assertEqual(summary.runs[0].length,5)
        self.assertEqual(summary.missing_access,())

    def test_independent_sizes_budget_and_order(self) -> None:
        from furnishing_rectangles import variable_inventory
        from furnishing_experiment import interior_area
        from furnishing_geometry import area_of
        from generation_seeds import GenerationSeeds
        floor=fixture()
        seeds=GenerationSeeds(42)
        standard=variable_inventory(seeds,9,floor,.20)
        self.assertLessEqual(standard.offered_area,round(interior_area(floor)*.2))
        assert standard.unused_budget is not None
        self.assertLessEqual(standard.unused_budget,15)
        for order in ("largest","reverse","shuffled"):
            ordered=variable_inventory(seeds,9,floor,.20,order)
            self.assertEqual(set(ordered.draws),set(standard.draws))
            self.assertEqual(ordered.unused_budget,standard.unused_budget)
            self.assertEqual(ordered.budget_stop,standard.budget_stop)
            if order=="largest":
                self.assertEqual([area_of(d.offering) for d in ordered.draws],
                                 sorted((area_of(d.offering) for d in standard.draws),reverse=True))
        empty=variable_inventory(seeds,9,floor,0)
        self.assertEqual(empty.draws,())
        self.assertEqual(empty.offered_area,0)
        fixed=variable_inventory(seeds,9,floor,None)
        self.assertEqual(len(fixed.draws),11)
        self.assertEqual(fixed,variable_inventory(seeds,9,floor,None))

    def test_independent_alignment_and_edge_switches(self) -> None:
        from furnishing_rectangles import rectangular_matches,generate_rectangular_layout,explicit_inventory
        from furnishing_experiment import Condition,strongest_spatial
        from furnishing_geometry import aligned_ends
        from generation_seeds import GenerationSeeds
        floor=fixture()
        first=RectSite(1,(1,7),(1,6),Pose(3,1,"south"))
        second=RectSite(1,(4,7),(4,6),Pose(2,1,"south"))
        third=RectSite(1,(6,7),(6,6),Pose(2,1,"south"))
        placed=(Placement(SizedOffering(1,Kind.BOOKCASE,(1,3)),first),
                Placement(SizedOffering(3,Kind.BOOKCASE,(1,2)),third))
        self.assertTrue(aligned_ends(first,second))
        self.assertFalse(aligned_ends(first,RectSite(1,(4,7),(4,8),Pose(2,1,"north"))))
        self.assertFalse(aligned_ends(first,third))
        matches=rectangular_matches(Kind.BOOKCASE,second,placed,floor.walkable,alignment=True)
        self.assertEqual(len(matches),2)
        self.assertEqual([m.multiplier for m in strongest_spatial(matches)],[4.0])
        self.assertEqual(rectangular_matches(Kind.BOOKCASE,second,placed,floor.walkable),())
        plan=explicit_inventory(GenerationSeeds(6),9,tuple(SizedOffering(i,Kind.BOOKCASE,(1,2)) for i in range(1,5)))
        without=generate_rectangular_layout(floor,plan.draws,condition=Condition.SPATIAL,alignment=False)
        with_=generate_rectangular_layout(floor,plan.draws,condition=Condition.SPATIAL,alignment=True)
        self.assertEqual(tuple(d.draw for d in without.decisions),tuple(d.draw for d in with_.decisions))
        self.assertEqual(with_.decisions[0].opportunities[0].offered_later,3)
        self.assertEqual(with_.decisions[-1].opportunities[0].offered_later,0)
        self.assertTrue(any(d.opportunities[0].mass.preferred_sites>0 for d in with_.decisions[1:]))
