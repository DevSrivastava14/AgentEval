/**
 * Synthetic fixtures for run comparison.
 * These objects are not evaluation results and they are not saved runs.
 */

import assert from "node:assert/strict"
import test from "node:test"

import { STAGE1_METRICS, STAGE2_METRICS } from "./readings.js"
import { compareRuns } from "./comparison.js"

const PROMPT_SHA = "ab".repeat(32)

function metric(name, score, success, extra = {}) {
  return {
    name,
    threshold: extra.threshold ?? 0.5,
    success,
    score,
    reason: null,
    evaluation_model: null,
    error: extra.error ?? null,
  }
}

function configuredMetrics(threshold = 0.5) {
  return [...STAGE1_METRICS, ...STAGE2_METRICS].map((name) => ({ name, threshold }))
}

function shell(overrides = {}) {
  return {
    schema_version: "agenteval-run-v1",
    run_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    created_at: "2026-11-09T12:00:00+05:30",
    status: "completed",
    dataset: {
      id: "original-seven-goldens",
      version: null,
      case_count: 1,
      dataset_v1_used: false,
      reference_date: null,
    },
    agent: { provider: "groq", model: "openai/gpt-oss-120b", temperature: 0 },
    judge: { provider: "nvidia", model: "nvidia/nemotron-3-ultra-550b-a55b", temperature: 0 },
    prompt: { version: null, sha256: PROMPT_SHA },
    runner: { entrypoint: "evaluations/eval_all.py", remaining_only: false },
    configuration: {
      use_cache: false,
      write_cache: false,
      run_async: false,
      inspect_after_run: false,
      metrics: configuredMetrics(),
    },
    aggregates: {
      stage1: [{ name: "Task Completion", scores: [0], passes: 0, fails: 1, derived_mean: 0 }],
      stage2: [{ name: "Tool Correctness", scores: [0], passes: 0, fails: 1, derived_mean: 0 }],
    },
    cases: [],
    ...overrides,
  }
}

function goldenCase(ordinal, input, extras = {}) {
  return {
    ordinal,
    record_id: extras.record_id ?? null,
    case_status: extras.case_status ?? "completed",
    input,
    expected_output: extras.expected_output ?? "synthetic expected answer",
    expected_tools: extras.expected_tools ?? null,
    thread_id: `thread-${ordinal}`,
    stage1_metrics: extras.stage1 ?? [],
    stage2_metrics: extras.stage2 ?? [],
    stage1_trace: { uuid: `trace-${ordinal}` },
  }
}

function v1Dataset(caseCount) {
  return {
    id: "agenteval-dataset-v1",
    version: "agenteval-dataset-v1",
    case_count: caseCount,
    dataset_v1_used: true,
    reference_date: "2026-11-04",
  }
}

function freeze(value) {
  if (!value || typeof value !== "object" || Object.isFrozen(value)) return value
  for (const child of Object.values(value)) freeze(child)
  return Object.freeze(value)
}

function row(result, name, key) {
  const metricComparison = result.metrics.find((item) => item.name === name)
  assert.ok(metricComparison, name)
  const match = metricComparison.cases.find((item) => item.key === key)
  assert.ok(match, `${key} on ${name}`)
  return match
}

function traceMetrics(result) {
  return result.metrics.filter((item) => STAGE1_METRICS.includes(item.name))
}

function toolPair(baselineMetric, candidateMetric, extras = {}) {
  const input = extras.input ?? "I am user123, I would like a refund for the book and the pen"
  const baseline = shell({
    cases: [
      goldenCase(extras.baselineOrdinal ?? 0, input, {
        record_id: extras.record_id ?? null,
        case_status: extras.baselineStatus ?? "completed",
        stage2: baselineMetric ? [baselineMetric] : [],
        stage1: extras.baselineStage1 ?? [],
      }),
    ],
    ...extras.baseline,
  })
  const candidate = shell({
    cases: [
      goldenCase(extras.candidateOrdinal ?? 0, extras.candidateInput ?? input, {
        record_id: extras.candidateRecordId ?? extras.record_id ?? null,
        case_status: extras.candidateStatus ?? "completed",
        stage2: candidateMetric ? [candidateMetric] : [],
        stage1: extras.candidateStage1 ?? [],
      }),
    ],
    ...extras.candidate,
  })
  return { baseline, candidate, result: compareRuns(baseline, candidate) }
}

test("original-seven cases pair when ordinal and input match", () => {
  const { result } = toolPair(metric("Tool Correctness", 1, true), metric("Tool Correctness", 1, true))
  assert.equal(result.identity_rule, "ordinal_and_input")
  assert.equal(result.compatibility, "fully_comparable")
  assert.deepEqual(result.reasons, [])
  assert.equal(result.coverage.paired.length, 1)
  assert.equal(result.coverage.paired[0].key, "ordinal:0")
  assert.equal(result.coverage.baseline_only.length, 0)
  assert.equal(result.coverage.candidate_only.length, 0)
  assert.equal(row(result, "Tool Correctness", "ordinal:0").classification, "unchanged_passing")
})

