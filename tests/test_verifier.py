"""Unit tests for the independent deterministic Verifier."""

from __future__ import annotations

import unittest

from vtf.models import GroundTruth, ModelPrediction, VisualTask
from vtf.verifier import Verifier


def _make_task(category: str, answer: str, answer_type: str, tolerance: float = 0.0) -> VisualTask:
    return VisualTask(
        task_id="test_task_1",
        category=category,
        subtype="test_sub",
        difficulty="medium",
        seed=1,
        question="Test?",
        image_path="dummy.png",
        ground_truth=GroundTruth(answer=answer, answer_type=answer_type, tolerance=tolerance),
    )


class TestVerifier(unittest.TestCase):
    def setUp(self) -> None:
        self.verifier = Verifier()

    def test_exact_string_prose_extraction(self) -> None:
        task = _make_task("charts", "Epsilon", "exact_string")
        pred = ModelPrediction("test_task_1", "m", "The tallest bar in the chart is Epsilon.", 10.0)
        res = self.verifier.verify(task, pred)
        self.assertTrue(res.is_correct)
        self.assertEqual(res.error_type, "correct")

    def test_numeric_off_by_one_and_tolerance(self) -> None:
        task = _make_task("counting", "9", "numeric", tolerance=0.0)
        res_bad = self.verifier.verify(task, ModelPrediction("test_task_1", "m", "There are 8 circles.", 5.0))
        self.assertFalse(res_bad.is_correct)
        self.assertEqual(res_bad.error_type, "off_by_one")
        self.assertEqual(res_bad.numeric_error, 1.0)

        gauge_task = _make_task("instruments", "74", "numeric", tolerance=4.0)
        res_ok = self.verifier.verify(gauge_task, ModelPrediction("test_task_1", "m", "Answer: 77 PSI", 5.0))
        self.assertTrue(res_ok.is_correct)

    def test_time_hhmm_wraparound_and_minute_drift(self) -> None:
        task = _make_task("instruments", "12:01", "time_hhmm", tolerance=2.0)
        res_ok = self.verifier.verify(task, ModelPrediction("test_task_1", "m", "It reads 11:59.", 5.0))
        self.assertTrue(res_ok.is_correct)
        self.assertEqual(res_ok.numeric_error, 2.0)

        res_hour = self.verifier.verify(task, ModelPrediction("test_task_1", "m", "02:01", 5.0))
        self.assertFalse(res_hour.is_correct)
        self.assertEqual(res_hour.error_type, "time_hour_error")

    def test_spot_diff_coordinate_normalization(self) -> None:
        task = _make_task("comparison", "R3C2", "exact_string")
        res = self.verifier.verify(task, ModelPrediction("test_task_1", "m", "Panel B differs at R3, C2.", 5.0))
        self.assertTrue(res.is_correct)

    def test_refusal_detection(self) -> None:
        task = _make_task("spatial", "blue", "exact_string")
        res = self.verifier.verify(task, ModelPrediction("test_task_1", "m", "I cannot determine from the image.", 5.0))
        self.assertFalse(res.is_correct)
        self.assertEqual(res.error_type, "empty_or_refusal")


if __name__ == "__main__":
    unittest.main()
