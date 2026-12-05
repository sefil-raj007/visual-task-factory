"""Generator registry and suite builder."""

from __future__ import annotations

from pathlib import Path

from vtf.generators.base import BaseGenerator
from vtf.generators.charts import ChartGenerator
from vtf.generators.comparison import ComparisonGenerator
from vtf.generators.counting import CountingGenerator
from vtf.generators.instruments import InstrumentGenerator
from vtf.generators.spatial import SpatialGenerator
from vtf.generators.tables import TableGenerator
from vtf.models import Difficulty, VisualTask
from vtf.perturbations import ALL_PERTURBATIONS, PerturbationType, apply_perturbation

GENERATORS: dict[str, BaseGenerator] = {
    "charts": ChartGenerator(),
    "spatial": SpatialGenerator(),
    "counting": CountingGenerator(),
    "instruments": InstrumentGenerator(),
    "tables": TableGenerator(),
    "comparison": ComparisonGenerator(),
}

ALL_CATEGORIES: tuple[str, ...] = tuple(GENERATORS.keys())
ALL_DIFFICULTIES: tuple[Difficulty, ...] = ("easy", "medium", "hard")


def generate_task(
    category: str,
    output_dir: Path,
    difficulty: Difficulty = "medium",
    seed: int = 42,
    subtype: str | None = None,
    perturbation: PerturbationType = "none",
) -> VisualTask:
    """Generate a single visual task for the specified category and optional perturbation."""
    if category not in GENERATORS:
        raise ValueError(f"Unknown category '{category}'. Valid: {list(GENERATORS)}")
    if perturbation not in ALL_PERTURBATIONS:
        raise ValueError(f"Unknown perturbation '{perturbation}'. Valid: {ALL_PERTURBATIONS}")

    task = GENERATORS[category].generate(
        output_dir=output_dir,
        difficulty=difficulty,
        seed=seed,
        subtype=subtype,
    )
    if perturbation != "none":
        orig_path = Path(task.image_path)
        pert_path = orig_path.with_name(f"{orig_path.stem}_{perturbation}{orig_path.suffix}")
        if pert_path.exists():
            pert_path.unlink()
        orig_path.rename(pert_path)
        apply_perturbation(pert_path, perturbation)
        task.task_id = f"{task.task_id}_{perturbation}"
        task.image_path = str(pert_path)
        task.tags.append(f"perturbation:{perturbation}")
        task.spec["perturbation"] = perturbation
    else:
        task.spec["perturbation"] = "none"
    return task


def generate_suite(
    output_dir: Path,
    categories: list[str] | tuple[str, ...] = ALL_CATEGORIES,
    difficulties: list[Difficulty] | tuple[Difficulty, ...] = ALL_DIFFICULTIES,
    tasks_per_bucket: int = 2,
    base_seed: int = 100,
    perturbation: PerturbationType = "none",
) -> list[VisualTask]:
    """Generate a balanced, reproducible benchmark suite across categories and difficulties."""
    tasks: list[VisualTask] = []
    seed_cursor = base_seed
    for cat in categories:
        gen = GENERATORS[cat]
        subtypes = gen.subtypes
        for diff in difficulties:
            for i in range(tasks_per_bucket):
                subtype = subtypes[i % len(subtypes)]
                tasks.append(
                    generate_task(
                        category=cat,
                        output_dir=output_dir,
                        difficulty=diff,
                        seed=seed_cursor,
                        subtype=subtype,
                        perturbation=perturbation,
                    )
                )
                seed_cursor += 1
    return tasks
