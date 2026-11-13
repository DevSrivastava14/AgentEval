"""Offline tests for the synchronous case timeout.

Run from the repository root:
    .venv\\Scripts\\python.exe evaluations\\test_case_timeout.py

This does not call a model API or start an evaluation.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluations"))

from execution_order import (  # noqa: E402
    PER_METRIC_TIMEOUT_SECONDS,
    apply_synchronous_case_timeout,
    case_timeout_seconds,
)


class CaseTimeoutTests(unittest.TestCase):
    def setUp(self):
        self.saved_env = {
            name: os.environ.get(name)
            for name in (
                "DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE",
                "DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE",
            )
        }
        for name in self.saved_env:
            os.environ.pop(name, None)
        from deepeval.config.settings import get_settings

        settings = get_settings()
        self.saved_task = settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE
        self.saved_attempt = settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE
        settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE = None
        settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE = None

    def tearDown(self):
        for name, value in self.saved_env.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        from deepeval.config.settings import get_settings

        settings = get_settings()
        settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE = self.saved_task
        settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE = self.saved_attempt

    def test_case_budget_is_one_client_timeout_per_metric(self):
        self.assertEqual(PER_METRIC_TIMEOUT_SECONDS, 180.0)
        self.assertEqual(case_timeout_seconds(1), 180.0)
        self.assertEqual(case_timeout_seconds(4), 720.0)
        self.assertEqual(case_timeout_seconds(7), 1260.0)
        for count in (0, -1, True):
            with self.subTest(count=count):
                with self.assertRaises(ValueError):
                    case_timeout_seconds(count)

    def test_apply_scales_the_case_budget_and_keeps_the_attempt_timeout(self):
        from deepeval.config.settings import get_settings
        from deepeval.utils import get_per_task_timeout_seconds

        settings = get_settings()
        attempt_before = float(settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS)
        self.assertEqual(float(settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS), 180.0)

        applied = apply_synchronous_case_timeout(7)

        self.assertEqual(applied, 1260.0)
        self.assertEqual(get_per_task_timeout_seconds(), 1260.0)
        self.assertEqual(
            float(settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS),
            attempt_before,
        )
        self.assertLess(attempt_before, 180.0)
        self.assertGreater(applied, 0)
        self.assertNotEqual(applied, float("inf"))

        stage1 = apply_synchronous_case_timeout(4)
        self.assertEqual(stage1, 720.0)
        self.assertEqual(
            float(settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS),
            attempt_before,
        )

    def test_explicit_task_override_is_not_multiplied(self):
        from deepeval.config.settings import get_settings

        os.environ["DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE"] = "300"
        settings = get_settings()
        self.assertEqual(float(settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS), 300.0)
        attempt_override = settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE

        applied = apply_synchronous_case_timeout(7)

        self.assertEqual(applied, 300.0)
        self.assertEqual(
            settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE,
            attempt_override,
        )

    def test_explicit_attempt_override_is_kept(self):
        from deepeval.config.settings import get_settings

        os.environ["DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE"] = "120"
        settings = get_settings()

        applied = apply_synchronous_case_timeout(3)

        self.assertEqual(applied, 540.0)
        self.assertEqual(
            float(settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS),
            120.0,
        )


if __name__ == "__main__":
    unittest.main()
