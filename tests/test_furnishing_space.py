from unittest import TestCase

from furnishing_experiment import Kind, Placement, Site
from furnishing_geometry import Pose, RoomAccess, RectSite, SizedOffering, occupied_tiles, size_of
from furnishing_rectangles import generate_rectangular_layout
from furnishing_space import RoomSpace, SpaceRules, clear_patches, clearance_quality
from furnishing_space_observations import largest_rectangle, summarize_space
from tower_lab_model import Geometry, Layer, ObservedDecision, Playback, Settings, alternative_frame, prepare_experiment, run_generation


class SpaceExperimentTests(TestCase):
    def test_patch_loss_agrees_with_exhaustive_nonrectangular_geometry(self) -> None:
        geometry, _ = prepare_experiment(Settings(scenario="l-shaped"))
        floor = geometry.floor
        room = floor.analysis.rooms[1]
        self.assertEqual(len(room.tiles), 95)
        state = RoomAccess(floor, room, ())
        context = RoomSpace(state, (), SpaceRules(True, True, True))
        before = len(clear_patches(room.tiles))
        for anchor in sorted(room.tiles):
            pose = Pose(2, 4)
            site = state.inspect(Kind.WORKTABLE, anchor, pose)
            if not isinstance(site, RectSite):
                continue
            item = Placement(SizedOffering(1, Kind.WORKTABLE, (2,4)),site)
            result = context.score(item,state.candidate_reached)
            self.assertEqual(result.patches_lost,before-len(clear_patches(room.tiles-occupied_tiles(site))))
            self.assertAlmostEqual(result.openness, 3 ** (-result.patches_lost/min(24,before)))
            self.assertGreater(result.factor,0)
        self.assertLess(largest_rectangle(room.tiles),len(room.tiles))

    def test_realized_seating_and_degradation(self) -> None:
        geometry, _ = prepare_experiment(Settings(scenario="table-large"))
        floor = geometry.floor
        room = floor.analysis.rooms[1]
        state = RoomAccess(floor,room,())
        table = state.inspect(Kind.WORKTABLE,(4,4),Pose())
        assert isinstance(table,RectSite)
        surface = Placement(SizedOffering(1,Kind.WORKTABLE),table)
        chair = Placement(SizedOffering(2,Kind.CHAIR),Site(1,(4,3),(4,3)))
        occupied = {p:item for item in (surface,chair) for p in occupied_tiles(item.site)}
        reached = room.tiles - occupied_tiles(table)
        self.assertEqual(clearance_quality(chair,(surface,chair),occupied,reached,room,floor.landings),1)
        state = RoomAccess(floor,room,(surface,chair))
        context = RoomSpace(state,(surface,chair),SpaceRules(clearance=True))
        site = state.inspect(Kind.DESK,(4,2),Pose())
        assert isinstance(site,Site)
        score = context.score(Placement(SizedOffering(3,Kind.DESK),site),state.candidate_reached)
        self.assertIn((2,1.,0.),score.quality_changes)

    def test_size_fields_and_replay(self) -> None:
        settings = Settings(seed=6,scenario="narrow",size_policy="geometry",clearance=True,circulation=True,openness=True)
        geometries: list[Geometry] = []
        frames: list[ObservedDecision] = []
        layout = run_generation(settings,geometries.append,frames.append)
        assert layout is not None
        geometry,plan = prepare_experiment(settings)
        unobserved = generate_rectangular_layout(geometry.floor,plan.draws,room_id=geometry.settings.room_id,
                                                rules=settings.rules,size_policy=settings.size_policy)
        self.assertEqual(layout,unobserved)
        playback = Playback(geometries[0],frames)
        playback.seek(1)
        frame = frames[1]
        choice = next(s for s in frame.decision.size_choices if s.size == size_of(frame.decision.offering))
        assert frame.space_values is not None and frame.decision.selected is not None
        self.assertAlmostEqual(sum(s.probability for s in frame.decision.size_choices),1)
        self.assertEqual(choice.poses,len(frame.sites))
        self.assertEqual(choice.anchors,frame.anchor_count)
        self.assertAlmostEqual(choice.maximum,float(frame.space_values[:,3].max()))
        self.assertAlmostEqual(choice.expected,float((frame.space_values[:,3]*frame.values[:,4]).sum()))
        for i in range(len(frame.sites)):
            site = frame.site_at(i)
            orientation = int(frame.orientation[i]) if frame.orientation is not None else 0
            explanation = playback.explain(site.position,orientation)
            assert explanation is not None and explanation.space is not None
            self.assertAlmostEqual(explanation.weight,float(frame.values[i,3]))
            self.assertAlmostEqual(explanation.space.factor,float(frame.layer(Layer.SPACE)[i]))
        alt = next(s for s in frame.decision.size_choices if s.size != choice.size)
        alternate = alternative_frame(geometry,playback.placements,frame,alt.size)
        self.assertEqual(alternate.anchor_count,alt.anchors)
        self.assertEqual(len(alternate.sites),alt.poses)
        playback.alternative = playback.position,alternate
        self.assertIs(playback.current,alternate)
        playback.step(1)
        self.assertEqual(playback.placements[:2],layout.placements[:2])
        self.assertIsNone(playback.alternative)
        summary = summarize_space(geometry.floor,layout)
        self.assertFalse(summary["rectangles"].missing_access)
        self.assertEqual(summary["new_area"],summary["selected_area"]-summary["missed_area"])

    def test_original_catalog_and_frozen_prefix(self) -> None:
        original, old_plan = prepare_experiment(Settings(seed=42,floor=9,mode="variable"))
        neutral = generate_rectangular_layout(original.floor,old_plan.draws)
        self.assertEqual(neutral,generate_rectangular_layout(original.floor,old_plan.draws,rules=SpaceRules()))
        geometry, plan = prepare_experiment(Settings(scenario="B-19-room10"))
        self.assertTrue(geometry.initial)
        self.assertEqual(len(plan.draws),1)
        self.assertEqual(plan.draws[0].offering.id,59)
        self.assertEqual(geometry.settings.room_id,10)
        self.assertEqual(Playback(geometry).placements,geometry.initial)
        self.assertTrue(any(p.offering.id==28 and p.site.room_id==10 for p in geometry.initial))