test("the same original-seven ordinal does not pair when the input changes", () => {
  const { result } = toolPair(
    metric("Tool Correctness", 1, true),
    metric("Tool Correctness", 0, false),
    { candidateInput: "A different refund request" },
  )
  assert.equal(result.coverage.paired.length, 0)
  assert.equal(result.coverage.baseline_only.length, 1)
  assert.equal(result.coverage.candidate_only.length, 1)
  assert.equal(result.metrics.find((item) => item.name === "Tool Correctness").transitions.newly_failing, 0)
  assert.equal(result.cases.every((item) => item.classification === "coverage_difference"), true)
  assert.equal(result.compatibility, "partially_comparable")
})

test("dataset v1 cases pair by record id when ordinals differ", () => {
  const baseline = shell({
    dataset: v1Dataset(2),
    cases: [
      goldenCase(0, "refund the book", {
        record_id: "row-a",
        stage2: [metric("Tool Correctness", 1, true)],
      }),
      goldenCase(1, "refund the pen", {
        record_id: "row-b",
        stage2: [metric("Tool Correctness", 0, false)],
      }),
    ],
  })
  const candidate = shell({
    dataset: v1Dataset(2),
    cases: [
      goldenCase(0, "refund the pen", {
        record_id: "row-b",
        stage2: [metric("Tool Correctness", 0, false)],
      }),
      goldenCase(4, "refund the book", {
        record_id: "row-a",
        stage2: [metric("Tool Correctness", 1, true)],
      }),
    ],
  })
  const result = compareRuns(baseline, candidate)
  assert.equal(result.identity_rule, "record_id")
  assert.deepEqual(
    result.coverage.paired.map((item) => item.key),
    ["record:row-a", "record:row-b"],
  )
  const book = result.coverage.paired[0]
  assert.equal(book.baseline.ordinal, 0)
  assert.equal(book.candidate.ordinal, 4)
  assert.equal(book.baseline.record_id, "row-a")
  assert.notEqual(book.baseline.record_id, result.coverage.paired[1].baseline.record_id)
  assert.equal(row(result, "Tool Correctness", "record:row-a").classification, "unchanged_passing")
  assert.equal(row(result, "Tool Correctness", "record:row-b").classification, "unchanged_failing")
})

test("original-seven and dataset v1 are incompatible and are not paired", () => {
  const baseline = shell({
    cases: [goldenCase(0, "shared wording", { stage2: [metric("Tool Correctness", 1, true)] })],
  })
  const candidate = shell({
    dataset: v1Dataset(1),
    cases: [
      goldenCase(0, "shared wording", {
        record_id: "row-a",
        stage2: [metric("Tool Correctness", 0, false)],
      }),
    ],
  })
  const result = compareRuns(baseline, candidate)
  assert.equal(result.compatibility, "incompatible")
  assert.equal(result.identity_rule, "not_paired")
  assert.equal(result.dataset.same_identity, false)
  assert.ok(result.reasons.includes("dataset.id differs"))
  assert.ok(result.reasons.includes("dataset.version differs"))
  assert.equal(result.coverage.paired.length, 0)
  assert.equal(result.metrics.every((item) => item.transitions.newly_failing === 0), true)
  assert.match(result.coverage.note, /not regressions/)
})

test("a shorter dataset v1 case list is coverage and not an extra regression", () => {
  const sharedInput = "I am user124, I would like a refund for the notebook"
  const baseline = shell({
    dataset: v1Dataset(26),
    cases: [
      goldenCase(0, sharedInput, {
        record_id: "d6-01",
        stage2: [metric("Tool Correctness", 1, true)],
      }),
      goldenCase(1, "I am user131, I would like a refund for the desk_lamp", {
        record_id: "d6-09",
        stage2: [metric("Tool Correctness", 0, false)],
      }),
    ],
  })
  const candidate = shell({
    dataset: v1Dataset(26),
    run_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
    cases: [
      goldenCase(0, sharedInput, {
        record_id: "d6-01",
        stage2: [metric("Tool Correctness", 1, true)],
      }),
    ],
  })
  const result = compareRuns(baseline, candidate)
  assert.equal(result.identity_rule, "record_id")
  assert.equal(result.dataset.baseline.case_count, 26)
  assert.equal(result.dataset.candidate.case_count, 26)
  assert.equal(result.coverage.paired.length, 1)
  assert.equal(result.coverage.baseline_only.length, 1)
  assert.equal(result.coverage.baseline_only[0].record_id, "d6-09")
  assert.equal(result.coverage.candidate_only.length, 0)
  const unmatched = result.cases.find((item) => item.relationship === "baseline_only")
  assert.equal(unmatched.classification, "coverage_difference")
  const tool = result.metrics.find((item) => item.name === "Tool Correctness")
  assert.equal(tool.cases.length, 1)
  assert.equal(tool.transitions.newly_failing, 0)
  assert.equal(row(result, "Tool Correctness", "record:d6-01").classification, "unchanged_passing")
})

