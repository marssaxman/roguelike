"""Small deterministic fixtures. The full independent replay lives in verify.py."""
from __future__ import annotations

from random import Random
from unittest import TestCase

from cases import STRESS, prescribed
from furnishing import FurnishedFloor, Kind, Pose, furnish_assigned_room
from furnishing_checks import audit
from gallery import Compositor, stress_scene
from layout import (
    Catalogue, MODES, Pressure, Work, edge_masks, generate, group_items, pack_room, territories, unpack_room,
)
from measure import run_case
from metrics import evaluate, inventory, navigation
from sdl_support import software_video


class LayoutTests(TestCase):
    def test_control_and_experimental_determinism(self) -> None:
        for case in (STRESS[0],STRESS[7],STRESS[9],STRESS[10],STRESS[11],STRESS[13]):
            _, floor = case.build()
            control = furnish_assigned_room(floor,1,case.demand,case.seed)
            for mode in MODES:
                with self.subTest(case=case.name,mode=mode):
                    first, _ = generate(floor,1,case.demand,case.seed,mode)
                    second, _ = generate(floor,1,case.demand,case.seed,mode,observe=True)
                    self.assertEqual(first,second)
                    self.assertEqual(first,unpack_room(pack_room(first)))
                    audit(FurnishedFloor(floor,{1:first}))
                    if mode=="A":
                        self.assertEqual(first,control)
                    fixed,_=generate(floor,1,case.demand,case.seed,mode,fixed=control)
                    self.assertEqual(inventory(control),inventory(fixed))
                    audit(FurnishedFloor(floor,{1:fixed}))

    def test_pressure_rewards_clearance_in_a_rectangle(self) -> None:
        _,floor=STRESS[18].build()
        cat=Catalogue(floor,floor.analysis.rooms[1],"B",Work())
        field=Pressure(cat,[])
        pose=Pose(4,2)
        def value(x:int,y:int) -> float:
            return field.value(Kind.WORKTABLE,pose,edge_masks(cat,(x,y),pose))
        self.assertGreater(value(8,7),value(3,4))
        self.assertAlmostEqual(value(5,7),value(12,7))

    def test_split_covers_irregular_interior_once(self) -> None:
        _,floor=STRESS[10].build()
        work=Work()
        cat=Catalogue(floor,floor.analysis.rooms[1],"C",work)
        case=STRESS[18]
        _,rect=case.build()
        room=prescribed(case,rect)
        assert room is not None
        groups=group_items(room.placements,room.assemblies)
        parts=territories(cat,groups,work)
        self.assertEqual(work.splits,1)
        a,b=parts.values()
        self.assertFalse(a.cells & b.cells)
        self.assertEqual(a.cells | b.cells,cat.room.tiles)

    def test_awkward_arrangement_can_be_repaired_without_changing_possessions(self) -> None:
        case=STRESS[18]
        _,floor=case.build()
        control=prescribed(case,floor)
        assert control is not None
        result,work=generate(floor,1,case.demand,case.seed,"D",fixed=control,observe=True)
        self.assertGreater(work.accepted,0)
        self.assertEqual(inventory(control),inventory(result))
        self.assertEqual(evaluate(floor,control)["touch"],1)
        self.assertEqual(evaluate(floor,result)["touch"],0)
        audit(FurnishedFloor(floor,{1:result}))

    def test_room_with_no_demand_is_preserved(self) -> None:
        _,floor=STRESS[0].build()
        for mode in MODES:
            room,_=generate(floor,1,(0.,)*8,55,mode)
            self.assertFalse(room.placements)
            self.assertEqual(room.stop_reason,"no feasible demand")

    def test_new_bottleneck_distinguished_from_existing_neck(self) -> None:
        tiles={(x,y) for x in range(5) for y in range(3)}
        required={(0,1),(4,1)}
        clear=tiles-{(2,0),(2,2)}
        # Both flanking cells and the neck are required on every path.
        self.assertEqual(navigation(tiles,clear,required)["new_cuts"],3)
        self.assertEqual(navigation(clear,clear,required)["new_cuts"],0)

    def test_headless_rasters_are_blind_and_framed(self) -> None:
        matched=[run_case(STRESS[1],mode) for mode in MODES]
        scene=stress_scene(1,matched)
        with software_video():
            renderer=Compositor()
            try:
                card,meta=renderer.render(scene,Random(11),"S")
                self.assertEqual(set(card),{"id","views","w","h","protected"})
                self.assertEqual(len(card["views"]),4)
                self.assertEqual(sorted(meta["order"]),list(MODES))
                self.assertEqual((card["w"],card["h"]),(5,9))
            finally:
                renderer.art.release_textures()
