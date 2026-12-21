from dataclasses import replace
from unittest import TestCase

from furnishing import assess_activities, furnish_room, InventorySettings, Kind, Placement, Site
from furnishing.geometry import Pose, RoomAccess, SizedOffering
from furnishing.inventory import InventoryDecision, decision_weights, feasible
from furnishing.placement import size_weights
from tower_lab_model import Geometry, ObservedDecision, Playback, Settings, prepare_geometry, run_generation


class InventoryTests(TestCase):
    def test_locality_and_observed_replay(self) -> None:
        settings = Settings( scenario="narrow",
                            activities=(1,.8,0,0), inventory_seed=29)
        geoms: list[Geometry] = []
        frames: list[ObservedDecision] = []
        trace: list[InventoryDecision] = []
        observed = run_generation(settings,geoms.append,frames.append,on_inventory=trace.append)
        assert observed is not None
        g = geoms[0]
        # Place an earlier chair in a different room; even its offering ID is irrelevant.
        room = g.floor.analysis.rooms[2]
        state = RoomAccess(g.floor,room,())
        other = next(s for p in sorted(room.tiles)
                     if isinstance(s := state.inspect(Kind.CHAIR,p,Pose()),Site))
        unrelated = Placement(SizedOffering(999,Kind.CHAIR),other)
        independent, terminal = furnish_room(g.floor,1,g.settings.inventory_settings,
                                                   initial=(unrelated,))
        self.assertEqual(independent,observed)
        self.assertEqual(terminal,trace[-1])
        self.assertTrue(all(p.site.room_id == 1 for p in independent.placements))
        self.assertEqual(len(trace),len(frames)+1)
        playback = Playback(g,frames,inventory_history=trace)
        for index, frame in enumerate(frames):
            playback.seek(index)
            selected = frame.decision.selected
            assert selected is not None
            orientation = next(i for i,p in enumerate(frame.poses)
                               if isinstance(selected.site,Site) and
                               p == getattr(selected.site,"pose",Pose()))
            self.assertEqual(playback.explain(selected.site.position,orientation),selected)
            choices = frame.decision.size_choices
            if choices:
                weights = size_weights(choices)
                self.assertEqual([c.probability for c in choices],[w/sum(weights) for w in weights])
        playback.seek(len(frames))
        self.assertEqual(playback.placements,observed.placements)
        self.assertEqual(playback.inventory_current,terminal)


    def test_induced_desk_chair_and_independent_measurement(self) -> None:
        g = prepare_geometry(Settings(scenario="equal-rectangle"))
        room = g.floor.analysis.rooms[1]
        desk = RoomAccess(g.floor,room,()).inspect(Kind.DESK,(4,1),Pose())
        assert isinstance(desk,Site)
        table = Placement(SizedOffering(1,Kind.DESK),desk)
        state = RoomAccess(g.floor,room,(table,))
        chair = state.inspect(Kind.CHAIR,desk.working_face,Pose())
        far = state.inspect(Kind.CHAIR,(8,8),Pose())
        assert isinstance(chair,Site) and isinstance(far,Site)
        seated = Placement(SizedOffering(2,Kind.CHAIR),chair)
        stranded = replace(seated,site=far)
        use = assess_activities(g.floor,1,(table,seated))
        moved = assess_activities(g.floor,1,(table,stranded))
        removed = assess_activities(g.floor,1,(table,))
        self.assertEqual(use.writing_seats,1)
        self.assertEqual(moved.writing_seats,0)
        self.assertEqual(moved.scores,removed.scores)
        self.assertGreater(use.scores[3],removed.scores[3])
        self.assertEqual(use,assess_activities(g.floor,1,(table,seated)))
        spec = InventorySettings((0,0,0,1))
        def chair_weight(placements: tuple[Placement,...]) -> float:
            decision = decision_weights(g.floor,1,placements,spec,1,lambda:None)
            return next(d.weight for d in decision.demands if d.kind is Kind.CHAIR)
        self.assertGreater(chair_weight((table,stranded)),chair_weight((table,seated)))
        self.assertEqual(chair_weight((table,seated)),0.)


    def test_zero_vector_and_impossible_kinds(self) -> None:
        g = prepare_geometry(Settings(scenario="cramped"))
        layout, stop = furnish_room(g.floor, 1, InventorySettings((0, 0, 0, 0)))
        self.assertEqual(layout.placements, ())
        self.assertEqual(stop.reason, "no feasible demand")
        room = g.floor.analysis.rooms[1]
        # A dense, legal chair prefix consumes every possible remaining legal pose.
        placed: list[Placement] = []
        # Filling a pocket can make a previously rejected cut tile legal.
        while True:
            access = RoomAccess(g.floor, room, placed)
            for p in sorted(room.tiles - access.occupied.keys()):
                result = access.inspect(Kind.CHAIR, p, Pose())
                if isinstance(result, Site):
                    placed.append(Placement(SizedOffering(len(placed)+1, Kind.CHAIR), result))
                    break
            else:
                break
        state = RoomAccess(g.floor,room,placed)
        for kind in Kind:
            self.assertFalse(feasible(state,kind,lambda:None))
        _,stop = furnish_room(g.floor,1,InventorySettings(),initial=placed)
        self.assertEqual(stop.reason,"no feasible demand")


    def test_positive_demand_can_stop_empty(self) -> None:
        g = prepare_geometry(Settings(scenario="cramped"))
        spec = InventorySettings((.1,.1,.1,.1))
        # Pick a reproducible seed with an initial STOP draw for this low-demand vector.
        seed = next(seed for seed in range(100)
                    if decision_weights(g.floor,1,(),replace(spec,seed=seed),0,lambda:None).selected is None)
        layout,stop = furnish_room(g.floor,1,replace(spec,seed=seed))
        self.assertEqual(layout.placements,())
        self.assertEqual(stop.reason,"STOP drawn")
        self.assertGreater(stop.stop_probability,0.)
        self.assertLess(stop.stop_probability,1.)


    def test_actual_tower_room_locality(self) -> None:
        g = prepare_geometry(Settings(seed=42,floor=9,room_id=1))
        spec = InventorySettings((.3,.7,.5,.2),seed=11)
        baseline = furnish_room(g.floor,1,spec)
        elsewhere,_ = furnish_room(g.floor,3,InventorySettings((1,.8,0,0),seed=29))
        self.assertTrue(elsewhere.placements)
        self.assertEqual(baseline,furnish_room(g.floor,1,spec,initial=elsewhere.placements))