test("the same dataset id with a different version is not paired", () => {
  const baseline = shell({ dataset: v1Dataset(1), cases: [goldenCase(0, "refund", { record_id: "row-a" })] })
  const candidate = shell({
    dataset: { ...v1Dataset(1), version: "agenteval-dataset-v1-edited" },
    cases: [goldenCase(3, "refund", { record_id: "row-a" })],
  })
  const result = compareRuns(baseline, candidate)
  assert.equal(result.compatibility, "incompatible")
  assert.deepEqual(result.reasons, ["dataset.version differs"])
  assert.equal(result.coverage.paired.length, 0)
  assert.equal(result.coverage.baseline_only[0].record_id, "row-a")
  assert.equal(result.coverage.candidate_only[0].record_id, "row-a")
})

test("a different schema version is not paired", () => {
  const baseline = shell({ cases: [goldenCase(0, "refund")] })
  const candidate = shell({ schema_version: "agenteval-run-v0", cases: [goldenCase(0, "refund")] })
  const result = compareRuns(baseline, candidate)
  assert.equal(result.compatibility, "incompatible")
  assert.deepEqual(result.reasons, ["schema_version differs"])
  assert.equal(result.coverage.paired.length, 0)
})

test("a case present on only one side is a coverage difference", () => {
  const baseline = shell({
    dataset: { ...shell().dataset, case_count: 2 },
    cases: [
      goldenCase(0, "refund the book", { stage2: [metric("Tool Correctness", 1, true)] }),
      goldenCase(1, "refund the pen", { stage2: [metric("Tool Correctness", 1, true)] }),
    ],
  })
  const candidate = shell({
    dataset: { ...shell().dataset, case_count: 2 },
    cases: [
      goldenCase(0, "refund the book", { stage2: [metric("Tool Correctness", 1, true)] }),
      goldenCase(2, "refund the notebook", { stage2: [metric("Tool Correctness", 0, false)] }),
    ],
  })
  const result = compareRuns(baseline, candidate)
  assert.equal(result.coverage.paired.length, 1)
  assert.equal(result.coverage.baseline_only.length, 1)
  assert.equal(result.coverage.baseline_only[0].input, "refund the pen")
  assert.equal(result.coverage.candidate_only[0].input, "refund the notebook")
  assert.equal(result.cases.filter((item) => item.classification === "coverage_difference").length, 2)
  assert.equal(result.metrics.find((item) => item.name === "Tool Correctness").transitions.newly_failing, 0)
  assert.equal(result.compatibility, "partially_comparable")
  assert.match(result.coverage.note, /baseline lists 2 cases/)
  assert.match(result.coverage.note, /candidate lists 2 cases/)
  assert.doesNotMatch(result.coverage.note, /better|worse/)
})

test("true to false is newly failing", () => {
  const { result } = toolPair(metric("Tool Correctness", 1, true), metric("Tool Correctness", 0.25, false))
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "newly_failing")
  assert.equal(match.transition, "newly_failing")
  assert.equal(match.baseline.success, true)
  assert.equal(match.candidate.success, false)
})

test("false to true is newly passing", () => {
  const { result } = toolPair(metric("Tool Correctness", 0.25, false), metric("Tool Correctness", 1, true))
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "newly_passing")
  assert.equal(match.transition, "newly_passing")
})

test("true to true is unchanged passing", () => {
  const { result } = toolPair(metric("Tool Correctness", 1, true), metric("Tool Correctness", 1, true))
  assert.equal(row(result, "Tool Correctness", "ordinal:0").classification, "unchanged_passing")
})

test("false to false is unchanged failing", () => {
  const { result } = toolPair(metric("Tool Correctness", 0.25, false), metric("Tool Correctness", 0.2, false))
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "unchanged_failing")
  assert.equal(match.transition, "unchanged_failing")
})

test("score movement on an unchanged pass is not a regression", () => {
  const { result } = toolPair(metric("Tool Correctness", 1, true), metric("Tool Correctness", 0.5, true))
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "unchanged_passing")
  assert.equal(match.score_movement, -0.5)
  assert.equal(Object.hasOwn(match, "improvement"), false)
  assert.equal(result.metrics.find((item) => item.name === "Tool Correctness").transitions.newly_failing, 0)
  assert.equal(Object.hasOwn(result.metrics[0], "derived_mean"), false)
})

test("a score of zero with success false remains a failure", () => {
  const { result } = toolPair(metric("Tool Correctness", 0, false), metric("Tool Correctness", 0, false))
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "unchanged_failing")
  assert.equal(match.baseline.score, 0)
  assert.equal(match.candidate.score, 0)
  assert.equal(match.baseline.state, "scored_fail")
  assert.equal(match.score_movement, 0)
})

test("a null score stays null and is not a pass or fail transition", () => {
  const { result } = toolPair(
    metric("Tool Correctness", null, false),
    metric("Tool Correctness", 0, false),
  )
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.baseline.score, null)
  assert.equal(match.baseline.state, "missing")
  assert.equal(match.classification, "insufficient_evidence")
  assert.equal(match.transition, null)
  assert.equal(match.score_movement, null)
})

