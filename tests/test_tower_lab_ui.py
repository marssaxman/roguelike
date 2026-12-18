"""Exercise Tower Lab's SDL UI with a software renderer."""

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
