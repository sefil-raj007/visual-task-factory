"""Integration tests for BenchmarkRunner and built-in evaluators."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from vtf.evaluators import BUILTIN_ADAPTERS, build_adapter
from vtf.runner import BenchmarkRunner


class TestRunner(unittest.TestCase):
    def test_end_to_end_suite_generation_and_evaluation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            suite_dir = Path(tmp) / "suite"
            runner = BenchmarkRunner()
            tasks = runner.create_suite(
                output_dir=suite_dir,
                tasks_per_bucket=1,
                base_seed=123,
            )
            self.assertTrue((suite_dir / "suite_manifest.json").exists())
            reloaded = runner.load_suite(suite_dir / "suite_manifest.json")
            self.assertEqual(len(reloaded), len(tasks))

            adapters = [build_adapter(name) for name in BUILTIN_ADAPTERS]
            out_json = Path(tmp) / "results.json"
            report = runner.evaluate(reloaded, adapters, output_path=out_json)
            self.assertTrue(out_json.exists())
            self.assertEqual(len(report["summary"]["leaderboard"]), len(BUILTIN_ADAPTERS))
            self.assertEqual(len(report["results"]), len(reloaded) * len(BUILTIN_ADAPTERS))
            self.assertTrue(report["summary"]["heatmap_matrix"])

            # Heuristic CV pixel-diff solver should achieve strong accuracy on synthetic spot-the-difference
            comp_cv = [
                r
                for r in report["results"]
                if r["model_name"] == "heuristic-cv-baseline" and r["category"] == "comparison"
            ]
            self.assertTrue(all(r["is_correct"] for r in comp_cv), f"Expected pixel-diff CV to pass: {comp_cv}")


if __name__ == "__main__":
    unittest.main()
