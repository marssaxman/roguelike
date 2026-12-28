from collections import Counter
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from furnishing.assessment import assess_activities
from furnishing import furnish_room, InventorySettings, Kind, Placement, Site
from furnishing.geometry import Pose, RoomAccess, SizedOffering
from furnishing.inventory import InventoryDecision, demand_weights
from tower_lab_model import Geometry, Playback, Settings, prepare_geometry, run_generation


class InventoryTests(TestCase):
    def test_locality_and_observed_replay(self) -> None:
        settings=Settings(scenario="narrow",activities=(1,.8,0,0),inventory_seed=47)
        geoms: list[Geometry]=[]
        trace: list[InventoryDecision]=[]
        observed=run_generation(settings,geoms.append,trace.append)
        assert observed is not None
        g=geoms[0]
        room=g.floor.analysis.rooms[2]
        state=RoomAccess(g.floor,room,())
        other=next(s for point in sorted(room.tiles) if isinstance(s:=state.inspect(Kind.CHAIR,point,Pose()),Site))
        unrelated=Placement(SizedOffering(999,Kind.CHAIR),other)
        independent,terminal=furnish_room(g.floor,1,g.settings.inventory_settings,initial=(unrelated,))
        self.assertEqual(independent,observed)
        self.assertEqual(terminal,trace[-1])
        frames=[event for event in trace if event.selected is not None]
        playback=Playback(g,frames,inventory_history=trace)
        for index,event in enumerate(frames):
            playback.seek(index)
            self.assertEqual(playback.current,event)
            self.assertIsInstance(playback.inspect(event.members[0].site.position),Site)
        playback.seek(len(frames))
        self.assertEqual(playback.placements,tuple(p for event in frames for p in event.members))
        self.assertEqual(playback.inventory_current,terminal)
        playback.finish(observed.placements)
        playback.step(1)
        self.assertEqual(playback.placements,observed.placements)
        self.assertIsNone(playback.inventory_current)

    def test_induced_desk_chair_and_independent_measurement(self) -> None:
        g=prepare_geometry(Settings(scenario="equal-rectangle"))
        room=g.floor.analysis.rooms[1]
        desk=RoomAccess(g.floor,room,()).inspect(Kind.DESK,(4,1),Pose())
        assert isinstance(desk,Site)
        table=Placement(SizedOffering(1,Kind.DESK),desk)
        state=RoomAccess(g.floor,room,(table,))
        chair=state.inspect(Kind.CHAIR,desk.working_face,Pose())
        far=state.inspect(Kind.CHAIR,(8,8),Pose())
        assert isinstance(chair,Site) and isinstance(far,Site)
        seated=Placement(SizedOffering(2,Kind.CHAIR),chair)
        stranded=replace(seated,site=far)
        self.assertEqual(assess_activities(g.floor,1,(table,seated)).writing_seats,1)
        self.assertEqual(assess_activities(g.floor,1,(table,stranded)).writing_seats,0)
        spec=InventorySettings((0,0,0,1))
        def chair_weight(placements: tuple[Placement,...]) -> float:
            demands,*_=demand_weights(g.floor,1,placements,spec,Counter(p.offering.kind for p in placements),frozenset())
            return next(d.weight for d in demands if d.kind is Kind.CHAIR)
        self.assertGreater(chair_weight((table,stranded)),chair_weight((table,seated)))
        self.assertEqual(chair_weight((table,seated)),0.)

    def test_positive_demand_can_stop_empty(self) -> None:
        g=prepare_geometry(Settings(scenario="cramped"))
        spec = InventorySettings((.1, .1, .1, .1))
        with patch("random.Random.random", return_value=.999):
            layout, stop = furnish_room(g.floor, 1, spec)
        self.assertFalse(layout.placements)
        self.assertEqual(stop.reason,"STOP drawn")
        self.assertGreater(stop.stop_probability,0.)
        self.assertLess(stop.stop_probability,1.)