test("a missing verdict is insufficient evidence", () => {
  const { result } = toolPair(null, metric("Tool Correctness", 1, true))
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.baseline.state, "not_scored")
  assert.equal(match.baseline.score, null)
  assert.equal(match.classification, "insufficient_evidence")
  assert.equal(match.transition, null)
  assert.equal(result.cases[0].classification, null)
  assert.equal(result.cases[0].relationship, "paired")
})

test("an evaluation error does not become a pass or fail transition", () => {
  const { result } = toolPair(
    metric("Tool Correctness", 0, false, { error: "schema failed" }),
    metric("Tool Correctness", 1, true),
  )
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "evaluation_error")
  assert.equal(match.transition, null)
  assert.equal(match.baseline.state, "metric_error")
  assert.equal(match.baseline.error, "schema failed")
  assert.equal(match.baseline.score, 0)
  assert.equal(result.metrics.find((item) => item.name === "Tool Correctness").transitions.newly_failing, 0)
})

test("success null with a numeric score is not a pass or fail transition", () => {
  const { result } = toolPair(
    metric("Tool Correctness", 0.5, null),
    metric("Tool Correctness", 1, null),
  )
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.baseline.state, "scored")
  assert.equal(match.candidate.state, "scored")
  assert.equal(match.classification, "insufficient_evidence")
  assert.equal(match.transition, null)
  assert.equal(match.score_movement, 0.5)
})

test("a not_run case is insufficient evidence and stays paired", () => {
  const { result } = toolPair(
    metric("Tool Correctness", 0, false),
    metric("Tool Correctness", 0, false),
    { baselineStatus: "not_run", candidateStatus: "not_run" },
  )
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "insufficient_evidence")
  assert.equal(result.coverage.paired.length, 1)
  assert.equal(result.coverage.baseline_only.length, 0)
  assert.equal(result.coverage.insufficient_execution.length, 1)
  assert.equal(result.coverage.insufficient_execution[0].baseline_status, "not_run")
  assert.equal(result.cases[0].relationship, "paired")
})

test("compareRuns returns the seven metrics once in report order", () => {
  const { result } = toolPair(metric("Tool Correctness", 1, true), metric("Tool Correctness", 0, false), {
    baselineStage1: [metric("Task Completion", 1, true)],
    candidateStage1: [metric("Task Completion", 1, true)],
  })
  const names = result.metrics.map((item) => item.name)
  assert.deepEqual(names, [...STAGE1_METRICS, ...STAGE2_METRICS])
  assert.equal(new Set(names).size, 7)
  assert.equal(Object.hasOwn(result, "stage1"), false)
  assert.equal(Object.hasOwn(result, "stage2"), false)
  assert.equal(result.metrics.find((item) => item.name === "Task Completion").transitions.newly_failing, 0)
  assert.equal(result.metrics.find((item) => item.name === "Tool Correctness").transitions.newly_failing, 1)
  assert.equal(result.metrics.find((item) => item.name === "Task Completion").transitions.unchanged_passing, 1)
  assert.deepEqual(result.cases[0].metrics.map((item) => item.name), names)
  assert.equal(Object.hasOwn(result.cases[0], "stage1"), false)
  assert.equal(Object.hasOwn(result.cases[0], "stage2"), false)
  assert.equal(Object.hasOwn(result, "derived_mean"), false)
})

test("a changed threshold is exposed and does not recompute success", () => {
  const baseline = shell({
    cases: [goldenCase(0, "refund the book", { stage2: [metric("Tool Correctness", 0.6, true)] })],
  })
  const candidate = shell({
    configuration: {
      ...shell().configuration,
      metrics: configuredMetrics().map((item) =>
        item.name === "Tool Correctness" ? { ...item, threshold: 0.9 } : item,
      ),
    },
    cases: [
      goldenCase(0, "refund the book", {
        stage2: [metric("Tool Correctness", 0.6, true, { threshold: 0.9 })],
      }),
    ],
  })
  const result = compareRuns(baseline, candidate)
  const section = result.metrics.find((item) => item.name === "Tool Correctness")
  const match = section.cases[0]
  assert.equal(result.compatibility, "partially_comparable")
  assert.equal(section.threshold_changed, true)
  assert.equal(section.baseline_configuration_threshold, 0.5)
  assert.equal(section.candidate_configuration_threshold, 0.9)
  assert.equal(match.classification, "unchanged_passing")
  assert.equal(match.candidate.success, true)
  assert.equal(match.candidate.score, 0.6)
  assert.ok(result.execution_differences.some((item) => item.field === "configuration.metrics.Tool Correctness.threshold"))
  assert.ok(result.reasons.includes("configuration.metrics.Tool Correctness.threshold differs"))
})

