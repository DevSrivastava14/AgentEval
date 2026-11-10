"""The dashboard names the metrics the run store already uses.

This does not call a model or read evaluation_runs/.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "evaluations"))

from run_store import STAGE1_METRIC_NAMES, STAGE2_METRIC_NAMES  # noqa: E402


class DashboardContractTests(unittest.TestCase):
    def test_frontend_readings_use_the_store_metric_names(self):
        text = (REPOSITORY / "frontend" / "src" / "domain" / "readings.js").read_text(encoding="utf-8")
        for name in STAGE1_METRIC_NAMES + STAGE2_METRIC_NAMES:
            self.assertIn(name, text)
        self.assertNotIn("api_key", text.lower())
        self.assertNotIn("NVIDIA_API_KEY", text)
        self.assertNotIn("GROQ_API_KEY", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
