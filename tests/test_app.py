"""Headless UI tests for the Streamlit app using st.testing.v1.AppTest."""

from __future__ import annotations

import os
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestStreamlitApp(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_cwd = Path.cwd()
        os.chdir(PROJECT_ROOT)

    def tearDown(self) -> None:
        os.chdir(self._orig_cwd)

    def test_factory_studio_renders_and_verifies(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "streamlit_app.py"), default_timeout=15).run()
        self.assertFalse(at.exception, f"Unexpected exception on main page: {at.exception}")
        self.assertIn("generated_task", at.session_state)

        # Click 'Run evaluator on this task'
        run_buttons = [b for b in at.button if "Run evaluator" in b.label]
        self.assertTrue(run_buttons)
        run_buttons[0].click().run()
        self.assertFalse(at.exception)

        # Click Harbor export & validation button
        export_buttons = [b for b in at.button if "Export Harbor package" in b.label]
        self.assertTrue(export_buttons)
        export_buttons[0].click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("nop=`0.0`" in s.value for s in at.success))

    def test_benchmark_and_failure_pages_navigate(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "streamlit_app.py"), default_timeout=20).run()
        at.switch_page("app_pages/benchmark_runner.py").run()
        self.assertFalse(at.exception)

        run_bench = [b for b in at.button if "Generate suite" in b.label]
        self.assertTrue(run_bench)
        run_bench[0].click().run()
        self.assertFalse(at.exception)
        self.assertIsNotNone(at.session_state["benchmark_report"])

        at.switch_page("app_pages/failure_diagnostics.py").run()
        self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main()
