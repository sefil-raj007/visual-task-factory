"""Harbor v0.25.x containerized task-package exporter and validation matrix."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from vtf.models import ModelPrediction, VisualTask
from vtf.verifier import Verifier

DEFAULT_BASE_REPO = "https://github.com/pallets/click"
DEFAULT_BASE_COMMIT = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"  # pallets/click v8.5.0
HARBOR_VERSION = "0.25.0"

REQUIRED_HARBOR_FILES = (
    "instruction.md",
    "task.toml",
    "environment/Dockerfile",
    "environment/stimulus.png",
    "solution/solve.sh",
    "solution/reference_answer.json",
    "tests/test.sh",
    "tests/test_outputs.py",
    "tests/fail_to_pass.json",
    "tests/pass_to_pass.json",
    "tests/ground_truth.json",
)


def _render_instruction_md(task: VisualTask) -> str:
    """Render instruction.md containing ONLY the task prompt and I/O contract (zero ground truth)."""
    choices_block = ""
    if task.choices:
        joined = "\n".join(f"- `{c}`" for c in task.choices)
        choices_block = f"\n## Allowed Choices\n\n{joined}\n"

    return (
        f"# Visual Task Factory — Harbor Task `{task.task_id}`\n\n"
        f"- **Category:** `{task.category}`\n"
        f"- **Subtype:** `{task.subtype}`\n"
        f"- **Difficulty:** `{task.difficulty}`\n"
        f"- **Stimulus Image:** `/task/stimulus.png` (packaged at `environment/stimulus.png`)\n\n"
        f"## Visual Question\n\n"
        f"{task.question}\n"
        f"{choices_block}\n"
        f"## Output Contract\n\n"
        f"Inspect `/task/stimulus.png` and write your concise final answer to "
        f"`/workspace/prediction.txt` (UTF-8 plain text). Do not modify the base "
        f"`pallets/click` repository tests.\n"
    )


def _render_task_toml(task: VisualTask, base_repo: str, base_commit: str) -> str:
    """Render Harbor v0.25.x task.toml metadata pinned to a verified 40-char commit hash."""
    return (
        f'version = "{HARBOR_VERSION}"\n\n'
        f"[metadata]\n"
        f'task_id = "{task.task_id}"\n'
        f'category = "{task.category}"\n'
        f'subtype = "{task.subtype}"\n'
        f'difficulty = "{task.difficulty}"\n'
        f"seed = {task.seed}\n"
        f'repo = "{base_repo}"\n'
        f'base_commit = "{base_commit}"\n'
        f'license = "BSD-3-Clause"\n'
        f'author_name = "Visual Task Factory"\n'
        f'answer_type = "{task.ground_truth.answer_type}"\n\n'
        f"[verifier]\n"
        f"timeout_sec = 120.0\n"
        f"reward_pass = 1.0\n"
        f"reward_fail = 0.0\n\n"
        f"[agent]\n"
        f"timeout_sec = 300.0\n\n"
        f"[environment]\n"
        f"build_timeout_sec = 300.0\n"
        f"cpus = 2\n"
        f"memory_mb = 2048\n"
    )


def _render_dockerfile(base_repo: str, base_commit: str) -> str:
    """Render Dockerfile starting from the verified pallets/click baseline commit."""
    return (
        "FROM python:3.12-slim\n\n"
        "RUN apt-get update && apt-get install -y --no-install-recommends git && "
        "rm -rf /var/lib/apt/lists/*\n\n"
        "WORKDIR /workspace\n"
        f"RUN git clone {base_repo}.git /workspace/click && \\\n"
        f"    cd /workspace/click && git checkout {base_commit} && \\\n"
        "    pip install --no-cache-dir -e . pytest pillow numpy\n\n"
        "COPY stimulus.png /task/stimulus.png\n"
        "WORKDIR /workspace\n"
    )


def _render_solve_sh(task: VisualTask) -> str:
    """Render Harbor oracle solution script that writes the verified answer."""
    escaped = task.ground_truth.answer.replace("'", "'\"'\"'")
    return (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "mkdir -p /workspace\n"
        f"printf '%s\\n' '{escaped}' > /workspace/prediction.txt\n"
    )


def _render_test_sh() -> str:
    """Render Harbor verifier runner writing /logs/verifier/reward.txt."""
    return (
        "#!/usr/bin/env bash\n"
        "set -uo pipefail\n"
        "mkdir -p /logs/verifier\n"
        "if pytest -q /tests/test_outputs.py; then\n"
        '  echo "1.0" > /logs/verifier/reward.txt\n'
        "else\n"
        '  echo "0.0" > /logs/verifier/reward.txt\n'
        "fi\n"
    )


def _render_test_outputs_py() -> str:
    """Render standalone pytest verification suite (regression + feature checks)."""
    return '''"""Harbor v0.25.x verification tests for Visual Task Factory."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from PIL import Image

