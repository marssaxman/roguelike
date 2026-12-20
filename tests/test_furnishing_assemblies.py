from collections import Counter
from dataclasses import replace
from unittest import TestCase

from furnishing_activities import assess_activities
from furnishing_assemblies import (
    AssemblyKind, AssemblySite, build_assembly, feasible_assembly, potential_seats,
)
from furnishing_circulation import endpoints, ordinary_network
from furnishing_circulation_observations import summarize_circulation
from furnishing_experiment import Kind, Placement, Site
from furnishing_geometry import Pose, RectSite, RoomAccess, SizedOffering, interaction_tiles, legal_rectangular_sites, occupied_tiles
from furnishing_inventory import (
    InventoryDecision, InventorySettings, OfferingDecision, OfferingKind, POLICY,
    decision_weights, feasible, generate_inventory, local_floor,
)
from furnishing_use import chair_approachable
from tower_lab_model import Geometry, ObservedDecision, Playback, Settings, alternative_frame, prepare_experiment, run_generation


class AssemblyTests(TestCase):
    def test_exact_first_seat_probe_and_no_bare_desk_substitution(self) -> None:
        g,_ = prepare_experiment(Settings(mode="inventory",scenario="narrow"))
        small = RoomAccess(g.floor,g.floor.analysis.rooms[2],(),POLICY)
        self.assertTrue(feasible(small,Kind.DESK,lambda:None))
        self.assertFalse(feasible_assembly(small,AssemblyKind.WRITING_STATION,lambda:None))
        spec = InventorySettings((0,0,0,1),condition="7A")
        choice = decision_weights(g.floor,2,(),spec,0,lambda:None)
        station = next(d for d in choice.demands if d.kind is AssemblyKind.WRITING_STATION)
        self.assertEqual(station.exclusion,"no legal assembly")
        self.assertEqual(station.probability,0.)
        layout,_ = generate_inventory(g.floor,2,spec)
        self.assertNotIn(Kind.DESK,[p.offering.kind for p in layout.placements])
        # Compare the inexpensive potential-seat proof with explicit legal chair placement
        # and an unconditional ordinary flood for every 1×3 table pose in the narrow room.
        floor = local_floor(g.floor,1)
        room = floor.analysis.rooms[1]
        item = SizedOffering(1,Kind.WORKTABLE,(1,3))
        for site in legal_rectangular_sites(floor,item,(),room_id=1,circulation=POLICY):
            state = RoomAccess(floor,room,(Placement(item,site),),POLICY)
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
        settings = Settings(mode="inventory",scenario="narrow",activities=(0,1,0,0),
                            inventory_seed=11,inventory_condition="7AB")
        geoms: list[Geometry] = []
        frames: list[ObservedDecision] = []
        trace: list[InventoryDecision] = []
        layout = run_generation(settings,geoms.append,frames.append,on_inventory=trace.append)
        assert layout is not None
        self.assertEqual(len(frames),1)
        first = trace[0]
        assert isinstance(first,OfferingDecision) and first.assembly is not None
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
        other,stop = generate_inventory(geoms[0].floor,1,geoms[0].settings.inventory_settings)
        self.assertEqual(other,layout)
        self.assertEqual(stop,terminal)

    def test_writing_station_independent_measurement_and_moved_chair(self) -> None:
        g,_ = prepare_experiment(Settings(mode="inventory",scenario="equal-rectangle"))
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
            site = RoomAccess(floor,room,independent,POLICY).inspect(p.offering.kind,p.site.position,Pose())
            assert isinstance(site,Site)
            independent.append(Placement(SizedOffering(p.offering.id,p.offering.kind),site))
        self.assertEqual(actual,assess_activities(floor,1,independent))
        far = next(s for point in sorted(room.tiles) if point!=desk.site.working_face
                   and isinstance(s:=RoomAccess(floor,room,(desk,),POLICY).inspect(Kind.CHAIR,point,Pose()),Site))
        moved = assess_activities(floor,1,(desk,replace(chair,site=far)))
        removed = assess_activities(floor,1,(desk,))
        self.assertEqual(moved.writing_seats,0)
        self.assertEqual(moved.scores,removed.scores)
        self.assertEqual(actual.writing_seats,1)
        self.assertEqual(actual,assess_activities(floor,1,(desk,chair)))

    def test_repetition_and_row_sums(self) -> None:
        g,_ = prepare_experiment(Settings(mode="inventory",scenario="cramped"))
        for a in ((1.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,1.,0.),(0.,0.,0.,1.)):
            control = decision_weights(g.floor,1,(),InventorySettings(a,condition="6C"),0,lambda:None)
            assembly = decision_weights(g.floor,1,(),InventorySettings(a,condition="7A"),0,lambda:None)
            self.assertAlmostEqual(sum(d.initial for d in control.demands),sum(d.initial for d in assembly.demands))
        counts: Counter[OfferingKind] = Counter({Kind.RANGE:1,Kind.BOOKCASE:1})
        spec = InventorySettings((1,0,1,0),condition="7B")
        choice = decision_weights(g.floor,1,(),spec,0,lambda:None,counts)
        range_demand = next(d for d in choice.demands if d.kind is Kind.RANGE)
        shelf_demand = next(d for d in choice.demands if d.kind is Kind.BOOKCASE)
        self.assertEqual(range_demand.weight,5/6)
        self.assertEqual(shelf_demand.weight,4/1.5)

    def test_actual_room_locality_and_ordinary_connectivity(self) -> None:
        g,_ = prepare_experiment(Settings(mode="inventory",seed=42,floor=9,room_id=1))
        spec = InventorySettings((0,0,0,1),seed=47,condition="7AB")
        first,stop = generate_inventory(g.floor,1,spec)
        elsewhere,_ = generate_inventory(g.floor,3,InventorySettings((1,.8,0,0),seed=29))
        self.assertTrue(elsewhere.placements)
        self.assertEqual((first,stop),generate_inventory(g.floor,1,spec,initial=elsewhere.placements))
        audit = summarize_circulation(g.floor,first)
        self.assertFalse(audit["mechanical_missing"])
        self.assertFalse(audit["ordinary_missing"])

    def test_worktable_matrix_sensitivity_keeps_row_totals_and_induction(self) -> None:
        g,_ = prepare_experiment(Settings(mode="inventory",scenario="cramped"))
        variants = (("7AB",1,1),("7AB-E0",0,1),("7AB-W0",1,0),("7AB-EW0",0,0))
        vectors = ((1.,0.,0.,0.),(0.,1.,0.,0.),(0.,0.,1.,0.),(0.,0.,0.,1.))
        for condition,eating,writing in variants:
            for i,vector in enumerate(vectors):
                baseline = decision_weights(g.floor,1,(),InventorySettings(vector,condition="7AB"),0,lambda:None)
                choice = decision_weights(g.floor,1,(),InventorySettings(vector,condition=condition),0,lambda:None)
                self.assertAlmostEqual(sum(d.initial for d in choice.demands),sum(d.initial for d in baseline.demands))
                table = next(d for d in choice.demands if d.kind is Kind.WORKTABLE)
                expected = (40/11,eating*8/(6+eating),0.,writing*10/(8+writing))
                self.assertAlmostEqual(table.initial,expected[i])
                if i in (0,2):
                    self.assertEqual(choice,baseline)
        # Removing both direct affinities must not disable worktables for mixed
        # cooking demand or unmet preparation demand induced by an existing range.
        mixed = decision_weights(g.floor,1,(),InventorySettings((1,1,0,1),condition="7AB-EW0"),
                                 0,lambda:None)
        table = next(d for d in mixed.demands if d.kind is Kind.WORKTABLE)
        self.assertGreater(table.probability,0.)
        item = SizedOffering(1,Kind.RANGE)
        source = next(site for site in legal_rectangular_sites(g.floor,item,(),room_id=1,circulation=POLICY)
                      if assess_activities(g.floor,1,(Placement(item,site),)).affordances.uses[1].standing)
        induced = decision_weights(g.floor,1,(Placement(item,source),),
                                   InventorySettings((0,1,0,0),condition="7AB-EW0"),1,lambda:None)
        table = next(d for d in induced.demands if d.kind is Kind.WORKTABLE)
        self.assertEqual(table.initial,0.)
        self.assertEqual(table.induced-table.satisfied,3.)
        self.assertGreater(table.probability,0.)
