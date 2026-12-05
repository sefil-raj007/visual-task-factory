"""Deterministic diagnostic VLM profiles for offline benchmark demonstrations."""

from __future__ import annotations

import hashlib
import random
import time

from vtf.evaluators.base import ModelAdapter
from vtf.generators.base import NAMED_COLORS
from vtf.models import ModelPrediction, VisualTask

PROFILES: dict[str, dict[str, dict[str, float]]] = {
    "sim-vlm-frontier": {
        "charts": {"easy": 0.98, "medium": 0.90, "hard": 0.72},
        "spatial": {"easy": 0.95, "medium": 0.80, "hard": 0.58},
        "counting": {"easy": 0.94, "medium": 0.78, "hard": 0.52},
        "instruments": {"easy": 0.92, "medium": 0.74, "hard": 0.45},
        "tables": {"easy": 0.98, "medium": 0.92, "hard": 0.80},
        "comparison": {"easy": 0.90, "medium": 0.72, "hard": 0.48},
    },
    "sim-vlm-compact": {
        "charts": {"easy": 0.88, "medium": 0.68, "hard": 0.42},
        "spatial": {"easy": 0.76, "medium": 0.50, "hard": 0.28},
        "counting": {"easy": 0.80, "medium": 0.52, "hard": 0.24},
        "instruments": {"easy": 0.72, "medium": 0.44, "hard": 0.20},
        "tables": {"easy": 0.90, "medium": 0.72, "hard": 0.48},
        "comparison": {"easy": 0.70, "medium": 0.42, "hard": 0.22},
    },
}


class SimulatedVLMProfileAdapter(ModelAdapter):
    """Simulates realistic multimodal VLM strengths/weaknesses for repeatable testing."""

    def __init__(self, profile_name: str = "sim-vlm-frontier") -> None:
        if profile_name not in PROFILES:
            raise ValueError(f"Unknown profile '{profile_name}'. Choose from {list(PROFILES)}")
        self.name = profile_name
        self.profile = PROFILES[profile_name]
        self.description = (
            "Reproducible diagnostic VLM profile modeling realistic accuracy curves across "
            "difficulty tiers and visual failure modes (counting drift, clock minute offset, occlusion)."
        )

    def predict(self, task: VisualTask) -> ModelPrediction:
        t0 = time.perf_counter()
        seed_val = int(
            hashlib.sha256(f"{self.name}:{task.task_id}".encode()).hexdigest()[:12], 16
        )
        rng = random.Random(seed_val)
        p_correct = self.profile[task.category][task.difficulty]
        pert = task.spec.get("perturbation", "none")
        pert_penalty = {
            "none": 0.0,
            "mild_blur": 0.08,
            "jpeg_artifacts": 0.06,
            "slight_tilt": 0.10,
            "low_contrast": 0.12,
            "combined_stress": 0.22,
        }.get(pert, 0.0)
        p_correct = max(0.05, p_correct - pert_penalty)
        succeeds = rng.random() < p_correct

        gt = task.ground_truth
        if succeeds:
            raw = self._format_correct(task, rng)
        else:
            raw = self._synthesize_realistic_error(task, rng)

        # Deterministic simulated inference latency (ms)
        sim_latency = (180.0 if "compact" in self.name else 420.0) + rng.uniform(15.0, 95.0)
        _ = time.perf_counter() - t0
        return ModelPrediction(
            task_id=task.task_id,
            model_name=self.name,
            raw_response=raw,
            latency_ms=round(sim_latency, 1),
            metadata={"mode": "simulated_diagnostic_profile"},
        )

    @staticmethod
    def _format_correct(task: VisualTask, rng: random.Random) -> str:
        ans = task.ground_truth.answer
        if rng.random() < 0.75:
            return ans
        return f"Based on the image, the answer is {ans}."

    @staticmethod
    def _synthesize_realistic_error(task: VisualTask, rng: random.Random) -> str:
        gt = task.ground_truth
        if gt.answer_type == "numeric":
            val = int(float(gt.answer))
            if task.category == "counting":
                delta = rng.choice([-2, -1, 1, 2])
                return str(max(0, val + delta))
            if task.category == "instruments":
                delta = rng.choice([-12, -8, 8, 12])
                return str(max(0, val + delta))
            delta = rng.choice([-7, -4, 4, 9])
            return str(max(0, val + delta))

        if gt.answer_type == "time_hhmm":
            h, m = (int(x) for x in gt.answer.split(":"))
            if rng.random() < 0.45:
                # Classic hour-hand confusion
                h = (h % 12) + 1
            else:
                # Classic minute-tick drift
                m = (m + rng.choice([-10, -5, 5, 10])) % 60
            return f"{h:02d}:{m:02d}"

        if task.category == "comparison":
            return f"R{rng.randint(1, 4)}C{rng.randint(1, 4)}"

        if task.category == "spatial":
            colors = [c for c in NAMED_COLORS if c != gt.answer.lower()]
            return rng.choice(colors)

        # Chart label confusion — pick a distractor label from spec if available
        labels = task.spec.get("labels") or task.spec.get("x") or ["Beta", "Gamma", "Delta"]
        others = [lbl for lbl in labels if str(lbl).lower() != gt.answer.lower()]
        return str(rng.choice(others)) if others else "Beta"