TESTS_DIR = Path(__file__).resolve().parent
PRED_PATH = Path("/workspace/prediction.txt")
STIMULUS_PATH = Path("/task/stimulus.png")


def test_click_baseline_imports_and_cli_help() -> None:
    """Regression check (pass_to_pass): pallets/click baseline package functions cleanly."""
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--name", default="vtf")
    def hello(name: str) -> None:
        click.echo(f"ok:{name}")

    result = CliRunner().invoke(hello, ["--name", "harbor"])
    assert result.exit_code == 0
    assert "ok:harbor" in result.output


def test_stimulus_image_intact() -> None:
    """Regression check (pass_to_pass): stimulus image exists and is readable."""
    local_img = TESTS_DIR.parent / "environment" / "stimulus.png"
    target = STIMULUS_PATH if STIMULUS_PATH.exists() else local_img
    assert target.exists(), f"Missing stimulus image at {target}"
    with Image.open(target) as im:
        assert im.width >= 200 and im.height >= 200


def _verify_prediction(raw: str, gt: dict) -> bool:
    raw = raw.strip()
    if not raw:
        return False
    expected = str(gt["answer"]).strip()
    atype = gt["answer_type"]
    tol = float(gt.get("tolerance", 0.0))
    aliases = [str(a).strip().lower() for a in gt.get("aliases", [])]

    if atype == "numeric":
        matches = re.findall(r"-?\\d+(?:\\.\\d+)?", raw.replace(",", ""))
        if not matches:
            return False
        return abs(float(matches[-1]) - float(expected)) <= tol + 1e-9

    if atype == "time_hhmm":
        m = re.search(r"\\b(\\d{1,2})\\s*:\\s*(\\d{2})\\b", raw)
        if not m:
            return False
        eh, em = (int(x) for x in expected.split(":"))
        ph, pm = int(m.group(1)), int(m.group(2))
        diff = abs(((ph % 12) * 60 + pm) - ((eh % 12) * 60 + em))
        diff = min(diff, 720 - diff)
        return math.isclose(diff, tol, abs_tol=1e-9) or diff <= tol

    norm = re.sub(r"[^a-z0-9]+", "", raw.lower())
    candidates = [re.sub(r"[^a-z0-9]+", "", expected.lower()), *(re.sub(r"[^a-z0-9]+", "", a) for a in aliases)]
    return any(c and (norm == c or c in norm) for c in candidates)


