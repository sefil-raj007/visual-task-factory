"""Benchmark runner, suite persistence, and diagnostic analytics engine."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from vtf.evaluators.base import ModelAdapter
from vtf.generators import ALL_CATEGORIES, ALL_DIFFICULTIES, generate_suite
from vtf.models import Difficulty, VerificationResult, VisualTask
from vtf.perturbations import PerturbationType
from vtf.verifier import Verifier


class BenchmarkRunner:
    """Orchestrates synthetic suite generation, model evaluation, and diagnostic reporting."""

    def __init__(self, verifier: Verifier | None = None) -> None:
        self.verifier = verifier or Verifier()

    @staticmethod
    def create_suite(
        output_dir: Path,
        categories: list[str] | tuple[str, ...] = ALL_CATEGORIES,
        difficulties: list[Difficulty] | tuple[Difficulty, ...] = ALL_DIFFICULTIES,
        tasks_per_bucket: int = 2,
        base_seed: int = 100,
        perturbation: PerturbationType = "none",
    ) -> list[VisualTask]:
        images_dir = output_dir / "images"
        tasks = generate_suite(
            output_dir=images_dir,
            categories=categories,
            difficulties=difficulties,
            tasks_per_bucket=tasks_per_bucket,
            base_seed=base_seed,
            perturbation=perturbation,
        )
        manifest_path = output_dir / "suite_manifest.json"
        output_dir.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps([t.to_dict() for t in tasks], indent=2),
            encoding="utf-8",
        )
        return tasks

    @staticmethod
    def load_suite(manifest_path: Path) -> list[VisualTask]:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return [VisualTask.from_dict(item) for item in data]

    def evaluate(
        self,
        tasks: list[VisualTask],
        adapters: list[ModelAdapter],
        output_path: Path | None = None,
    ) -> dict[str, Any]:
        results: list[VerificationResult] = []
        for adapter in adapters:
            for task in tasks:
                pred = adapter.predict(task)
                ver = self.verifier.verify(task, pred)
                results.append(ver)

        summary = self.summarize(results)
        payload = {
            "task_count": len(tasks),
            "models": [a.name for a in adapters],
            "summary": summary,
            "results": [r.to_dict() for r in results],
        }
        if output_path is not None:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload

    @staticmethod
    def summarize(results: list[VerificationResult]) -> dict[str, Any]:
        by_model: dict[str, list[VerificationResult]] = defaultdict(list)
        for r in results:
            by_model[r.model_name].append(r)

        leaderboard: list[dict[str, Any]] = []
        category_matrix: list[dict[str, Any]] = []
        difficulty_matrix: list[dict[str, Any]] = []
        heatmap_matrix: list[dict[str, Any]] = []
        error_breakdown: list[dict[str, Any]] = []

        for model_name, items in by_model.items():
            total = len(items)
            passed = sum(1 for x in items if x.is_correct)
            avg_lat = sum(x.latency_ms for x in items) / max(total, 1)

            cat_scores: dict[str, list[bool]] = defaultdict(list)
            diff_scores: dict[str, list[bool]] = defaultdict(list)
            cat_diff_scores: dict[tuple[str, str], list[bool]] = defaultdict(list)
            errors = Counter()

            for x in items:
                cat_scores[x.category].append(x.is_correct)
                diff_scores[x.difficulty].append(x.is_correct)
                cat_diff_scores[(x.category, x.difficulty)].append(x.is_correct)
                if not x.is_correct:
                    errors[x.error_type] += 1

            cat_acc = {
                c: round(100.0 * sum(vals) / len(vals), 1) for c, vals in cat_scores.items()
            }
            weakest_cat = min(cat_acc, key=cat_acc.get) if cat_acc else "n/a"

            leaderboard.append(
                {
                    "model": model_name,
                    "accuracy_pct": round(100.0 * passed / max(total, 1), 1),
                    "passed": passed,
                    "total": total,
                    "avg_latency_ms": round(avg_lat, 1),
                    "weakest_category": weakest_cat,
                }
            )

            for cat, vals in sorted(cat_scores.items()):
                category_matrix.append(
                    {
                        "model": model_name,
                        "category": cat,
                        "accuracy_pct": round(100.0 * sum(vals) / len(vals), 1),
                        "passed": sum(vals),
                        "total": len(vals),
                    }
                )

            for diff in ALL_DIFFICULTIES:
                vals = diff_scores.get(diff, [])
                if vals:
                    difficulty_matrix.append(
                        {
                            "model": model_name,
                            "difficulty": diff,
                            "accuracy_pct": round(100.0 * sum(vals) / len(vals), 1),
                            "passed": sum(vals),
                            "total": len(vals),
                        }
                    )

            for (cat, diff), vals in sorted(cat_diff_scores.items()):
                heatmap_matrix.append(
                    {
                        "model": model_name,
                        "category": cat,
                        "difficulty": diff,
                        "accuracy_pct": round(100.0 * sum(vals) / len(vals), 1),
                        "passed": sum(vals),
                        "total": len(vals),
                    }
                )

            for err_type, count in errors.most_common():
                error_breakdown.append(
                    {
                        "model": model_name,
                        "error_type": err_type,
                        "count": count,
                    }
                )

        leaderboard.sort(key=lambda row: row["accuracy_pct"], reverse=True)
        return {
            "leaderboard": leaderboard,
            "category_matrix": category_matrix,
            "difficulty_matrix": difficulty_matrix,
            "heatmap_matrix": heatmap_matrix,
            "error_breakdown": error_breakdown,
        }