test("prompt digest and model changes stay visible and the shared case is still compared", () => {
  const { result } = toolPair(metric("Tool Correctness", 1, true), metric("Tool Correctness", 0, false), {
    candidate: {
      prompt: { version: null, sha256: "cd".repeat(32) },
      agent: { provider: "groq", model: "other-agent", temperature: 0 },
      judge: { provider: "nvidia", model: "other-judge", temperature: 0 },
    },
  })
  assert.equal(result.compatibility, "partially_comparable")
  assert.ok(result.reasons.includes("prompt.sha256 differs"))
  assert.ok(result.reasons.includes("agent.model differs"))
  assert.ok(result.reasons.includes("judge.model differs"))
  assert.equal(result.execution_differences.find((item) => item.field === "agent.model").candidate, "other-agent")
  assert.equal(row(result, "Tool Correctness", "ordinal:0").classification, "newly_failing")
})

test("remaining_only does not turn a missing stage 1 into a failure", () => {
  const failedStage1 = shell({
    cases: [
      goldenCase(0, "refund the book", {
        stage1: [metric("Task Completion", 0, false)],
        stage2: [metric("Tool Correctness", 1, true)],
      }),
    ],
  })
  const skippedStage1 = shell({
    runner: { entrypoint: "evaluations/eval_all.py", remaining_only: true },
    cases: [goldenCase(0, "refund the book", {
      stage2: [metric("Task Completion", 1, true), metric("Tool Correctness", 0, false)],
    })],
  })
  const againstSkipped = compareRuns(failedStage1, skippedStage1)
  const task = row(againstSkipped, "Task Completion", "ordinal:0")
  assert.equal(task.classification, "insufficient_evidence")
  assert.equal(task.transition, null)
  assert.equal(task.candidate.score, null)
  assert.equal(task.score_movement, null)
  assert.equal(traceMetrics(againstSkipped).every((item) => item.candidate_not_run), true)
  assert.equal(traceMetrics(againstSkipped).every((item) => item.transitions.newly_failing === 0), true)
  assert.equal(row(againstSkipped, "Tool Correctness", "ordinal:0").classification, "newly_failing")

  const bothSkipped = compareRuns(
    shell({
      runner: { entrypoint: "evaluations/eval_all.py", remaining_only: true },
      cases: [goldenCase(0, "refund the book", {
        stage2: [metric("Task Completion", 1, true), metric("Tool Correctness", 1, true)],
      })],
    }),
    shell({
      runner: { entrypoint: "evaluations/eval_all.py", remaining_only: true },
      cases: [goldenCase(0, "refund the book", {
        stage2: [metric("Task Completion", 0, false), metric("Tool Correctness", 0, false)],
      })],
    }),
  )
  assert.equal(bothSkipped.compatibility, "fully_comparable")
  assert.equal(traceMetrics(bothSkipped).every((item) => item.baseline_not_run && item.candidate_not_run), true)
  assert.equal(traceMetrics(bothSkipped).every((item) => item.transitions.newly_failing === 0), true)
  assert.equal(traceMetrics(bothSkipped).every((item) => item.transitions.unchanged_failing === 0), true)
  assert.equal(row(bothSkipped, "Task Completion", "ordinal:0").classification, "insufficient_evidence")
  assert.equal(row(bothSkipped, "Task Completion", "ordinal:0").score_movement, null)
  assert.equal(row(bothSkipped, "Tool Correctness", "ordinal:0").classification, "newly_failing")
})

test("aggregate score indexes are not case comparisons", () => {
  const { result } = toolPair(metric("Tool Correctness", 1, true), metric("Tool Correctness", 1, true))
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "unchanged_passing")
  assert.equal(match.baseline.score, 1)
  assert.equal(result.metrics.find((item) => item.name === "Tool Correctness").transitions.unchanged_failing, 0)
})

test("a dataset v1 input change stays paired and is not a pass or fail transition", () => {
  const baseline = shell({
    dataset: v1Dataset(1),
    cases: [
      goldenCase(0, "refund the book", {
        record_id: "row-a",
        stage2: [metric("Tool Correctness", 1, true)],
      }),
    ],
  })
  const candidate = shell({
    dataset: v1Dataset(1),
    cases: [
      goldenCase(2, "refund something else", {
        record_id: "row-a",
        stage2: [metric("Tool Correctness", 0, false)],
      }),
    ],
  })
  const result = compareRuns(baseline, candidate)
  const match = row(result, "Tool Correctness", "record:row-a")
  assert.equal(result.coverage.paired.length, 1)
  assert.equal(result.coverage.paired[0].input_match, false)
  assert.equal(match.classification, "definition_changed")
  assert.equal(match.transition, null)
  assert.equal(match.score_movement, null)
  assert.equal(match.baseline.score, 1)
  assert.equal(match.baseline.success, true)
  assert.equal(match.candidate.score, 0)
  assert.equal(match.candidate.success, false)
  assert.deepEqual(match.changed_fields, ["input"])
  assert.equal(result.cases[0].classification, "definition_changed")
  assert.deepEqual(result.coverage.definition_changes[0].changed_fields, ["input"])
  assert.ok(result.reasons.includes("case record:row-a definition changed: input"))
})

const PASS_FAIL = new Set(["newly_failing", "newly_passing", "unchanged_passing", "unchanged_failing"])

