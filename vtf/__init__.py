"""Visual Task Factory (VTF) — Synthetic visual benchmark generation and verification."""

from vtf.generators import ALL_CATEGORIES, ALL_DIFFICULTIES, generate_suite, generate_task
from vtf.models import GroundTruth, ModelPrediction, VerificationResult, VisualTask
from vtf.runner import BenchmarkRunner
from vtf.verifier import Verifier

__all__ = [
    "ALL_CATEGORIES",
    "ALL_DIFFICULTIES",
    "BenchmarkRunner",
    "GroundTruth",
    "ModelPrediction",
    "VerificationResult",
    "Verifier",
    "VisualTask",
    "generate_suite",
    "generate_task",
]
