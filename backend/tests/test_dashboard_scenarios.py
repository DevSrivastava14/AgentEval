"""Validated temporary runs for the Observatory dashboard.

Fixtures are written only under a temporary directory. They are not
evaluation results, and they are not added to evaluation_runs/.
"""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "backend"))
sys.path.insert(0, str(REPOSITORY / "evaluations"))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import default_store_root  # noqa: E402
from app.main import create_app  # noqa: E402
from run_store import (  # noqa: E402
    CONTENT_PREFIX,
    STAGE1_METRIC_NAMES,
    compute_aggregates,
    save_run,
)
from tests.synthetic import CAPTURED, STARTED, synthetic_run  # noqa: E402

LONG = "x" * 17000


def _verdict(name, threshold, score, success, error=None):
    return {
        "name": name,
        "threshold": threshold,
        "success": success,
        "score": score,
        "reason": None,
        "evaluation_model": "nvidia/nemotron-3-ultra-550b-a55b",
        "error": error,
    }


def _evidence(order, outcome, *, matched, content="book 23", name="get_user_purchase_history"):
    return {
        "order": order,
        "name": name,
        "tool_call_id": f"call-{order}",
        "arguments": {"user": "fixture", "note": "a" * 80},
        "content": content,
        "status": "ok" if outcome in {"success", "returned"} else "error",
        "outcome": outcome,
        "result_name": name if matched else None,
        "result_observed": outcome != "missing_result",
        "matched": matched,
    }


def _not_run(case):
    case["case_status"] = "not_run"
    case["thread_id"] = None
    case["answer"] = None
    case["conversation"] = None
    case["error"] = None
    case["tool_evidence"] = None
    case["stage2_tools_called"] = None
    case["stage1_metrics"] = []
    case["stage2_metrics"] = []
    case["stage1_trace"] = None


def _stage1_trace():
    return {
        "uuid": "trace-case-0",
        "status": "SUCCESS",
        "start_time": STARTED,
        "end_time": CAPTURED,
        "llm_spans": [
            {
                "name": "ChatGroq",
                "model": "openai/gpt-oss-120b",
                "provider": "groq",
                "status": "SUCCESS",
                "start_time": STARTED,
                "end_time": CAPTURED,
                "input_token_count": 18,
                "output_token_count": None,
            }
        ],
        "tool_spans": [
            {
                "name": "get_user_purchase_history",
                "status": "SUCCESS",
                "start_time": STARTED,
                "end_time": CAPTURED,
                "arguments": {"user": "fixture"},
                "content": LONG,
            }
        ],
    }


class DashboardScenarioTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name) / "scenario_runs"
        self.client = TestClient(create_app(self.root))
        self.live_index = default_store_root() / "index.json"
        self.live_before = self.live_index.read_bytes() if self.live_index.exists() else None

    def tearDown(self):
        self._temporary.cleanup()
        live_after = self.live_index.read_bytes() if self.live_index.exists() else None
        self.assertEqual(live_after, self.live_before)

    def test_validated_runs_keep_scores_evidence_and_traces(self):
        completed = self._completed()
        partial = self._partial()
        failed = self._failed()
        judge = self._judge()
        original_long = completed["cases"][6]["tool_evidence"][1]["content"]
        original_span = judge["cases"][0]["stage1_trace"]["tool_spans"][0]["content"]

        for run in (completed, partial, failed, judge):
            save_run(run, self.root)

        self.assertEqual(len(original_long), 17000)
        self.assertEqual(original_span, LONG)

        listed = self.client.get("/api/runs")
        self.assertEqual(listed.status_code, 200)
        summaries = listed.json()["runs"]
        self.assertEqual([item["status"] for item in summaries], ["partial", "partial", "failed", "completed"])

        loaded = {}
        for summary in summaries:
            response = self.client.get(f"/api/runs/{summary['run_id']}")
            self.assertEqual(response.status_code, 200)
            body = response.json()
            self.assertEqual(body["aggregates"], json.loads((self.root / f"{summary['run_id']}.json").read_text(encoding="utf-8"))["aggregates"])
            loaded[summary["run_id"]] = body
            before = (self.root / f"{summary['run_id']}.json").read_bytes()
            self.client.get(f"/api/runs/{summary['run_id']}")
            self.assertEqual((self.root / f"{summary['run_id']}.json").read_bytes(), before)

        done = loaded[completed["run_id"]]
        self.assertEqual(done["aggregates"]["stage1"], [])
        scores = done["aggregates"]["stage2"][0]["scores"]
        self.assertEqual(scores[0], 0)
        self.assertIsNone(scores[1])
        self.assertEqual(done["aggregates"]["stage2"][0]["errors"], 1)
        self.assertEqual(done["aggregates"]["stage2"][0]["not_scored"], 0)
        self.assertIn("derived_mean", done["aggregates"]["stage2"][0])
        truncated = done["cases"][6]["tool_evidence"][1]
        self.assertTrue(truncated["truncated"])
        self.assertEqual(truncated["content"], LONG[:CONTENT_PREFIX])
        self.assertEqual(truncated["content_sha256"], hashlib.sha256(LONG.encode()).hexdigest())
        self.assertIsNone(done["cases"][0]["stage1_trace"])

        opened = self.client.get(f"/api/runs/{done['run_id']}/cases/6")
        self.assertEqual(opened.status_code, 200)
        self.assertEqual(opened.json()["case"]["tool_evidence"], done["cases"][6]["tool_evidence"])
        missing_case = self.client.get(f"/api/runs/{done['run_id']}/cases/9")
        self.assertEqual(missing_case.status_code, 404)

        prefix = loaded[partial["run_id"]]
        self.assertEqual([case["case_status"] for case in prefix["cases"]], ["agent_completed", "completed"] + ["not_run"] * 5)
        self.assertEqual(prefix["aggregates"]["stage1"], [])
        self.assertEqual(prefix["aggregates"]["stage2"][0]["not_scored"], 6)
        self.assertNotIn("derived_mean", prefix["aggregates"]["stage2"][0])
        self.assertIsNone(prefix["aggregates"]["stage2"][0]["scores"][0])
        self.assertIsNone(prefix["cases"][0]["stage1_trace"])

        broken = loaded[failed["run_id"]]
        self.assertEqual(broken["status"], "failed")
        self.assertEqual(broken["cases"][0]["case_status"], "agent_failed")
        self.assertIsNone(broken["cases"][0]["tool_evidence"])
        self.assertEqual(broken["aggregates"], {"stage1": [], "stage2": []})

        judged = loaded[judge["run_id"]]
        self.assertEqual(judged["stage1"]["status"], "attached")
        self.assertEqual(judged["stage1"]["attached_ordinals"], [0])
        self.assertEqual(judged["aggregates"]["stage2"], [])
        task = judged["aggregates"]["stage1"][0]
        self.assertEqual(task["name"], "Task Completion")
        self.assertEqual(task["scores"], [0])
        self.assertEqual(task["not_scored"], 6)
        span = judged["cases"][0]["stage1_trace"]["llm_spans"][0]
        self.assertEqual(span["input_token_count"], 18)
        self.assertIsNone(span["output_token_count"])
        stored_span = judged["cases"][0]["stage1_trace"]["tool_spans"][0]
        self.assertTrue(stored_span["truncated"])
        self.assertEqual(stored_span["content"], LONG[:CONTENT_PREFIX])
        self.assertIsNone(judged["cases"][1]["stage1_trace"])
        self.assertEqual(judged["cases"][1]["stage1_metrics"], [])

        missing = self.client.get("/api/runs/11111111-1111-4111-8111-111111111111")
        self.assertEqual(missing.status_code, 404)

        fixture = self.root / "dashboard-readings.json"
        fixture.write_text(
            json.dumps(
                {
                    "ids": {
                        "completed": completed["run_id"],
                        "partial": partial["run_id"],
                        "failed": failed["run_id"],
                        "judge": judge["run_id"],
                    },
                    "summaries": summaries,
                    "runs": list(loaded.values()),
                }
            ),
            encoding="utf-8",
        )
        checker = REPOSITORY / "frontend" / "src" / "domain" / "check-validated.mjs"
        result = subprocess.run(
            ["node", str(checker), str(fixture)],
            cwd=REPOSITORY / "frontend",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("validated dashboard readings agree", result.stdout)

    def _completed(self):
        run = synthetic_run(created_at="2026-11-10T10:00:00+05:30")
        outcomes = [
            ("success", True),
            ("unmatched_result", False),
            ("missing_result", False),
            ("handled_error", True),
            ("business_rejection", True),
            ("returned", True),
            ("malformed_call", False),
        ]
        for case, (outcome, matched) in zip(run["cases"], outcomes):
            case["tool_evidence"] = [_evidence(0, outcome, matched=matched)]
        run["cases"][0]["stage2_metrics"] = [_verdict("Tool Correctness", 0.9, 0, False)]
        run["cases"][1]["stage2_metrics"] = [_verdict("Tool Correctness", 0.9, None, None)]
        run["cases"][2]["stage2_metrics"] = [
            _verdict("Tool Correctness", 0.9, None, False, error="judge schema failed")
        ]
        run["cases"][6]["tool_evidence"].append(_evidence(1, "success", matched=True, content=LONG))
        run["aggregates"] = compute_aggregates(run["cases"])
        return run

    def _partial(self):
        run = synthetic_run(created_at="2026-11-10T12:00:00+05:30")
        run["status"] = "partial"
        run["failure"] = {
            "phase": "persist",
            "case_ordinal": None,
            "error_type": "Interrupted",
            "error_message": "sealed prefix remains",
        }
        run["cases"][0]["case_status"] = "agent_completed"
        run["cases"][0]["stage2_metrics"] = []
        run["cases"][0]["tool_evidence"] = [_evidence(0, "success", matched=True)]
        run["cases"][1]["stage2_metrics"] = [_verdict("Tool Correctness", 0.9, None, None)]
        for case in run["cases"][2:]:
            _not_run(case)
        run["aggregates"] = compute_aggregates(run["cases"])
        return run

    def _failed(self):
        run = synthetic_run(created_at="2026-11-10T11:00:00+05:30")
        run["status"] = "failed"
        run["failure"] = {
            "phase": "agent",
            "case_ordinal": 0,
            "error_type": "TimeoutError",
            "error_message": "agent stopped",
        }
        run["timing"]["judge_seconds"] = None
        case = run["cases"][0]
        case["case_status"] = "agent_failed"
        case["thread_id"] = None
        case["answer"] = None
        case["conversation"] = None
        case["error"] = {"error_type": "TimeoutError", "error_message": "agent stopped"}
        case["tool_evidence"] = None
        case["stage2_tools_called"] = None
        case["stage2_metrics"] = []
        for later in run["cases"][1:]:
            _not_run(later)
        run["aggregates"] = compute_aggregates(run["cases"])
        return run

    def _judge(self):
        run = synthetic_run(created_at="2026-11-10T13:00:00+05:30")
        run["status"] = "partial"
        run["runner"]["remaining_only"] = False
        run["failure"] = {
            "phase": "judge",
            "case_ordinal": 0,
            "error_type": "RateLimitError",
            "error_message": "judge stopped",
        }
        run["timing"]["judge_seconds"] = None
        run["configuration"]["metrics"] = [
            {"name": name, "threshold": 0.5, "evaluation_params": ["INPUT"]}
            for name in STAGE1_METRIC_NAMES
        ]
        run["stage1"] = {
            "status": "attached",
            "source_sha256": "ab" * 32,
            "attached_ordinals": [0],
            "reason": None,
            "tool_alignment": "matched",
        }
        case = run["cases"][0]
        case["case_status"] = "judge_failed"
        case["error"] = {"error_type": "RateLimitError", "error_message": "judge stopped"}
        case["stage2_metrics"] = []
        case["tool_evidence"] = [
            _evidence(0, "success", matched=True),
            _evidence(1, "unmatched_result", matched=False),
        ]
        case["stage1_metrics"] = [
            _verdict("Task Completion", 0.5, 0, False),
            _verdict("Step Efficiency", 0.5, None, None),
            _verdict("Plan Quality", 0.5, 0.8, True),
            _verdict("Plan Adherence", 0.5, None, None, error="span missing"),
        ]
        case["stage1_trace"] = _stage1_trace()
        for later in run["cases"][1:]:
            _not_run(later)
        run["aggregates"] = compute_aggregates(run["cases"])
        return copy.deepcopy(run)


if __name__ == "__main__":
    unittest.main(verbosity=2)
