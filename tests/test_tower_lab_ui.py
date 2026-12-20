from time import monotonic, sleep
from unittest import TestCase

import numpy as np
from tcod import lib
from tcod.event import KeyDown, KeySym, Modifier, MouseButton, MouseButtonDown, MouseButtonUp, MouseMotion, MouseWheel, Point, Scancode, TextInput
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

from sdl_support import software_video
from tower_lab import Lab
from tower_lab_model import Layer, Settings
from tower_lab_view import Canvas, FieldScale, NEUTRAL, ZERO


class TowerLabUITests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        video = software_video()
        video.__enter__()
        cls.addClassCleanup(video.__exit__, None, None, None)

    def test_navigation_and_worker_restart(self) -> None:
        window = new_window(1200, 800, flags=lib.SDL_WINDOW_HIDDEN | lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window, driver="software", vsync=0)
        app = Lab(window, Canvas(renderer), Settings(scenario="narrow", activities=(0, 1, 0, 0), inventory_seed=29))

        def key(sym: KeySym) -> None:
            app.event(KeyDown(sym=sym, scancode=Scancode.UNKNOWN, mod=Modifier.NONE))

        def click(x: float, y: float) -> None:
            app.event(MouseButtonDown(position=Point(x, y), button=MouseButton.LEFT))
            app.event(MouseButtonUp(position=Point(x, y), button=MouseButton.LEFT))

        def finish() -> None:
            deadline = monotonic() + 20
            while app.finished is None:
                app.tick()
                if monotonic() > deadline:
                    self.fail("Generation worker timed out")
                sleep(.01)
            self.assertIsNone(app.finished.error)

        try:
            finish()
            app.draw(present=False)
            before = renderer.read_pixels(format="RGB")
            self.assertGreater(int(np.count_nonzero(before)), 0)
            key(KeySym.RIGHT)
            self.assertEqual(app.playback.position, 1)
            app.draw(present=False)
            self.assertFalse(np.array_equal(before, renderer.read_pixels(format="RGB")))
            key(KeySym.LEFT)
            self.assertEqual(app.playback.position, 0)
            app.draw(present=False)

            history = tuple(app.playback.history)
            app.set_layer(Layer.CLEARANCE)
            app.draw(present=False)
            self.assertEqual(tuple(app.playback.history), history)
            assert app.view is not None and app.playback.current is not None
            point = app.playback.current.site_at(0).position
            x, y, w, h = app.view.tile_rect(point)
            center = Point(x + w/2, y + h/2)
            click(*center)
            self.assertEqual(app.selected, point)
            zoom = app.view.zoom
            app.event(MouseWheel(x=0, y=2, flipped=False, position=center))
            self.assertGreater(app.view.zoom, zoom)
            self.assertEqual(app.view.pick(*center), point)
            moved = Point(center.x+20, center.y+10)
            app.event(MouseButtonDown(position=center, button=MouseButton.RIGHT))
            app.event(MouseMotion(position=moved))
            app.event(MouseButtonUp(position=moved, button=MouseButton.RIGHT))
            self.assertEqual(app.view.pick(*moved), point)
            app.fit_floor()
            self.assertEqual(app.view.zoom, 1)
            key(KeySym.END)
            self.assertEqual(len(app.playback.placements), 5)
            key(KeySym.HOME)
            self.assertEqual(app.playback.placements, ())

            app.update_setting(floor=1)
            app.edit("seed")
            app.event(TextInput(text="42"))
            app.regenerate()
            app.cancel()
            finish()
            assert app.finished is not None
            self.assertTrue(app.finished.cancelled)

            app.update_setting(floor=9)
            app.edit("cooking")
            app.event(TextInput(text="1"))
            app.regenerate()
            finish()
            geometry = app.playback.geometry
            assert geometry is not None
            self.assertEqual(geometry.settings.seed, 42)
            self.assertEqual(geometry.settings.floor, 9)
            self.assertGreater(len(geometry.floor.analysis.rooms), 1)
            self.assertEqual(app.playback.position, 0)
            app.draw(present=False)
        finally:
            app.shutdown()

    def test_multiplier_and_zero_colors(self) -> None:
        scale = FieldScale(Layer.AFFINITY,2)
        self.assertEqual(scale.color(1),NEUTRAL)
        self.assertEqual(scale.color(0),ZERO)
        self.assertNotEqual(scale.color(.2),scale.color(5))


    def test_activity_inventory_controls_and_terminal_playback(self) -> None:
        window = new_window(1200,800,flags=lib.SDL_WINDOW_HIDDEN | lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window,driver="software",vsync=0)
        settings = Settings(scenario="narrow",activities=(0,1,0,0), inventory_seed=47)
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
            self.assertEqual(p.inventory_current,p.history[0].assembly)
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
            app.edit("cooking")
            app.text_input("1")
            app.edit("inventory_seed")
            app.text_input("29")
            app.regenerate()
            finish()
            self.assertEqual(app.settings.inventory_seed,29)
            app.draw(present=False)
            window.size = (1010,680)
            app.draw(present=False)
        finally:
            app.shutdown()


    def test_assembly_inventory_atomic_playback_and_size_inspection(self) -> None:
        window = new_window(1200,800,flags=lib.SDL_WINDOW_HIDDEN | lib.SDL_WINDOW_RESIZABLE)
        renderer = new_renderer(window,driver="software",vsync=0)
        app = Lab(window,Canvas(renderer),
                  Settings(scenario="narrow",activities=(0,1,0,0),inventory_seed=29))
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