const HISTORY_TOOL = [{ name: "get_user_purchase_history", arguments: { user: "user123" } }]
const REFUND_TOOL = [{ name: "issue_refund_ticket", arguments: { ticket: "A1" } }]

function assertNoPassFail(result) {
  for (const metricComparison of result.metrics) {
      assert.equal(metricComparison.transitions.newly_failing, 0)
      assert.equal(metricComparison.transitions.newly_passing, 0)
      assert.equal(metricComparison.transitions.unchanged_passing, 0)
      assert.equal(metricComparison.transitions.unchanged_failing, 0)
      for (const item of metricComparison.cases) {
        assert.equal(PASS_FAIL.has(item.classification), false)
        assert.equal(item.transition, null)
        assert.equal(item.score_movement, null)
      }
  }
}

function definedRuns({ dataset, baselineCase, candidateCase, candidateConfiguration }) {
  const baseline = shell({
    dataset,
    cases: [baselineCase],
  })
  const candidate = shell({
    dataset,
    cases: [candidateCase],
    ...(candidateConfiguration ? { configuration: candidateConfiguration } : {}),
  })
  return compareRuns(baseline, candidate)
}

test("a dataset v1 expected_output change is definition_changed and keeps the stored evidence", () => {
  const result = definedRuns({
    dataset: v1Dataset(1),
    baselineCase: goldenCase(0, "refund the book", {
      record_id: "row-a",
      expected_output: "approve the refund",
      expected_tools: HISTORY_TOOL,
      stage1: [metric("Task Completion", 1, true)],
      stage2: [metric("Tool Correctness", 1, true)],
    }),
    candidateCase: goldenCase(3, "refund the book", {
      record_id: "row-a",
      expected_output: "reject the refund",
      expected_tools: HISTORY_TOOL,
      stage1: [metric("Task Completion", 0, false)],
      stage2: [metric("Tool Correctness", 0, false)],
    }),
  })
  const match = row(result, "Tool Correctness", "record:row-a")
  assert.equal(result.cases[0].classification, "definition_changed")
  assert.deepEqual(result.cases[0].changed_fields, ["expected_output"])
  assert.deepEqual(result.coverage.definition_changes[0].changed_fields, ["expected_output"])
  assert.equal(match.classification, "definition_changed")
  assert.equal(match.baseline.score, 1)
  assert.equal(match.candidate.score, 0)
  assert.equal(match.candidate.success, false)
  assertNoPassFail(result)
  assert.ok(result.reasons.includes("case record:row-a definition changed: expected_output"))
})

test("a dataset v1 expected_tools change is definition_changed", () => {
  const result = definedRuns({
    dataset: v1Dataset(1),
    baselineCase: goldenCase(0, "refund the book", {
      record_id: "row-a",
      expected_output: "approve the refund",
      expected_tools: HISTORY_TOOL,
      stage2: [metric("Tool Correctness", 1, true)],
    }),
    candidateCase: goldenCase(1, "refund the book", {
      record_id: "row-a",
      expected_output: "approve the refund",
      expected_tools: REFUND_TOOL,
      stage2: [metric("Tool Correctness", 0, false)],
    }),
  })
  assert.deepEqual(row(result, "Tool Correctness", "record:row-a").changed_fields, ["expected_tools"])
  assert.deepEqual(result.coverage.definition_changes[0].changed_fields, ["expected_tools"])
  assert.equal(result.coverage.definition_changes[0].baseline.expected_tools[0].name, "get_user_purchase_history")
  assert.equal(result.coverage.definition_changes[0].candidate.expected_tools[0].name, "issue_refund_ticket")
  assertNoPassFail(result)
})

test("an original-seven expected_output change stays paired and is not a regression", () => {
  const result = definedRuns({
    dataset: shell().dataset,
    baselineCase: goldenCase(0, "refund the book", {
      expected_output: "approve the refund",
      expected_tools: HISTORY_TOOL,
      stage2: [metric("Tool Correctness", 1, true)],
    }),
    candidateCase: goldenCase(0, "refund the book", {
      expected_output: "reject the refund",
      expected_tools: HISTORY_TOOL,
      stage2: [metric("Tool Correctness", 0, false)],
    }),
  })
  assert.equal(result.identity_rule, "ordinal_and_input")
  assert.equal(result.coverage.paired.length, 1)
  assert.equal(result.coverage.baseline_only.length, 0)
  assert.deepEqual(result.cases[0].changed_fields, ["expected_output"])
  assert.equal(row(result, "Tool Correctness", "ordinal:0").score_movement, null)
  assertNoPassFail(result)
})

