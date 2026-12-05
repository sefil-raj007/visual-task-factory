"""Unit & CLI integration tests for Harbor v0.25.x exporter and pallets/click CLI."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from vtf.cli import cli
from vtf.generators import ALL_CATEGORIES, generate_task
from vtf.harbor_export import (
    DEFAULT_BASE_COMMIT,
    REQUIRED_HARBOR_FILES,
    export_task_to_harbor,
    validate_harbor_package,
)


class TestHarborExporter(unittest.TestCase):
    def test_export_and_validate_all_categories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_dir = root / "raw"
            harbor_dir = root / "harbor"

            for idx, cat in enumerate(ALL_CATEGORIES):
                task = generate_task(cat, raw_dir, difficulty="medium", seed=400 + idx)
                pkg_dir = export_task_to_harbor(task, harbor_dir)
                for rel in REQUIRED_HARBOR_FILES:
                    self.assertTrue((pkg_dir / rel).exists(), f"Missing {rel} in {pkg_dir}")

                toml_text = (pkg_dir / "task.toml").read_text(encoding="utf-8")
                self.assertIn(DEFAULT_BASE_COMMIT, toml_text)
                self.assertIn("https://github.com/pallets/click", toml_text)

                validation = validate_harbor_package(pkg_dir)
                self.assertTrue(validation["matrix_passed"], f"Validation failed: {validation}")
                self.assertEqual(validation["nop_reward"], 0.0)
                self.assertEqual(validation["oracle_reward"], 1.0)
                self.assertTrue(validation["zero_leakage"])

    def test_click_cli_export_and_validate_harbor(self) -> None:
        runner = CliRunner()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "harbor_out"
            res_exp = runner.invoke(cli, ["export-harbor", "--out", str(out_dir), "--seed", "300"])
            self.assertEqual(res_exp.exit_code, 0, msg=res_exp.output)
            self.assertIn("Exported 6 Harbor v0.25.x task packages", res_exp.output)

            res_val = runner.invoke(cli, ["validate-harbor", "--dir", str(out_dir)])
            self.assertEqual(res_val.exit_code, 0, msg=res_val.output)
            self.assertIn("6/6 passed", res_val.output)

            report = json.loads((out_dir / "validation_report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["total_packages"], 6)
            self.assertEqual(report["matrix_passed"], 6)


if __name__ == "__main__":
    unittest.main()
