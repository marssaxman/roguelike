from unittest import TestCase

from furnishing_circulation import CirculationRules, RoomCirculation, endpoints, ordinary_network
from furnishing_circulation_observations import summarize_circulation
from furnishing_experiment import Condition, Kind, Placement, Rejection, Site, _walk
from furnishing_geometry import Pose, RectSite, RejectedPose, RoomAccess, SizedOffering, occupied_tiles
from furnishing_rectangles import generate_rectangular_layout, size_weights
from furnishing_use import ordinary_use
from tower_lab_model import Geometry, Layer, ObservedDecision, Playback, Settings, prepare_experiment, run_generation


class CirculationTests(TestCase):
    def test_recommended_configuration_uses_new_floor_without_changing_baseline(self) -> None:
        baseline = Settings(seed=3, scenario="narrow", size_policy="geometry")
        settings = baseline.recommended()
        self.assertEqual(settings, Settings(seed=3, scenario="narrow", mode="prescribed",
                                            condition=Condition.SPATIAL, table_edges=True, alignment=True,
                                            size_policy="geometry", clearance=True, circulation=True,
                                            ordinary_policy="adaptive", intrinsic_size_floor=.05))
        self.assertEqual(baseline.intrinsic_size_floor, .25)
        self.assertEqual(baseline.ordinary_policy, "existing")
        self.assertEqual(settings.recommended(), settings)
        frames: list[ObservedDecision] = []
        layout = run_generation(settings, lambda _: None, frames.append)
        geometry, plan = prepare_experiment(settings)
        unobserved = generate_rectangular_layout(
            geometry.floor, plan.draws, condition=settings.condition, room_id=geometry.settings.room_id,
            table_edges=settings.table_edges, alignment=settings.alignment, rules=settings.rules,
            size_policy=settings.size_policy, initial=geometry.initial,
            circulation=settings.circulation_rules, intrinsic_size_floor=settings.intrinsic_size_floor)
        self.assertEqual(layout, unobserved)
        choices = next(frame.decision.size_choices for frame in frames if frame.decision.size_choices)
        weights = size_weights(choices, True, .05)
        self.assertEqual([choice.probability for choice in choices], [w / sum(weights) for w in weights])
        self.assertNotEqual(weights, size_weights(choices, True))

    def test_off_lane_branch_is_protected_in_both_new_modes(self) -> None:
        geometry,_ = prepare_experiment(Settings(scenario="three-endpoints"))
        floor = geometry.floor
        room = floor.analysis.rooms[1]
        neck = (4,5)
        self.assertNotIn(neck,floor.lane)
        self.assertNotIn(neck,endpoints(floor,room))
        old = RoomAccess(floor,room,()).inspect(Kind.CHAIR,neck,Pose())
        self.assertIsInstance(old,Site)
        for policy in ("strict","adaptive"):
            state = RoomAccess(floor,room,(),CirculationRules(policy))
            self.assertEqual(state.inspect(Kind.CHAIR,neck,Pose()),
                             RejectedPose(Rejection.BLOCKS_CIRCULATION,(4,6)))
            self.assertEqual(state.inspect(Kind.CHAIR,(4,6),Pose()),
                             RejectedPose(Rejection.CIRCULATION_ENDPOINT,(4,6)))
        side = floor.analysis.rooms[2]
        self.assertEqual(len(endpoints(floor,side)),1)
        self.assertIsInstance(RoomAccess(floor,side,(),CirculationRules("adaptive")).inspect(
            Kind.CHAIR,(3,8),Pose()),Site)

    def test_adaptive_can_reroute_entire_footprints_and_preserve_seating(self) -> None:
        geometry,_ = prepare_experiment(Settings(scenario="table-large"))
        floor = geometry.floor
        room = floor.analysis.rooms[1]
        strict = RoomAccess(floor,room,(),CirculationRules("strict"))
        adaptive = RoomAccess(floor,room,(),CirculationRules("adaptive"))
        point = (5,1)
        self.assertIn(point,floor.lane)
        self.assertEqual(strict.inspect(Kind.CHAIR,point,Pose()),RejectedPose(Rejection.FIXED_LANE,point))
        self.assertIsInstance(adaptive.inspect(Kind.CHAIR,point,Pose()),Site)
        self.assertIsInstance(adaptive.inspect(Kind.WORKTABLE,point,Pose(2,1)),RectSite)
        desk = adaptive.inspect(Kind.DESK,(5,5),Pose())
        assert isinstance(desk,Site)
        placed: tuple[Placement,...] = (Placement(SizedOffering(1,Kind.DESK),desk),)
        chair = RoomAccess(floor,room,placed,CirculationRules("adaptive")).inspect(Kind.CHAIR,desk.working_face,Pose())
        assert isinstance(chair,Site)
        placed += (Placement(SizedOffering(2,Kind.CHAIR),chair),)
        occupied = {p:item for item in placed for p in occupied_tiles(item.site)}
        network = ordinary_network(endpoints(floor,room),room.tiles-occupied.keys())
        use = ordinary_use(floor,placed[0],occupied,network.reached,network,{})
        self.assertTrue(network.connected)
        self.assertEqual(use.seated,frozenset({desk.working_face}))
        self.assertEqual(use.critical,frozenset())

    def test_shortcut_matches_unconditional_flood(self) -> None:
        geometry,_ = prepare_experiment(Settings(scenario="l-shaped"))
        floor=geometry.floor
        room=floor.analysis.rooms[1]
        for occupied in (frozenset(), frozenset({(2,2),(3,8),(7,10)})):
            state=RoomCirculation.prepare(floor,room,occupied,CirculationRules("adaptive"))
            self.assertFalse(state.invalid)
            for anchor in room.tiles:
                for pose in (Pose(),Pose(1,3),Pose(2,4)):
                    footprint=pose.footprint(anchor)
                    if not footprint <= state.network.clear:
                        continue
                    expected=state.network.endpoints - _walk(min(state.network.endpoints),state.network.clear-footprint)[0].keys()
                    self.assertEqual(bool(state.missing_after(footprint)),bool(expected))
            for tile in state.network.clear:
                critical=not state.network.endpoints.issubset(_walk(min(state.network.endpoints),state.network.clear-{tile})[0])
                self.assertEqual(state.network.critical(tile),critical)

    def test_observed_size_choice_and_actual_use_weights(self) -> None:
        settings=Settings(scenario="B-19-room10",floor=1,seed=42,size_policy="geometry",
                          clearance=True,circulation=True,openness=True,ordinary_policy="adaptive",use_conflicts=True)
        geoms: list[Geometry]=[]
        frames: list[ObservedDecision]=[]
        layout=run_generation(settings,geoms.append,frames.append)
        assert layout is not None
        geometry,plan=prepare_experiment(settings)
        unobserved=generate_rectangular_layout(geometry.floor,plan.draws,room_id=10,
                                               rules=settings.rules,circulation=settings.circulation_rules,
                                               size_policy="geometry",initial=geometry.initial)
        self.assertEqual(layout,unobserved)
        observed=frames[0]
        self.assertIsNotNone(observed.use_values)
        probabilities=[choice.probability for choice in observed.decision.size_choices]
        weights=size_weights(observed.decision.size_choices,True)
        self.assertEqual(probabilities,[w/sum(weights) for w in weights])
        self.assertNotEqual(weights,size_weights(observed.decision.size_choices,True,.05))
        playback=Playback(geoms[0],frames)
        for idx in range(len(observed.sites)):
            orientation=int(observed.orientation[idx]) if observed.orientation is not None else 0
            score=playback.explain(observed.site_at(idx).position,orientation)
            assert score is not None and score.space is not None
            self.assertAlmostEqual(score.weight,float(observed.values[idx,3]))
            self.assertAlmostEqual(score.space.use,float(observed.layer(Layer.IN_USE)[idx]))
        summary=summarize_circulation(geometry.floor,layout)
        self.assertFalse(summary["ordinary_missing"])
        self.assertGreater(summary["counts"]["ordinary_usable"],0)
