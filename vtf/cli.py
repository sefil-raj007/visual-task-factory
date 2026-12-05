"""pallets/click-powered Command-Line Interface for Visual Task Factory & Harbor v0.25.x export."""

from __future__ import annotations

import json
from pathlib import Path

import click

from vtf.evaluators import BUILTIN_ADAPTERS, build_adapter
from vtf.generators import ALL_CATEGORIES, ALL_DIFFICULTIES, generate_task
from vtf.harbor_export import (
    DEFAULT_BASE_COMMIT,
    DEFAULT_BASE_REPO,
    export_suite_to_harbor,
    validate_harbor_package,
)
from vtf.perturbations import ALL_PERTURBATIONS
from vtf.runner import BenchmarkRunner


@click.group(help="Visual Task Factory (pallets/click CLI + Harbor v0.25.x task exporter).")
def cli() -> None:
    """Root Click command group."""


@cli.command("generate")
@click.option("--out", type=click.Path(path_type=Path), default=Path("outputs/suite"), show_default=True)
@click.option("--categories", multiple=True, default=list(ALL_CATEGORIES), show_default=True)
@click.option("--difficulties", multiple=True, default=list(ALL_DIFFICULTIES), show_default=True)
@click.option("--per-bucket", type=int, default=2, show_default=True)
@click.option("--seed", type=int, default=100, show_default=True)
@click.option(
    "--perturbation",
    type=click.Choice(list(ALL_PERTURBATIONS)),
    default="none",
    show_default=True,
)
def cmd_generate(
    out: Path,
    categories: tuple[str, ...],
    difficulties: tuple[str, ...],
    per_bucket: int,
    seed: int,
    perturbation: str,
) -> None:
    """Generate a synthetic visual task suite and manifest."""
    runner = BenchmarkRunner()
    tasks = runner.create_suite(
        output_dir=out,
        categories=list(categories),
        difficulties=list(difficulties),
        tasks_per_bucket=per_bucket,
        base_seed=seed,
        perturbation=perturbation,  # type: ignore[arg-type]
    )
    click.echo(f"Generated {len(tasks)} visual tasks in {out}")


@cli.command("eval")
@click.option("--manifest", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--models", multiple=True, default=list(BUILTIN_ADAPTERS), show_default=True)
@click.option("--out", type=click.Path(path_type=Path), default=Path("outputs/benchmark_results.json"), show_default=True)
def cmd_eval(manifest: Path, models: tuple[str, ...], out: Path) -> None:
    """Evaluate models against a generated visual task suite manifest."""
    runner = BenchmarkRunner()
    tasks = runner.load_suite(manifest)
    adapters = [build_adapter(m) for m in models]
    report = runner.evaluate(tasks, adapters, output_path=out)
    click.echo(json.dumps(report["summary"]["leaderboard"], indent=2))


@cli.command("demo")
@click.option("--out", type=click.Path(path_type=Path), default=Path("outputs/demo_run"), show_default=True)
@click.option("--per-bucket", type=int, default=3, show_default=True)
@click.option("--seed", type=int, default=2026, show_default=True)
@click.option(
    "--perturbation",
    type=click.Choice(list(ALL_PERTURBATIONS)),
    default="none",
    show_default=True,
)
def cmd_demo(out: Path, per_bucket: int, seed: int, perturbation: str) -> None:
    """Generate a full benchmark suite and run built-in evaluators."""
    runner = BenchmarkRunner()
    tasks = runner.create_suite(
        output_dir=out,
        tasks_per_bucket=per_bucket,
        base_seed=seed,
        perturbation=perturbation,  # type: ignore[arg-type]
    )
    adapters = [build_adapter(m) for m in BUILTIN_ADAPTERS]
    report = runner.evaluate(tasks, adapters, output_path=out / "benchmark_results.json")
    click.echo(f"Suite size: {len(tasks)} tasks")
    click.echo(json.dumps(report["summary"]["leaderboard"], indent=2))


@cli.command("export-harbor")
@click.option("--out", type=click.Path(path_type=Path), default=Path("outputs/harbor_tasks"), show_default=True)
@click.option("--manifest", type=click.Path(exists=True, path_type=Path), default=None)
@click.option("--seed", type=int, default=2026, show_default=True)
@click.option("--difficulty", type=click.Choice(list(ALL_DIFFICULTIES)), default="medium", show_default=True)
@click.option("--base-repo", default=DEFAULT_BASE_REPO, show_default=True)
@click.option("--base-commit", default=DEFAULT_BASE_COMMIT, show_default=True)
def cmd_export_harbor(
    out: Path,
    manifest: Path | None,
    seed: int,
    difficulty: str,
    base_repo: str,
    base_commit: str,
) -> None:
    """Export visual tasks into Harbor v0.25.x containerized task packages."""
    runner = BenchmarkRunner()
    if manifest is not None:
        tasks = runner.load_suite(manifest)
    else:
        raw_dir = out / "_raw_stimuli"
        tasks = [
            generate_task(category=cat, output_dir=raw_dir, difficulty=difficulty, seed=seed + idx)  # type: ignore[arg-type]
            for idx, cat in enumerate(ALL_CATEGORIES)
        ]

    exported = export_suite_to_harbor(
        tasks,
        output_root=out,
        base_repo=base_repo,
        base_commit=base_commit,
    )
    click.echo(f"Exported {len(exported)} Harbor v0.25.x task packages to {out}")


@cli.command("validate-harbor")
@click.option("--dir", "harbor_dir", type=click.Path(exists=True, path_type=Path), default=Path("outputs/harbor_tasks"), show_default=True)
@click.option("--report-out", type=click.Path(path_type=Path), default=None)
def cmd_validate_harbor(harbor_dir: Path, report_out: Path | None) -> None:
    """Run structural, zero-leakage, and nop/oracle validation checks on Harbor packages."""
    candidates = sorted(
        p for p in harbor_dir.iterdir()
        if p.is_dir() and not p.name.startswith("_") and (p / "task.toml").exists()
    )
    records = [validate_harbor_package(pkg) for pkg in candidates]
    passed = sum(1 for r in records if r["matrix_passed"])
    summary = {
        "total_packages": len(records),
        "matrix_passed": passed,
        "packages": records,
    }
    target_out = report_out or (harbor_dir / "validation_report.json")
    target_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    click.echo(f"Validated {len(records)} Harbor packages: {passed}/{len(records)} passed (nop=0.0, oracle=1.0)")
    if passed != len(records):
        raise SystemExit(1)


def main(argv: list[str] | None = None) -> int:
    cli.main(args=argv, standalone_mode=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