def test_visual_prediction_matches_ground_truth() -> None:
    """Feature verification (fail_to_pass): /workspace/prediction.txt matches ground truth."""
    assert PRED_PATH.exists(), f"Missing agent prediction file: {PRED_PATH}"
    gt = json.loads((TESTS_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    raw = PRED_PATH.read_text(encoding="utf-8")
    assert _verify_prediction(raw, gt), f"Prediction {raw!r} did not match ground truth {gt['answer']!r}"
'''


def export_task_to_harbor(
    task: VisualTask,
    output_root: Path,
    base_repo: str = DEFAULT_BASE_REPO,
    base_commit: str = DEFAULT_BASE_COMMIT,
) -> Path:
    """Export a single VisualTask into a Harbor v0.25.x compliant task package folder."""
    task_dir = output_root / task.task_id
    env_dir = task_dir / "environment"
    sol_dir = task_dir / "solution"
    tests_dir = task_dir / "tests"

    for folder in (task_dir, env_dir, sol_dir, tests_dir):
        folder.mkdir(parents=True, exist_ok=True)

    (task_dir / "instruction.md").write_text(_render_instruction_md(task), encoding="utf-8")
    (task_dir / "task.toml").write_text(
        _render_task_toml(task, base_repo=base_repo, base_commit=base_commit),
        encoding="utf-8",
    )

    (env_dir / "Dockerfile").write_text(
        _render_dockerfile(base_repo=base_repo, base_commit=base_commit),
        encoding="utf-8",
    )
    shutil.copy2(Path(task.image_path), env_dir / "stimulus.png")

    (sol_dir / "solve.sh").write_text(_render_solve_sh(task), encoding="utf-8")
    (sol_dir / "reference_answer.json").write_text(
        json.dumps(
            {
                "task_id": task.task_id,
                "answer": task.ground_truth.answer,
                "answer_type": task.ground_truth.answer_type,
                "tolerance": task.ground_truth.tolerance,
                "aliases": task.ground_truth.aliases,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    (tests_dir / "test.sh").write_text(_render_test_sh(), encoding="utf-8")
    (tests_dir / "test_outputs.py").write_text(_render_test_outputs_py(), encoding="utf-8")
    (tests_dir / "ground_truth.json").write_text(
        json.dumps(task.ground_truth.to_dict(), indent=2),
        encoding="utf-8",
    )
    (tests_dir / "fail_to_pass.json").write_text(
        json.dumps(["tests/test_outputs.py::test_visual_prediction_matches_ground_truth"], indent=2),
        encoding="utf-8",
    )
    (tests_dir / "pass_to_pass.json").write_text(
        json.dumps(
            [
                "tests/test_outputs.py::test_click_baseline_imports_and_cli_help",
                "tests/test_outputs.py::test_stimulus_image_intact",
            ],
            indent=2,
        ),
        encoding="utf-8",
    )

    return task_dir


def export_suite_to_harbor(
    tasks: list[VisualTask],
    output_root: Path,
    base_repo: str = DEFAULT_BASE_REPO,
    base_commit: str = DEFAULT_BASE_COMMIT,
) -> list[Path]:
    """Export a list of VisualTask objects as individual Harbor task packages."""
    return [
        export_task_to_harbor(task, output_root, base_repo=base_repo, base_commit=base_commit)
        for task in tasks
    ]


def validate_harbor_package(task_dir: Path, verifier: Verifier | None = None) -> dict[str, Any]:
    """Audit structure, anti-leakage invariants, and simulate nop (0.0) & oracle (1.0) checks."""
    verifier = verifier or Verifier()
    missing = [rel for rel in REQUIRED_HARBOR_FILES if not (task_dir / rel).exists()]

    toml_text = (task_dir / "task.toml").read_text(encoding="utf-8") if (task_dir / "task.toml").exists() else ""
    commit_match = re.search(r'base_commit\s*=\s*"([0-9a-f]{40})"', toml_text)
    has_valid_commit = commit_match is not None

    instr_text = (task_dir / "instruction.md").read_text(encoding="utf-8") if (task_dir / "instruction.md").exists() else ""
    dockerfile_text = (
        (task_dir / "environment" / "Dockerfile").read_text(encoding="utf-8")
        if (task_dir / "environment" / "Dockerfile").exists()
        else ""
    )
    leak_markers = ("ground_truth", "expected_answer", "reference_answer", "solve.sh")
    leaks = [m for m in leak_markers if m in instr_text.lower() or m in dockerfile_text.lower()]

    if missing or not has_valid_commit or leaks:
        return {
            "task_id": task_dir.name,
            "task_dir": str(task_dir),
            "valid_structure": not missing,
            "missing_files": missing,
            "valid_base_commit": has_valid_commit,
            "zero_leakage": not leaks,
            "leak_markers": leaks,
            "nop_reward": None,
            "oracle_reward": None,
            "matrix_passed": False,
        }

    gt_data = json.loads((task_dir / "tests" / "ground_truth.json").read_text(encoding="utf-8"))
    ref_data = json.loads((task_dir / "solution" / "reference_answer.json").read_text(encoding="utf-8"))

    from vtf.models import GroundTruth

    dummy_task = VisualTask(
        task_id=task_dir.name,
        category="harbor",
        subtype="validation",
        difficulty="medium",
        seed=0,
        question=instr_text,
        image_path=str(task_dir / "environment" / "stimulus.png"),
        ground_truth=GroundTruth.from_dict(gt_data),
    )

    nop_res = verifier.verify(
        dummy_task,
        ModelPrediction(task_id=dummy_task.task_id, model_name="harbor-nop", raw_response="", latency_ms=0.0),
    )
    oracle_res = verifier.verify(
        dummy_task,
        ModelPrediction(
            task_id=dummy_task.task_id,
            model_name="harbor-oracle",
            raw_response=str(ref_data["answer"]),
            latency_ms=0.0,
        ),
    )

    nop_reward = 1.0 if nop_res.is_correct else 0.0
    oracle_reward = 1.0 if oracle_res.is_correct else 0.0
    matrix_passed = (nop_reward == 0.0) and (oracle_reward == 1.0)

    return {
        "task_id": task_dir.name,
        "task_dir": str(task_dir),
        "valid_structure": True,
        "missing_files": [],
        "valid_base_commit": True,
        "base_commit": commit_match.group(1) if commit_match else "",
        "zero_leakage": True,
        "leak_markers": [],
        "nop_reward": nop_reward,
        "oracle_reward": oracle_reward,
        "matrix_passed": matrix_passed,
        "harbor_nop_cmd": f"harbor run -p {task_dir} -a nop -k 1 -o outputs/harbor_eval --no-delete -y",
        "harbor_oracle_cmd": f"harbor run -p {task_dir} -a oracle -k 1 -o outputs/harbor_eval --no-delete -y",
    }
