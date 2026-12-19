"""Exercise Tower Lab's SDL UI with a software renderer."""

from dataclasses import replace
from time import monotonic, sleep
from unittest import TestCase

import numpy as np
from tcod import lib
from tcod.event import KeyDown, KeySym, Modifier, MouseButton, MouseButtonDown, MouseButtonUp, MouseMotion, MouseWheel, Point, Scancode, TextInput
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from sdl_support import software_video
from furnishing_geometry import size_of
from tower_lab import Lab
from tower_lab_model import Layer, Settings
from tower_lab_view import Canvas, FieldScale, NEUTRAL, ZERO


class TowerLabUITest(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        video = software_video()
        video.__enter__()
        cls.addClassCleanup(video.__exit__, None, None, None)

    def test_graphical_controls_navigation_and_restart(self) -> None:
        window = new_window(1200, 800, flags=lib.SDL_WINDOW_HIDDEN | lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window, driver="software", vsync=0)
        app = Lab(window, Canvas(renderer), Settings(6, 9))

        def key(sym: KeySym) -> None:
            app.event(KeyDown(sym=sym, scancode=Scancode.UNKNOWN, mod=Modifier.NONE))

        def click(x: float, y: float) -> None:
            app.event(MouseButtonDown(position=Point(x, y), button=MouseButton.LEFT))
            app.event(MouseButtonUp(position=Point(x, y), button=MouseButton.LEFT))

        def wait_for_decisions(number: int, *, finished: bool = False) -> None:
            deadline = monotonic() + 20
            while len(app.playback.history) < number or (finished and app.finished is None):
                app.tick()
                if app.finished and app.finished.error:
                    self.fail(app.finished.error)
                if monotonic() > deadline:
                    self.fail("Generation did not publish the expected decisions.")
                sleep(.01)

        try:
            wait_for_decisions(11, finished=True)
            app.draw(present=False)
            first = renderer.read_pixels(format="RGB")
            self.assertGreater(int(np.count_nonzero(first)), 0)
            key(KeySym.RIGHT)
            self.assertEqual(app.playback.position, 1)
            app.draw(present=False)
            self.assertFalse(np.array_equal(first, renderer.read_pixels(format="RGB")))
            key(KeySym.LEFT)
            self.assertEqual(app.playback.position, 0)
            key(KeySym.SPACE)
            app.last_step = monotonic() - 1
            app.tick()
            self.assertEqual(app.playback.position, 1)
            key(KeySym.SPACE)
            self.assertFalse(app.playback.playing)
            key(KeySym.HOME)

            # Change layer via the real dropdown, retaining the history and position.
            history = tuple(app.playback.history)
            click(113, 187)
            app.draw(present=False)
            self.assertIsNotNone(app.menu)
            click(115, 187 + 18 + 30 * 3 + 15)
            self.assertEqual(app.layer, Layer.SPATIAL)
            self.assertEqual(tuple(app.playback.history), history)
            self.assertEqual(app.playback.position, 0)
            app.draw(present=False)
            assert app.view is not None and app.playback.current is not None
            point = app.playback.current.site_at(0).position
            x,y,w,h = app.view.tile_rect(point)
            center = Point(x+w/2,y+h/2)
            click(*center)
            self.assertEqual(app.selected, point)
            app.event(MouseWheel(x=0,y=2,flipped=False,position=center))
            self.assertGreater(app.view.zoom, 1)
            self.assertEqual(app.view.pick(*center), point)
            app.event(MouseButtonDown(position=center,button=MouseButton.RIGHT))
            app.event(MouseMotion(position=Point(center.x+20,center.y+10)))
            app.event(MouseButtonUp(position=Point(center.x+20,center.y+10),button=MouseButton.RIGHT))
            self.assertEqual(app.view.pick(center.x+20,center.y+10),point)
            window.size = (1010, 680)
            app.draw(present=False)
            self.assertEqual(renderer.output_size, (1010,680))
            key(KeySym.F)
            self.assertEqual(app.view.zoom,1)
            app.draw(present=False)

            key(KeySym.END)
            self.assertEqual(len(app.playback.placements), 11)
            key(KeySym.HOME)
            self.assertEqual(app.playback.position, 0)
            app.draw(present=False)
            x,y,w,h = app.timeline
            click(x+w*.5,y+h/2)
            self.assertEqual(app.playback.position, 6)
            app.draw(present=False)
            log_x,log_y,_,_ = app.log_rect
            expected = app.log_offset
            click(log_x+30,log_y+10)
            self.assertEqual(app.playback.position,expected)

            # Enter a new seed, then start the real large-floor worker and cancel a prefix.
            click(60,78)
            app.event(TextInput(text="42"))
            app.update_setting(floor=1)
            app.set_inventory(True)
            app.density_text = "20"
            app.regenerate()
            wait_for_decisions(2)
            app.draw(present=False)
            self.assertIsNone(app.finished)
            self.assertGreater(app.playback.geometry.total if app.playback.geometry else 0, 100)
            app.seek(1)
            app.cancel()
            wait_for_decisions(2, finished=True)
            assert app.finished is not None
            self.assertTrue(app.finished.cancelled)
            self.assertEqual(app.playback.position,1)
            self.assertGreaterEqual(len(app.playback.history),2)

            app.update_setting(floor=9)
            app.set_inventory(False)
            app.regenerate()
            wait_for_decisions(11,finished=True)
            self.assertEqual(app.playback.geometry.settings.seed if app.playback.geometry else None,42)
            self.assertEqual(app.playback.position,0)
        finally:
            app.shutdown()
            del app,renderer,window

    def test_multiplier_and_zero_colors(self) -> None:
        scale = FieldScale(Layer.AFFINITY,2)
        self.assertEqual(scale.color(1),NEUTRAL)
        self.assertEqual(scale.color(0),ZERO)
        self.assertNotEqual(scale.color(.2),scale.color(5))

    def test_rectangular_pose_preview_and_probe(self) -> None:
        from furnishing_experiment import Kind
        from furnishing_geometry import RejectedPose
        window = new_window(1200,800,flags=lib.SDL_WINDOW_HIDDEN|lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window,driver="software",vsync=0)
        app = Lab(window,Canvas(renderer),Settings(6,9,mode="prescribed",scenario="table-large"))
        try:
            deadline=monotonic()+20
            while app.finished is None:
                app.tick()
                if monotonic()>deadline:
                    self.fail("Rectangular worker did not complete.")
                sleep(.01)
            self.assertIsNone(app.finished.error)
            frame=app.playback.current
            assert frame is not None and frame.pose_rejected is not None
            self.assertEqual(len(frame.poses),2)
            points=np.argwhere((frame.pose_rejected[0]==0)&(frame.pose_rejected[1]!=0))
            point=tuple(map(int,points[0]))
            anchor=(point[0],point[1])
            app.selected=anchor
            app.set_orientation(0)
            app.draw(present=False)
            legal=renderer.read_pixels(format="RGB")
            app.set_orientation(1)
            self.assertIsInstance(app.playback.inspect(anchor,1),RejectedPose)
            app.draw(present=False)
            self.assertFalse(np.array_equal(legal,renderer.read_pixels(format="RGB")))
            app.run_probe(Kind.WORKTABLE,(2,8))
            assert app.probe is not None
            before=app.probe[2].poses
            app.seek(1)
            app.run_probe(Kind.WORKTABLE,(2,8))
            assert app.probe is not None
            self.assertLess(app.probe[2].poses,before)
            item=app.playback.objects[0]
            self.assertEqual(len(item.occupied),16)
            app.selected=item.occupied[-1]
            window.size=(1010,680)
            app.draw(present=False)
            self.assertTrue(any("Occupied: worktable #1" in text for text,_ in app.detail_lines()))
        finally:
            app.shutdown()
            del app,renderer,window

    def test_blind_case_reveal_preserves_history(self) -> None:
        window=new_window(1200,800,flags=lib.SDL_WINDOW_HIDDEN)
        renderer=new_renderer(window,driver="software",vsync=0)
        app=Lab(window,Canvas(renderer),Settings(6,9,mode="prescribed",scenario="table-large",blind_label="TEST"))
        try:
            deadline=monotonic()+20
            while app.finished is None:
                app.tick()
                if monotonic()>deadline:
                    self.fail("Blind case worker did not complete.")
                sleep(.01)
            self.assertFalse(app.revealed)
            self.assertEqual(app.layer,Layer.MAP)
            self.assertEqual(app.playback.position,len(app.playback.history))
            history=tuple(app.playback.history)
            app.draw(present=False)
            app.key(KeySym.HOME)
            self.assertEqual(app.playback.position,len(history))
            app.reveal_case()
            app.key(KeySym.HOME)
            self.assertTrue(app.revealed)
            self.assertEqual(app.playback.position,0)
            self.assertEqual(tuple(app.playback.history),history)
            app.draw(present=False)
        finally:
            app.shutdown()
            del app,renderer,window

    def test_space_layers_and_alternative_size_worker(self) -> None:
        window = new_window(1200,800,flags=lib.SDL_WINDOW_HIDDEN | lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window,driver="software",vsync=0)
        app = Lab(window, Canvas(renderer), Settings(seed=6,scenario="l-shaped",
                  clearance=True,circulation=True,openness=True,size_policy="geometry"))
        try:
            deadline=monotonic()+20
            while app.finished is None:
                self.assertLess(monotonic(),deadline)
                app.tick()
                sleep(.01)
            self.assertIsNone(app.finished.error)
            original=app.playback.actual_current
            assert original is not None
            app.draw(present=False)
            assert app.view is not None
            for layer in (Layer.CLEARANCE,Layer.CIRCULATION,Layer.OPENNESS,Layer.SPACE,
                          Layer.PATCH_LOSS,Layer.PATCH_VALUE):
                app.set_layer(layer)
                app.draw(present=False)
                self.assertIs(app.playback.actual_current,original)
            point=original.site_at(0).position
            app.selected=point
            app.overlays.add("Clearance")
            app.set_layer(Layer.PATCH_LOSS)
            app.draw(present=False)
            alt=next(choice.size for choice in original.decision.size_choices
                     if choice.size != size_of(original.decision.offering))
            app.inspect_size(alt)
            deadline=monotonic()+20
            while app.alternative_job is not None:
                self.assertLess(monotonic(),deadline)
                app.tick()
                sleep(.01)
            self.assertIsNotNone(app.playback.alternative)
            app.draw(present=False)
            self.assertEqual(app.playback.position,0)
            window.size=(1010,680)
            app.draw(present=False)
            app.seek(1)
            self.assertIsNone(app.playback.alternative)
            app.seek(0)
            app.inspect_size(alt)
            app.seek(1)
            self.assertIsNone(app.alternative_job)
            app.seek(len(app.playback.history))
            app.set_layer(Layer.PATCH_VALUE)
            app.draw(present=False)
            self.assertEqual(len(app.playback.placements),16)

            # A full-floor size sweep remains cancellable while its published prefix is inspectable.
            app.settings = replace(app.settings,seed=42,floor=1,scenario=None,room_id=None,mode="variable")
            app.seed_text = "42"
            app.use_density = True
            app.density_text = "10"
            app.regenerate()
            deadline=monotonic()+30
            while not app.playback.history and app.finished is None:
                self.assertLess(monotonic(),deadline)
                app.tick()
                sleep(.01)
            self.assertTrue(app.playback.history)
            app.seek(0)
            app.set_layer(Layer.CIRCULATION)
            app.draw(present=False)
            app.cancel()
            deadline=monotonic()+15
            while app.finished is None:
                self.assertLess(monotonic(),deadline)
                app.tick()
                sleep(.01)
            self.assertTrue(app.finished.cancelled)
            self.assertTrue(app.playback.history)
            app.draw(present=False)
        finally:
            app.shutdown()

    def test_ordinary_routes_and_in_use_alternative(self) -> None:
        window = new_window(1200,800,flags=lib.SDL_WINDOW_HIDDEN | lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window,driver="software",vsync=0)
        app = Lab(window, Canvas(renderer), Settings(seed=42,floor=1,scenario="B-19-room10",
                  clearance=True,circulation=True,openness=True,size_policy="geometry",
                  ordinary_policy="adaptive",use_conflicts=True))
        try:
            deadline=monotonic()+20
            while app.finished is None:
                self.assertLess(monotonic(),deadline)
                app.tick()
                sleep(.01)
            self.assertIsNone(app.finished.error)
            original=app.playback.actual_current
            assert original is not None and original.decision.selected is not None
            app.overlays.update(("Endpoints","Reachable","Routes","Bottlenecks","Use conflicts","Preview"))
            app.set_layer(Layer.IN_USE)
            app.selected=original.decision.selected.site.position
            app.draw(present=False)
            networks=app.playback.circulation_networks()
            self.assertTrue(networks[10].connected)
            preview=app.playback.candidate_circulation(app.selected)
            assert preview is not None
            self.assertTrue(preview[1].connected)
            app.inspect_size((1,8))
            deadline=monotonic()+20
            while app.alternative_job is not None:
                self.assertLess(monotonic(),deadline)
                app.tick()
                sleep(.01)
            self.assertIsNotNone(app.playback.alternative)
            app.draw(present=False)
            window.size=(1010,680)
            app.draw(present=False)
            app.seek(1)
            self.assertIsNone(app.playback.alternative)
            self.assertTrue(app.playback.circulation_networks()[10].connected)
            app.settings=replace(app.settings,scenario=None,room_id=None,mode="variable")
            app.seed_text="42"
            app.use_density=True
            app.density_text="10"
            app.regenerate()
            deadline=monotonic()+30
            while not app.playback.history and app.finished is None:
                self.assertLess(monotonic(),deadline)
                app.tick()
                sleep(.01)
            self.assertTrue(app.playback.history)
            app.cancel()
            deadline=monotonic()+20
            while app.finished is None:
                self.assertLess(monotonic(),deadline)
                app.tick()
                sleep(.01)
            self.assertTrue(app.finished.cancelled)
            self.assertTrue(app.playback.history)
            app.draw(present=False)
        finally:
            app.shutdown()

    def test_activity_inventory_controls_and_terminal_playback(self) -> None:
        window = new_window(1200,800,flags=lib.SDL_WINDOW_HIDDEN | lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window,driver="software",vsync=0)
        settings = Settings(mode="inventory",scenario="narrow",activities=(0,1,0,0),
                            inventory_condition="6C", inventory_seed=47)
        app = Lab(window,Canvas(renderer),settings)

        def finish() -> None:
            deadline = monotonic()+20
            while app.finished is None:
                app.tick()
                if monotonic() > deadline:
                    self.fail("Inventory worker did not finish")
                sleep(.01)
            self.assertIsNone(app.finished.error)

        try:
            finish()
            p = app.playback
            self.assertEqual(len(p.inventory_history),len(p.history)+1)
            assert p.inventory_current is not None
            self.assertEqual(p.inventory_current.selected,p.history[0].decision.offering.kind)
            app.draw(present=False)
            self.assertTrue(any("Intended / realized" in line for line,_ in app.detail_lines()))
            app.seek(len(p.history))
            self.assertIsNotNone(p.inventory_current)
            self.assertTrue(any("Stopped:" in line for line,_ in app.detail_lines()))
            self.assertGreater(len(p.placements),0)
            app.draw(present=False)
            app.edit("eating")
            app.text_input("0")
            app.regenerate()
            finish()
            self.assertEqual(app.playback.history,[])
            self.assertEqual(len(app.playback.inventory_history),1)
            app.draw(present=False)
            self.assertEqual(app.playback.inventory_history[0].reason,"no feasible demand")
            app.set_inventory_condition("6A")
            app.edit("cooking")
            app.text_input("1")
            app.edit("budget")
            app.text_input("25")
            app.edit("inventory_seed")
            app.text_input("29")
            app.regenerate()
            finish()
            self.assertEqual(app.settings.inventory_seed,29)
            self.assertEqual(app.playback.inventory_history[-1].budget,8)
            app.draw(present=False)
            window.size = (1010,680)
            app.draw(present=False)
        finally:
            app.shutdown()

    def test_assembly_inventory_atomic_playback_and_size_inspection(self) -> None:
        window = new_window(1200,800,flags=lib.SDL_WINDOW_HIDDEN | lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window,driver="software",vsync=0)
        app = Lab(window,Canvas(renderer),
                  Settings(mode="inventory",scenario="narrow",activities=(0,1,0,0),
                           inventory_condition="7AB",inventory_seed=11))
        try:
            deadline = monotonic()+20
            while app.finished is None:
                app.tick()
                if monotonic()>deadline:
                    self.fail("Assembly inventory worker did not finish")
                sleep(.01)
            self.assertIsNone(app.finished.error)
            p = app.playback
            self.assertEqual(len(p.history),1)
            assembly = p.history[0].assembly
            assert assembly is not None and assembly.assembly is not None
            self.assertGreater(len(assembly.members),1)
            self.assertEqual(p.placements,())
            app.draw(present=False)
            self.assertTrue(any("Assembly members" in line for line,_ in app.detail_lines()))
            self.assertTrue(any("Seats requested" in line for line,_ in app.detail_lines()))
            app.inspect_size((1,1))
            deadline = monotonic()+20
            while app.alternative_job is not None:
                app.tick()
                if monotonic()>deadline:
                    self.fail("Assembly alternative-size inspection did not finish")
                sleep(.01)
            self.assertIsNotNone(p.alternative)
            app.draw(present=False)
            app.seek(1)
            self.assertEqual(p.placements,assembly.members)
            self.assertTrue(any("Stopped:" in line for line,_ in app.detail_lines()))
            app.draw(present=False)
            app.seek(0)
            self.assertEqual(p.placements,())
            self.assertIsNone(p.alternative)
            window.size = (1010,680)
            app.draw(present=False)
        finally:
            app.shutdown()
