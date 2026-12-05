"""Unit tests for all synthetic visual task generators."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from vtf.generators import ALL_CATEGORIES, ALL_DIFFICULTIES, GENERATORS, generate_suite, generate_task
from vtf.perturbations import ALL_PERTURBATIONS


class TestGenerators(unittest.TestCase):
    def test_every_category_subtype_difficulty_generates_valid_image_and_gt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            for cat in ALL_CATEGORIES:
                gen = GENERATORS[cat]
                for subtype in gen.subtypes:
                    for diff in ALL_DIFFICULTIES:
                        task = generate_task(cat, out_dir, difficulty=diff, seed=77, subtype=subtype)
                        img_path = Path(task.image_path)
                        self.assertTrue(img_path.exists(), f"Missing image for {task.task_id}")
                        with Image.open(img_path) as im:
                            self.assertGreater(im.width, 200)
                            self.assertGreater(im.height, 200)
                        self.assertTrue(task.question)
                        self.assertTrue(task.ground_truth.answer)

    def test_deterministic_seed_reproducibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            t1 = generate_task("charts", Path(tmp1), difficulty="hard", seed=999, subtype="bar_extrema")
            t2 = generate_task("charts", Path(tmp2), difficulty="hard", seed=999, subtype="bar_extrema")
            self.assertEqual(t1.task_id, t2.task_id)
            self.assertEqual(t1.ground_truth.answer, t2.ground_truth.answer)
            self.assertEqual(t1.question, t2.question)
            self.assertEqual(t1.spec, t2.spec)

    def test_generate_suite_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tasks = generate_suite(Path(tmp), tasks_per_bucket=2, base_seed=50)
            expected = len(ALL_CATEGORIES) * len(ALL_DIFFICULTIES) * 2
            self.assertEqual(len(tasks), expected)

    def test_visual_perturbations_apply_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            for pert in ALL_PERTURBATIONS:
                task = generate_task("charts", out_dir, difficulty="medium", seed=55, subtype="bar_extrema", perturbation=pert)
                img_path = Path(task.image_path)
                self.assertTrue(img_path.exists())
                with Image.open(img_path) as im:
                    self.assertGreater(im.width, 200)
                self.assertEqual(task.spec["perturbation"], pert)


if __name__ == "__main__":
    unittest.main()
