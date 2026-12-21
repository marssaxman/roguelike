from unittest import TestCase

from tower_lab_model import Settings, Viewport, run_generation
from furnishing import InventoryDecision


class TowerLabTests(TestCase):
    def test_cancellation_preserves_prefix(self) -> None:
        frames: list[InventoryDecision] = []
        result = run_generation(Settings(scenario="mixed", activities=(1,1,1,1)), lambda _: None, frames.append, lambda: len(frames) >= 2)
        self.assertIsNone(result)
        self.assertEqual(len(frames), 2)


    def test_viewport_pick_zoom_pan_resize(self) -> None:
        view = Viewport((10, 20, 800, 400), (12, 12, 33, 29))
        for zoom in (1, 2.25, .5):
            view.zoom = zoom
            view.pan_x, view.pan_y = 3.5, -7
            point = (22, 20)
            x, y, w, h = view.tile_rect(point)
            self.assertEqual(view.pick(x + w / 2, y + h / 2), point)
            view.zoom_at(x+w/2, y+h/2, 1.3)
            self.assertEqual(view.pick(x+w/2, y+h/2), point)
        view.rect = (0, 0, 560, 673)
        view.fit()
        x, y, w, h = view.tile_rect((12, 12))
        self.assertEqual(view.pick(x+w/2, y+h/2), (12, 12))
        self.assertIsNone(view.pick(-1, y))
