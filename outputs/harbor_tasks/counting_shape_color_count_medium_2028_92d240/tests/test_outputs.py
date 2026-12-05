"""Harbor v0.25.x verification tests for Visual Task Factory."""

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
        matches = re.findall(r"-?\d+(?:\.\d+)?", raw.replace(",", ""))
        if not matches:
            return False
        return abs(float(matches[-1]) - float(expected)) <= tol + 1e-9

    if atype == "time_hhmm":
        m = re.search(r"\b(\d{1,2})\s*:\s*(\d{2})\b", raw)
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