test("an original-seven expected_tools change stays paired and is not a regression", () => {
  const result = definedRuns({
    dataset: shell().dataset,
    baselineCase: goldenCase(0, "refund the book", {
      expected_output: "approve the refund",
      expected_tools: HISTORY_TOOL,
      stage1: [metric("Task Completion", 1, true)],
      stage2: [metric("Tool Correctness", 1, true)],
    }),
    candidateCase: goldenCase(0, "refund the book", {
      expected_output: "approve the refund",
      expected_tools: REFUND_TOOL,
      stage1: [metric("Task Completion", 0, false)],
      stage2: [metric("Tool Correctness", 0, false)],
    }),
  })
  assert.deepEqual(result.coverage.definition_changes[0].changed_fields, ["expected_tools"])
  assert.equal(result.cases[0].classification, "definition_changed")
  assertNoPassFail(result)
})

test("an original-seven input change at the same ordinal stays coverage and names the definition", () => {
  const result = definedRuns({
    dataset: shell().dataset,
    baselineCase: goldenCase(2, "refund the book", {
      expected_output: "approve the refund",
      expected_tools: HISTORY_TOOL,
      stage2: [metric("Tool Correctness", 1, true)],
    }),
    candidateCase: goldenCase(2, "refund the pen", {
      expected_output: "reject the refund",
      expected_tools: REFUND_TOOL,
      stage2: [metric("Tool Correctness", 0, false)],
    }),
  })
  assert.equal(result.coverage.paired.length, 0)
  assert.equal(result.coverage.baseline_only[0].ordinal, 2)
  assert.equal(result.coverage.candidate_only[0].ordinal, 2)
  assert.equal(result.cases.every((item) => item.classification === "coverage_difference"), true)
  assert.equal(result.coverage.definition_changes.length, 1)
  assert.equal(result.coverage.definition_changes[0].relationship, "unpaired_ordinal")
  assert.deepEqual(result.coverage.definition_changes[0].changed_fields, ["input", "expected_output", "expected_tools"])
  assert.ok(result.reasons.includes("ordinal 2 definition changed: input, expected_output, expected_tools"))
  assert.equal(result.metrics.every((item) => item.cases.length === 0), true)
  assertNoPassFail(result)
})

test("identical configured thresholds with a missing verdict do not report a threshold change", () => {
  const missingCandidate = toolPair(metric("Tool Correctness", 1, true), null)
  const missingBaseline = toolPair(null, metric("Tool Correctness", 0, false))
  for (const { result } of [missingCandidate, missingBaseline]) {
    const section = result.metrics.find((item) => item.name === "Tool Correctness")
    assert.equal(section.baseline_configuration_threshold, 0.5)
    assert.equal(section.candidate_configuration_threshold, 0.5)
    assert.equal(section.threshold_changed, false)
  }
  const notRun = toolPair(metric("Tool Correctness", 1, true), metric("Tool Correctness", 0, false, { threshold: 0.9 }), {
    candidateStatus: "not_run",
  })
  const section = notRun.result.metrics.find((item) => item.name === "Tool Correctness")
  assert.equal(section.threshold_changed, false)
  assert.equal(section.cases[0].classification, "insufficient_evidence")
  assert.equal(section.cases[0].transition, null)
})

test("a configured threshold change is still detected when one verdict is missing", () => {
  const result = definedRuns({
    dataset: shell().dataset,
    candidateConfiguration: {
      ...shell().configuration,
      metrics: configuredMetrics().map((item) =>
        item.name === "Tool Correctness" ? { ...item, threshold: 0.9 } : item,
      ),
    },
    baselineCase: goldenCase(0, "refund the book", {
      stage2: [metric("Tool Correctness", 0.6, true)],
    }),
    candidateCase: goldenCase(0, "refund the book"),
  })
  const section = result.metrics.find((item) => item.name === "Tool Correctness")
  assert.equal(section.threshold_changed, true)
  assert.equal(section.baseline_configuration_threshold, 0.5)
  assert.equal(section.candidate_configuration_threshold, 0.9)
  assert.equal(section.cases[0].baseline.success, true)
  assert.equal(section.cases[0].classification, "insufficient_evidence")
})

test("an unsupported dataset id is incompatible and is not paired", () => {
  const custom = {
    ...shell().dataset,
    id: "custom-dataset",
  }
  const result = definedRuns({
    dataset: custom,
    baselineCase: goldenCase(0, "refund the book", {
      record_id: "row-a",
      stage2: [metric("Tool Correctness", 1, true)],
    }),
    candidateCase: goldenCase(0, "refund the book", {
      record_id: "row-a",
      stage2: [metric("Tool Correctness", 0, false)],
    }),
  })
  assert.equal(result.compatibility, "incompatible")
  assert.equal(result.identity_rule, "unsupported")
  assert.equal(result.coverage.paired.length, 0)
  assert.equal(result.coverage.definition_changes.length, 0)
  assert.deepEqual(result.reasons, ['dataset.id "custom-dataset" is unsupported'])
  assert.equal(result.metrics.every((item) => item.transitions.newly_failing === 0), true)

  const mixed = compareRuns(
    shell({ cases: [goldenCase(0, "refund the book", { stage2: [metric("Tool Correctness", 1, true)] })] }),
    shell({
      dataset: custom,
      cases: [goldenCase(0, "refund the book", { stage2: [metric("Tool Correctness", 0, false)] })],
    }),
  )
  assert.equal(mixed.compatibility, "incompatible")
  assert.equal(mixed.identity_rule, "unsupported")
  assert.equal(mixed.coverage.paired.length, 0)
  assert.ok(mixed.reasons.some((reason) => reason.includes("unsupported")))
})

