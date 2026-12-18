import os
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
