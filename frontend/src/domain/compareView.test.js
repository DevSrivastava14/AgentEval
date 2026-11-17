/**
 * Synthetic fixtures for the Compare page.
 * These objects are not evaluation results and they are not saved runs.
 */

import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import test from "node:test"

import { PRIMARY_NAV } from "../navigation.js"
import { compareRuns } from "./comparison.js"
import {
  caseHref,
  classLabel,
  compareAvailability,
  comparisonRequestKey,
  definitionFieldLabel,
  loadComparison,
  movementCaption,
  regressionLabel,
  resolveSelection,
  runOptionLabel,
  showPairedResults,
  summariesFromList,
  traceHref,
} from "./compareView.js"

const runs = [
  { run_id: "baseline-run", created_at: "2026-11-09T10:00:00+05:30", status: "completed", dataset_id: "original-seven-goldens" },
  { run_id: "candidate-run", created_at: "2026-11-09T12:00:00+05:30", status: "partial", dataset_id: "original-seven-goldens" },
  { run_id: "third-run", created_at: "2026-11-09T13:00:00+05:30", status: "failed", dataset_id: "agenteval-dataset-v1" },
]

function tinyRun(id, extras = {}) {
  const datasetId = extras.datasetId ?? "original-seven-goldens"
  const v1 = datasetId === "agenteval-dataset-v1"
  return {
    schema_version: extras.schema_version ?? "agenteval-run-v1",
    run_id: id,
    created_at: extras.created_at ?? "2026-11-09T12:00:00+05:30",
    status: extras.status ?? "completed",
    dataset: {
      id: datasetId,
      version: v1 ? "agenteval-dataset-v1" : null,
      case_count: 1,
      dataset_v1_used: v1,
      reference_date: v1 ? "2026-11-04" : null,
    },
    agent: { provider: "groq", model: extras.agentModel ?? "openai/gpt-oss-120b" },
    judge: { provider: "nvidia", model: "nvidia/nemotron" },
    prompt: { sha256: extras.prompt ?? "ab".repeat(32) },
    runner: { remaining_only: false },
    configuration: {
      use_cache: false,
      write_cache: false,
      run_async: false,
      inspect_after_run: false,
      metrics: [{ name: "Tool Correctness", threshold: 0.5 }],
    },
    cases: [
      {
        ordinal: extras.ordinal ?? 0,
        record_id: v1 ? "row-a" : null,
        case_status: extras.case_status ?? "completed",
        input: extras.input ?? "refund the book",
        expected_output: extras.expected_output ?? "approve the refund",
        expected_tools: [{ name: "get_user_purchase_history", arguments: { user: "user123" } }],
        stage1_metrics: [],
        stage2_metrics: extras.metrics === null ? [] : [
          {
            name: "Tool Correctness",
            threshold: 0.5,
            success: extras.success ?? true,
            score: extras.score === undefined ? 1 : extras.score,
            reason: null,
            evaluation_model: null,
            error: extras.error ?? null,
          },
        ],
      },
    ],
  }
}

test("compare navigation is available beside the register", () => {
  assert.deepEqual(
    PRIMARY_NAV.map((item) => item.label),
    ["Overview", "Register", "Compare"],
  )
  assert.equal(PRIMARY_NAV.find((item) => item.label === "Compare").to, "/compare")
  const app = readFileSync(new URL("../App.jsx", import.meta.url), "utf8")
  const frame = readFileSync(new URL("../components/layout/InstrumentFrame.jsx", import.meta.url), "utf8")
  assert.match(app, /path="\/compare"/)
  assert.match(frame, /PRIMARY_NAV/)
})

test("an empty run list and a single run have explicit availability", () => {
  assert.equal(compareAvailability([]), "empty")
  assert.equal(compareAvailability([runs[0]]), "need_second")
  assert.equal(compareAvailability(runs), "choose")
  assert.equal(summariesFromList({ runs: [] }).length, 0)
  assert.equal(summariesFromList({}), null)
})

test("a run option shows the id, time, dataset, and status", () => {
  const label = runOptionLabel(runs[0])
  assert.match(label, /baseline-run/)
  assert.match(label, /2026-11-09T10:00:00\+05:30/)
  assert.match(label, /original-seven-goldens/)
  assert.match(label, /completed/)
})