test("comparison leaves both run objects unchanged", () => {
  const baseline = freeze(
    shell({
      cases: [goldenCase(0, "refund the book", { stage2: [metric("Tool Correctness", 1, true)] })],
    }),
  )
  const candidate = freeze(
    shell({
      cases: [goldenCase(0, "refund the book", { stage2: [metric("Tool Correctness", 0, false)] })],
    }),
  )
  const baselineBefore = JSON.parse(JSON.stringify(baseline))
  const candidateBefore = JSON.parse(JSON.stringify(candidate))
  const result = compareRuns(baseline, candidate)
  result.metrics.find((item) => item.name === "Tool Correctness").cases[0].candidate.score = 99
  assert.deepEqual(baseline, baselineBefore)
  assert.deepEqual(candidate, candidateBefore)
  assert.equal(candidate.cases[0].stage2_metrics[0].score, 0)
})

test("a trace metric keeps the stage 1 verdict when the stage 2 copy differs", () => {
  const result = compareRuns(
    shell({
      cases: [goldenCase(0, "refund the book", {
        stage1: [metric("Task Completion", 0.2, false)],
        stage2: [metric("Task Completion", 0.9, true), metric("Tool Correctness", 1, true)],
      })],
    }),
    shell({
      cases: [goldenCase(0, "refund the book", {
        stage1: [metric("Task Completion", 0.4, false)],
        stage2: [metric("Task Completion", 1, true), metric("Tool Correctness", 1, true)],
      })],
    }),
  )
  const task = row(result, "Task Completion", "ordinal:0")
  assert.equal(task.classification, "unchanged_failing")
  assert.equal(task.baseline.score, 0.2)
  assert.equal(task.candidate.score, 0.4)
  assert.equal(task.baseline.success, false)
  assert.equal(task.score_movement, 0.2)
  assert.equal(row(result, "Tool Correctness", "ordinal:0").classification, "unchanged_passing")
})

test("a trace metric uses stage 2 when the stage 1 object is absent", () => {
  const result = compareRuns(
    shell({
      cases: [goldenCase(0, "refund the book", {
        stage2: [metric("Task Completion", 0.2, false)],
      })],
    }),
    shell({
      cases: [goldenCase(0, "refund the book", {
        stage2: [metric("Task Completion", 0.9, true)],
      })],
    }),
  )
  const task = row(result, "Task Completion", "ordinal:0")
  assert.equal(task.classification, "newly_passing")
  assert.equal(task.baseline.score, 0.2)
  assert.equal(task.candidate.score, 0.9)
  assert.equal(result.metrics.find((item) => item.name === "Step Efficiency").baseline_not_run, true)
  assert.equal(result.metrics.find((item) => item.name === "Step Efficiency").transitions.newly_failing, 0)
})

test("outcome metrics use stage 2 and ignore a stage 1 copy", () => {
  const result = compareRuns(
    shell({
      cases: [goldenCase(0, "refund the book", {
        stage1: [
          metric("Argument Correctness", 0.1, false),
          metric("Tool Correctness", 0, false),
          metric("Answer Correctness [GEval]", 0, false),
        ],
        stage2: [
          metric("Argument Correctness", 0.75, true),
          metric("Tool Correctness", 1, true),
          metric("Answer Correctness [GEval]", 0.8, true),
        ],
      })],
    }),
    shell({
      cases: [goldenCase(0, "refund the book", {
        stage1: [metric("Argument Correctness", 0, false)],
        stage2: [
          metric("Argument Correctness", 0.75, true),
          metric("Tool Correctness", 1, true),
          metric("Answer Correctness [GEval]", 0.8, true),
        ],
      })],
    }),
  )
  const argument = row(result, "Argument Correctness", "ordinal:0")
  assert.equal(argument.classification, "unchanged_passing")
  assert.equal(argument.baseline.score, 0.75)
  assert.equal(row(result, "Tool Correctness", "ordinal:0").baseline.score, 1)
  assert.equal(row(result, "Answer Correctness [GEval]", "ordinal:0").baseline.score, 0.8)
  assert.equal(row(result, "Answer Correctness [GEval]", "ordinal:0").classification, "unchanged_passing")
})

test("an evaluation error with a null score has no numeric movement", () => {
  const { result } = toolPair(
    metric("Tool Correctness", null, false, { error: "empty schema" }),
    metric("Tool Correctness", 1, true),
  )
  const match = row(result, "Tool Correctness", "ordinal:0")
  assert.equal(match.classification, "evaluation_error")
  assert.equal(match.baseline.state, "metric_error")
  assert.equal(match.baseline.score, null)
  assert.equal(match.score_movement, null)
  assert.equal(match.transition, null)
  assert.equal(result.metrics.find((item) => item.name === "Tool Correctness").transitions.newly_failing, 0)
})
