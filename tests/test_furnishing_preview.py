import os
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from unittest import TestCase


ROOT = Path(__file__).resolve().parents[1]


class FurnishingPreviewTests(TestCase):
    def _run(self, *args: str, hash_seed: str = "1", success: bool = True) -> str:
        result = subprocess.run(
            [sys.executable, "plan_demo.py", "--seed", "42", *args],
            cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": hash_seed},
            text=True, capture_output=True, timeout=30,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout
        self.assertNotEqual(result.returncode, 0)
        return result.stderr

    def test_blind_comparison_is_reproducible_and_has_a_constraint_overlay(self) -> None:
        args = ("--floor", "9", "--experiment", "--show-constraints")
        first = self._run(*args)
        self.assertEqual(first, self._run(*args, hash_seed="57"))
        self.assertIn("Map A", first)
        self.assertIn("Map B", first)
        self.assertIn("Reserved lane (both maps)", first)
        self.assertIn("Working faces in map A", first)
        self.assertIn("Working faces in map B", first)
        self.assertIn("11/11 placed", first)
        self.assertNotIn("affinities enabled", first)
        self.assertNotIn("architectural preferences alone", first)
        self.assertNotIn("Recipe:", first)

    def test_reversed_order_reveal_and_decision_inspection(self) -> None:
        revealed = self._run("--floor", "9", "--experiment", "--reverse-order", "--reveal", "--inspect", "A:3")
        self.assertIn("reversed offering order", revealed)
        self.assertIn("affinities enabled", revealed)
        self.assertIn("architectural preferences alone", revealed)
        self.assertIn("offering #3", revealed)
        self.assertIn("Selected site", revealed)
        self.assertIn("Competing site", revealed)
        self.assertIn("Working face on reserved lane", revealed)
        self.assertIn("Previously required working faces", revealed)

    def test_default_recipe_preview_including_summit(self) -> None:
        ordinary = self._run("--floor", "9", "--room", "2")
        self.assertIn("floor plan", ordinary)
        self.assertIn("Recipe:", ordinary)
        self.assertNotIn("Map A", ordinary)
        summit = self._run("--floor", "10")
        self.assertIn("ritual chamber", summit)
        self.assertIn("treasure room", summit)
        error = self._run("--floor", "10", "--experiment", success=False)
        self.assertIn("non-summit floors", error)

    def test_distances_reveal_explicit_and_unweighted_pairs(self) -> None:
        output = self._run("--floor", "9", "--experiment", "--distances")
        self.assertIn("affinities enabled", output)
        self.assertIn("Distances between working faces", output)
        self.assertIn("range #1 / desk #2 (explicit)", output)
        self.assertIn("range #1 / chair #9 (unweighted)", output)

    def test_blind_stats_matrix_and_identity(self) -> None:
        output = self._run("--floor", "9", "--experiment", "--stats", "--matrix", "--identify", "A:12,13", "--stack")
        self.assertIn("achieved occupancy", output)
        self.assertIn("Rooms by offering count", output)
        self.assertIn("directional nearest working-face distances", output)
        self.assertIn("Authored coarse affinities", output)
        self.assertNotIn("affinities enabled", output)

    def test_density_shuffled_preview(self) -> None:
        output = self._run("--floor", "9", "--experiment", "--density", "0.20", "--order", "shuffled")
        self.assertIn("Target density 20.0%, 49 offerings", output)
        self.assertIn("fully shuffled offering order", output)
        self.assertIn("achieved", output)
        self.assertEqual(output, self._run("--floor", "9", "--experiment", "--density", "0.20", "--order", "shuffled",
                                           hash_seed="57"))

    def test_blind_triple_replay_and_inspection(self) -> None:
        args = ("--floor", "9", "--experiment", "--conditions", "architecture,affinity,spatial", "--density", "0.05")
        first = self._run(*args)
        self.assertEqual(first, self._run(*args, hash_seed="57"))
        self.assertIn("Map C", first)
        self.assertNotIn("spatial preferences enabled", first)
        reveal = self._run(*args, "--inspect", "C:3")
        self.assertIn("spatial preferences enabled", reveal)
        self.assertIn("Map C — offering #3", reveal)

    def test_original_blind_replay_fingerprints(self) -> None:
        for args, digest in (
            (("--floor", "1"), "4c52a69ad3dac61bd7a74d544af0642b56415ecabe4c6e9ef61008a504ee441d"),
            (("--floor", "9"), "88c497c03d75b60079e296c0940ab9a4e3f8b99d60b7fbc085d8b9e884543db5"),
            (("--floor", "9", "--seed", "6"), "2021dd7b2bbfe24f6f33fc5c0757502ab0cc531b08a8cc0f0a7ff15b769d2f67"),
            (("--floor", "9", "--reverse-order"), "9edcdc6a7c424f7b1fdc19e866aea88c02d63fe218f5f43cdc8f30c67fd91d23"),
        ):
            with self.subTest(args=args):
                output = self._run("--experiment", *args)
                self.assertEqual(sha256(output.encode()).hexdigest(), digest)
                self.assertEqual(output, self._run("--experiment", *args, "--conditions", "architecture,affinity"))
