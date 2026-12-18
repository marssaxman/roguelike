"""Tests for exact observable fields and independent playback."""

import unittest
from math import prod

import numpy as np

from furnishing_experiment import Condition, compare_conditions
from generation_seeds import GenerationSeeds, Stream
from tower_lab_model import Geometry, Layer, ObservedDecision, Playback, Settings, Viewport, run_generation


class TowerLabTest(unittest.TestCase):
    def test_observed_matches_unobserved_and_explains_every_candidate(self) -> None:
        for settings in (Settings(6, 9, Condition.AFFINITY),
                         Settings(42, 9, Condition.SPATIAL, .10, "reverse"),
                         Settings(6, 9, Condition.ARCHITECTURE, .05, "shuffled")):
            playback = Playback()
            def geometry_ready(geometry: Geometry) -> None:
                playback.geometry = geometry
            layout = run_generation(settings, geometry_ready, playback.history.append)
            assert layout is not None and playback.geometry is not None
            conditions = (Condition.ARCHITECTURE, Condition.AFFINITY, Condition.SPATIAL)
            comparison = compare_conditions(playback.geometry.floor,
                GenerationSeeds(settings.seed).rng(Stream.FURNISHING_EXPERIMENT, floor=settings.floor),
                conditions=conditions, density=settings.density, reverse=settings.order == "reverse",
                shuffled=settings.order == "shuffled")
            original = next(r.layout for r in comparison.results if r.condition == settings.condition)
            self.assertEqual(layout, original)
            for index, frame in enumerate(playback.history):
                playback.seek(index)
                self.assertEqual(playback.placements, tuple(
                    p for p in layout.placements if p.offering.id in
                    {d.draw.offering.id for d in layout.decisions[:index]}))
                self.assertEqual(frame.decision.candidate_count, len(frame.sites))
                self.assertEqual(int(np.count_nonzero(frame.rejected == 0)), len(frame.sites))
                if len(frame.sites):
                    self.assertAlmostEqual(float(frame.layer(Layer.PROBABILITY).sum()), 1.0)
                    self.assertAlmostEqual(float(frame.layer(Layer.WEIGHT).sum()), frame.decision.total_weight)
                    for i in (0, len(frame.sites) // 2, len(frame.sites) - 1):
                        score = playback.explain(frame.site_at(i).position)
                        assert score is not None
                        self.assertEqual(score.weight, frame.values[i, 3])
                        self.assertEqual(score.architectural_weight, frame.values[i, 0])
                        self.assertEqual(prod(influence.factor for influence in score.influences), frame.values[i, 1])
                        self.assertEqual(prod(influence.multiplier for influence in score.spatial_influences)
                                         if score.spatial_enabled else 1.0, frame.values[i, 2])
                        self.assertEqual(score.weight / frame.decision.total_weight, frame.values[i, 4])
                        self.assertEqual(score.site, frame.site_at(i))
                    assert frame.decision.selected is not None
                    selected = frame.index_at(frame.decision.selected.site.position)
                    assert selected is not None
                    self.assertEqual(frame.values[selected, 3], frame.decision.selected.weight)
            playback.seek(len(playback.history))
            self.assertIsNone(playback.current)
            self.assertEqual(playback.placements, layout.placements)
            playback.step(-1)
            self.assertIsNotNone(playback.current)
            playback.seek(-100)
            self.assertEqual(playback.placements, ())

    def test_cancellation_preserves_prefix(self) -> None:
        frames: list[ObservedDecision] = []
        result = run_generation(Settings(), lambda _: None, frames.append, lambda: len(frames) >= 2)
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

    def test_skips_and_reasons_are_observed(self) -> None:
        from floor_analysis import analyze_floor
        from furnishing_experiment import Draw, Kind, Offering, Rejection, generate_layout, prepare_floor
        from test_furnishing_experiment import rectangular_floor

        base = rectangular_floor(1, 1).build()
        base.entry = base.exit = (1, 1)
        floor = prepare_floor(analyze_floor(base))
        draws = (Draw(Offering(1, Kind.DESK), .75), Draw(Offering(2, Kind.CHAIR), .2))
        playback = Playback()
        result = generate_layout(floor, draws, observer=lambda d, c, r:
                                 playback.history.append(ObservedDecision.record(base.shape, d, c, r)))
        self.assertEqual(result.placements, ())
        for frame in playback.history:
            self.assertIsNone(frame.decision.selected)
            self.assertTrue(frame.decision.skip_reason)
            self.assertEqual(frame.rejected[1, 1], Rejection.LANDING)
            self.assertEqual(len(frame.layer(Layer.PROBABILITY)), 0)
        playback.seek(2)
        self.assertEqual(playback.placements, ())
        playback.step(-1)
        self.assertEqual(playback.current, playback.history[1])
