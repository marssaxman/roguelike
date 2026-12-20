from collections import Counter
from dataclasses import replace
from unittest import TestCase

from furnishing import assess_activities, furnish_room, InventorySettings, Kind, Placement, Site
from furnishing.assemblies import AssemblyKind, AssemblySite, build_assembly, feasible_assembly, potential_seats, OfferingKind
from furnishing.circulation import endpoints, ordinary_network
from furnishing.geometry import Pose, RectSite, RoomAccess, SizedOffering, interaction_tiles, legal_rectangular_sites, occupied_tiles
from furnishing.inventory import InventoryDecision, decision_weights, feasible, local_floor
from furnishing.use import chair_approachable
from tower_lab_model import Geometry, ObservedDecision, Playback, Settings, alternative_frame, prepare_geometry, run_generation


class AssemblyTests(TestCase):
    def test_exact_first_seat_probe_and_no_bare_desk_substitution(self) -> None:
        g = prepare_geometry(Settings(scenario="narrow"))
        small = RoomAccess(g.floor,g.floor.analysis.rooms[2],())
        self.assertTrue(feasible(small,Kind.DESK,lambda:None))
        self.assertFalse(feasible_assembly(small,AssemblyKind.WRITING_STATION,lambda:None))
        spec = InventorySettings((0,0,0,1))
        choice = decision_weights(g.floor,2,(),spec,0,lambda:None)
        station = next(d for d in choice.demands if d.kind is AssemblyKind.WRITING_STATION)
        self.assertEqual(station.exclusion,"no legal assembly")
        self.assertEqual(station.probability,0.)
        layout,_ = furnish_room(g.floor,2,spec)
        self.assertNotIn(Kind.DESK,[p.offering.kind for p in layout.placements])
        # Compare the inexpensive potential-seat proof with explicit legal chair placement
        # and an unconditional ordinary flood for every 1×3 table pose in the narrow room.
        floor = local_floor(g.floor,1)
        room = floor.analysis.rooms[1]
        item = SizedOffering(1,Kind.WORKTABLE,(1,3))
        for site in legal_rectangular_sites(floor,item,(),room_id=1):
            state = RoomAccess(floor,room,(Placement(item,site),))
            clear = room.tiles - occupied_tiles(site)
            brute = set()
            for point in interaction_tiles(site):
                seat = state.inspect(Kind.CHAIR,point,Pose())
                if isinstance(seat,Site):
                    network = ordinary_network(endpoints(floor,room),clear-{point})
                    if chair_approachable(point,network.reached):
                        brute.add(point)
            self.assertEqual(potential_seats(floor,1,site,frozenset()),brute)


    def test_assembly_playback_atomic_and_acquisition_counts(self) -> None:
        settings = Settings(scenario="narrow",activities=(0,1,0,0),
                            inventory_seed=29)
        geoms: list[Geometry] = []
        frames: list[ObservedDecision] = []
        trace: list[InventoryDecision] = []
        layout = run_generation(settings,geoms.append,frames.append,on_inventory=trace.append)
        assert layout is not None
        self.assertEqual(len(frames),1)
        first = trace[0]
        assert first.assembly is not None
        self.assertEqual(first.selected,AssemblyKind.DINING_SET)
        self.assertGreaterEqual(first.assembly.achieved,1)
        self.assertEqual(len(first.members),first.assembly.achieved+1)
        terminal = trace[-1]
        chair = next(d for d in terminal.demands if d.kind is Kind.CHAIR)
        dining = next(d for d in terminal.demands if d.kind is AssemblyKind.DINING_SET)
        self.assertEqual(chair.count,0)
        self.assertEqual(chair.induced-chair.satisfied,0.)
        self.assertEqual(dining.count,1)
        self.assertEqual(dining.divisor,3.5)
        p = Playback(geoms[0],frames,inventory_history=trace)
        self.assertEqual(p.placements,())
        realized = p.realized_activities()
        assert realized is not None
        self.assertEqual(realized.dining_seats,0)
        selected = frames[0].decision.selected
        assert isinstance(selected,AssemblySite)
        orientation = frames[0].poses.index(selected.site.pose) if isinstance(selected.site,RectSite) else 0
        self.assertEqual(p.explain(selected.site.position,orientation),selected)
        alternative = alternative_frame(geoms[0],(),frames[0],(1,1))
        self.assertEqual(alternative.assembly,first)
        self.assertAlmostEqual(float(alternative.values[:,4].sum()),1.)
        p.step(1)
        self.assertEqual(p.placements,layout.placements)
        realized = p.realized_activities()
        assert realized is not None
        self.assertEqual(realized.dining_seats,first.assembly.achieved)
        p.step(-1)
        self.assertEqual(p.placements,())
        other,stop = furnish_room(geoms[0].floor,1,geoms[0].settings.inventory_settings)
        self.assertEqual(other,layout)
        self.assertEqual(stop,terminal)


    def test_writing_station_independent_measurement_and_moved_chair(self) -> None:
        g = prepare_geometry(Settings(scenario="equal-rectangle"))
        floor = local_floor(g.floor,1)
        layout,info,_,_ = build_assembly(floor,1,AssemblyKind.WRITING_STATION,(),1,47,0,0.,
                                        lambda:None,False)
        desk,chair = layout.placements
        self.assertEqual(info.achieved,1)
        self.assertEqual(chair.site.position,desk.site.working_face)
        actual = assess_activities(floor,1,layout.placements)
        # Reconstruct from ordinary physical placement calls, without acquisition or assembly provenance.
        room = floor.analysis.rooms[1]
        independent: list[Placement] = []
        for p in layout.placements:
            site = RoomAccess(floor,room,independent).inspect(p.offering.kind,p.site.position,Pose())
            assert isinstance(site,Site)
            independent.append(Placement(SizedOffering(p.offering.id,p.offering.kind),site))
        self.assertEqual(actual,assess_activities(floor,1,independent))
        far = next(s for point in sorted(room.tiles) if point!=desk.site.working_face
                   and isinstance(s:=RoomAccess(floor,room,(desk,)).inspect(Kind.CHAIR,point,Pose()),Site))
        moved = assess_activities(floor,1,(desk,replace(chair,site=far)))
        removed = assess_activities(floor,1,(desk,))
        self.assertEqual(moved.writing_seats,0)
        self.assertEqual(moved.scores,removed.scores)
        self.assertEqual(actual.writing_seats,1)
        self.assertEqual(actual,assess_activities(floor,1,(desk,chair)))