test("two different runs can be compared and the same run cannot", async () => {
  const calls = []
  const client = {
    getRun(id) {
      calls.push(id)
      return Promise.resolve(tinyRun(id, { score: id === "candidate-run" ? 0 : 1, success: id !== "candidate-run" }))
    },
  }
  const selection = resolveSelection(runs, "baseline-run", "candidate-run")
  assert.equal(selection.ready, true)
  assert.equal(selection.sameRun, false)
  const loaded = await loadComparison(client, selection.baselineId, selection.candidateId)
  assert.deepEqual(calls, ["baseline-run", "candidate-run"])
  assert.equal(loaded.comparison.compatibility, "fully_comparable")
  assert.deepEqual(
    loaded.comparison.metrics.map((item) => item.name),
    [
      "Task Completion",
      "Step Efficiency",
      "Plan Quality",
      "Plan Adherence",
      "Argument Correctness",
      "Tool Correctness",
      "Answer Correctness [GEval]",
    ],
  )
  assert.equal(loaded.comparison.metrics.find((item) => item.name === "Tool Correctness").cases[0].classification, "newly_failing")

  const duplicate = resolveSelection(runs, "baseline-run", "baseline-run")
  assert.equal(duplicate.ready, false)
  assert.equal(duplicate.sameRun, true)
  assert.equal(comparisonRequestKey("baseline-run", "baseline-run"), "idle")
})

test("changing either selected run changes the comparison request", async () => {
  const calls = []
  const client = {
    getRun(id) {
      calls.push(id)
      return Promise.resolve(tinyRun(id))
    },
  }
  assert.notEqual(comparisonRequestKey("baseline-run", "candidate-run"), comparisonRequestKey("baseline-run", "third-run"))
  assert.notEqual(comparisonRequestKey("baseline-run", "candidate-run"), comparisonRequestKey("third-run", "candidate-run"))
  await loadComparison(client, "baseline-run", "candidate-run")
  await loadComparison(client, "baseline-run", "third-run")
  assert.deepEqual(calls, ["baseline-run", "candidate-run", "baseline-run", "third-run"])
})

test("incompatible runs do not expose paired regressions", () => {
  const comparison = compareRuns(tinyRun("baseline-run"), tinyRun("candidate-run", { datasetId: "agenteval-dataset-v1", success: false, score: 0 }))
  assert.equal(comparison.compatibility, "incompatible")
  assert.equal(showPairedResults(comparison), false)
  assert.equal(comparison.coverage.paired.length, 0)
  assert.equal(comparison.metrics.every((item) => item.transitions.newly_failing === 0), true)
  assert.equal(comparison.cases.every((item) => item.classification === "coverage_difference"), true)
  assert.equal(regressionLabel("coverage_difference"), null)
})

test("a changed definition is named and is not a regression", () => {
  const comparison = compareRuns(
    tinyRun("baseline-run", { datasetId: "agenteval-dataset-v1" }),
    tinyRun("candidate-run", { datasetId: "agenteval-dataset-v1", expected_output: "reject the refund", success: false, score: 0 }),
  )
  const row = comparison.metrics.find((item) => item.name === "Tool Correctness").cases[0]
  assert.equal(row.classification, "definition_changed")
  assert.equal(classLabel(row.classification), "Definition changed")
  assert.equal(regressionLabel(row.classification), null)
  assert.equal(row.score_movement, null)
  assert.deepEqual(row.changed_fields.map(definitionFieldLabel), ["Expected output"])
})

test("a missing score stays null and a real zero stays zero", () => {
  const comparison = compareRuns(
    tinyRun("baseline-run", { score: null, success: null }),
    tinyRun("candidate-run", { score: 0, success: false }),
  )
  const row = comparison.metrics.find((item) => item.name === "Tool Correctness").cases[0]
  assert.equal(row.baseline.score, null)
  assert.equal(row.candidate.score, 0)
  assert.equal(row.score_movement, null)
  assert.equal(movementCaption(null), "No numeric score movement")
  assert.equal(movementCaption(-0.5), "Score movement")
  assert.equal(movementCaption(-0.5).includes("improvement"), false)
})

test("case and trace links target the selected run and ordinal", () => {
  assert.equal(caseHref("baseline-run", 0), "/runs/baseline-run/cases/0")
  assert.equal(traceHref("baseline-run", 0), "/runs/baseline-run/traces/0")
  assert.equal(caseHref("candidate/run", 2), "/runs/candidate%2Frun/cases/2")
  assert.equal(traceHref("candidate/run", 2), "/runs/candidate%2Frun/traces/2")
  assert.equal(caseHref("baseline-run", null), null)
  assert.equal(traceHref("", 0), null)
})

test("a failed comparison load stays separate from an idle selection", async () => {
  const client = {
    getRun() {
      return Promise.reject(new Error("run not found"))
    },
  }
  await assert.rejects(loadComparison(client, "baseline-run", "candidate-run"), /run not found/)
  assert.equal(comparisonRequestKey("", "candidate-run"), "idle")
  assert.equal(comparisonRequestKey("baseline-run", ""), "idle")
})
