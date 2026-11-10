"""Offline tests for the Observatory read API.

Run from the repository root:

    python backend/tests/test_api.py

Fixtures are synthetic. This does not call Groq, NVIDIA, or an evaluation.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import default_store_root  # noqa: E402
from app.main import create_app  # noqa: E402
from tests.synthetic import store_synthetic  # noqa: E402


class ObservatoryApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name) / "evaluation_runs"
        self.client = TestClient(create_app(self.root))

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def _payload_bytes(self) -> dict[str, bytes]:
        if not self.root.exists():
            return {}
        return {
            path.name: path.read_bytes()
            for path in self.root.glob("*.json")
            if path.name != "index.json" and not path.name.startswith("index.corrupt-")
        }

    def test_health_endpoint(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "service": "agenteval-observatory"},
        )
        self.assertFalse(self.root.exists())

    def test_empty_run_listing(self):
        response = self.client.get("/api/runs")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"runs": []})
        self.assertFalse(self.root.exists())

    def test_valid_run_listing_is_newest_first(self):
        older = store_synthetic(self.root, created_at="2026-11-09T12:40:00+05:30")
        newer = store_synthetic(self.root, created_at="2026-11-09T13:40:00+05:30")
        response = self.client.get("/api/runs")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(
            [item["run_id"] for item in body["runs"]],
            [newer["run_id"], older["run_id"]],
        )
        self.assertEqual(body["runs"][0]["status"], "completed")
        self.assertEqual(body["runs"][0]["dataset_id"], "original-seven-goldens")
        self.assertEqual(body["runs"][0]["case_count"], 7)
        self.assertEqual(body["runs"][0]["sealed_cases"], 7)
        self.assertEqual(body["runs"][0]["schema_version"], "agenteval-run-v1")

    def test_valid_run_retrieval_preserves_separate_stages(self):
        stored = store_synthetic(self.root, created_at="2026-11-09T12:40:00+05:30")
        response = self.client.get(f"/api/runs/{stored['run_id']}")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body, stored)
        self.assertNotIn("profile", body)
        self.assertEqual(body["aggregates"]["stage1"], [])
        self.assertEqual(len(body["aggregates"]["stage2"]), 1)
        self.assertEqual(body["aggregates"]["stage2"][0]["not_scored"], 0)
        self.assertNotIn("derived_mean", body["aggregates"]["stage1"])

    def test_profile_detail_keeps_the_field_and_the_list_schema(self):
        from eval_persistence import commit_run
        from run_store import SUMMARY_FIELDS, get_run

        import test_profiles

        recorder, _ = test_profiles._profile_recorder("quick")
        for ordinal in range(6):
            test_profiles.fixtures._seal(recorder, ordinal)
        stale = test_profiles.fixtures._export(
            [case["input"] for case in recorder.cases],
            test_profiles.fixtures.STARTED,
            test_profiles.fixtures.STARTED,
        )
        recorder.capture_stage1(stale, test_profiles.fixtures.CAPTURED, export_finalized=False)
        test_profiles.fixtures._stage2(recorder, test_profiles.fixtures.FULL_METRICS, 0.5)
        commit_run(recorder.finish(**test_profiles.fixtures._timing()), self.root)
        stored = get_run(recorder.run_id, self.root)

        detail = self.client.get(f"/api/runs/{stored['run_id']}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json(), stored)
        self.assertEqual(detail.json()["profile"]["name"], "quick")
        self.assertEqual(detail.json()["profile"]["expected_count"], 6)
        self.assertEqual(detail.json()["dataset"]["case_count"], 26)
        self.assertEqual(len(detail.json()["cases"]), 6)

        listing = self.client.get("/api/runs")
        summary = listing.json()["runs"][0]
        self.assertEqual(set(summary), set(SUMMARY_FIELDS))
        self.assertNotIn("profile", summary)
        self.assertEqual(summary["case_count"], 26)
        self.assertEqual(summary["sealed_cases"], 6)

    def test_missing_run_id(self):
        missing = "11111111-1111-4111-8111-111111111111"
        response = self.client.get(f"/api/runs/{missing}")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"], "run_not_found")

    def test_case_retrieval_and_missing_ordinal(self):
        stored = store_synthetic(self.root, created_at="2026-11-09T12:40:00+05:30")
        response = self.client.get(f"/api/runs/{stored['run_id']}/cases/0")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["run_id"], stored["run_id"])
        self.assertEqual(body["case"], stored["cases"][0])
        self.assertEqual(body["case"]["case_status"], "completed")
        self.assertEqual(body["case"]["stage1_metrics"], [])
        self.assertEqual(len(body["case"]["stage2_metrics"]), 1)
        missing = self.client.get(f"/api/runs/{stored['run_id']}/cases/7")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["error"], "case_not_found")

    def test_invalid_record_is_rejected_and_omitted_from_the_list(self):
        stored = store_synthetic(self.root, created_at="2026-11-09T12:40:00+05:30")
        bad_id = "22222222-2222-4222-8222-222222222222"
        bad_path = self.root / f"{bad_id}.json"
        bad_path.write_text("{", encoding="utf-8")
        stored_bytes = (self.root / f"{stored['run_id']}.json").read_bytes()
        listing = self.client.get("/api/runs")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual([item["run_id"] for item in listing.json()["runs"]], [stored["run_id"]])
        detail = self.client.get(f"/api/runs/{bad_id}")
        self.assertEqual(detail.status_code, 422)
        self.assertEqual(detail.json()["error"], "invalid_run_record")
        self.assertEqual((self.root / f"{stored['run_id']}.json").read_bytes(), stored_bytes)
        bad_path.write_text(
            json.dumps({"schema_version": "not-a-run"}),
            encoding="utf-8",
        )
        rewritten = self.client.get(f"/api/runs/{bad_id}")
        self.assertEqual(rewritten.status_code, 422)
        self.assertEqual(rewritten.json()["error"], "invalid_run_record")

    def test_invalid_run_id_does_not_escape_the_store(self):
        response = self.client.get("/api/runs/../.deepeval/.latest_run_full")
        self.assertIn(response.status_code, {400, 404})
        self.assertNotEqual(response.status_code, 200)
        direct = self.client.get("/api/runs/not-a-uuid")
        self.assertEqual(direct.status_code, 400)
        self.assertEqual(direct.json()["error"], "invalid_run_id")

    def test_read_only_requests_do_not_change_run_files(self):
        stored = store_synthetic(self.root, created_at="2026-11-09T12:40:00+05:30")
        before = self._payload_bytes()
        self.client.get("/api/health")
        self.client.get("/api/runs")
        self.client.get(f"/api/runs/{stored['run_id']}")
        self.client.get(f"/api/runs/{stored['run_id']}/cases/3")
        posted = self.client.post("/api/runs")
        self.assertEqual(posted.status_code, 405)
        self.assertEqual(self.client.put(f"/api/runs/{stored['run_id']}").status_code, 405)
        self.assertEqual(self.client.delete(f"/api/runs/{stored['run_id']}").status_code, 405)
        self.assertEqual(self._payload_bytes(), before)

    def test_request_cannot_choose_the_store_directory(self):
        approved = store_synthetic(self.root, created_at="2026-11-09T12:40:00+05:30")
        other = Path(self._temporary.name) / "stage1_preserved"
        decoy = store_synthetic(other, created_at="2026-11-09T18:00:00+05:30")
        response = self.client.get("/api/runs", params={"root": str(other)})
        self.assertEqual(response.status_code, 200)
        listed = [item["run_id"] for item in response.json()["runs"]]
        self.assertEqual(listed, [approved["run_id"]])
        self.assertNotIn(decoy["run_id"], listed)
        self.assertEqual(
            default_store_root(),
            REPOSITORY / "evaluation_runs",
        )

    def test_import_does_not_load_model_clients(self):
        blocked = ("openai", "groq", "deepeval", "langchain", "langchain_groq")
        loaded = [name for name in sys.modules if name.split(".")[0] in blocked]
        self.assertEqual(loaded, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
