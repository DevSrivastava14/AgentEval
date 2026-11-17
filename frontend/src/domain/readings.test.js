/**
 * Synthetic fixtures for dashboard readings.
 * These objects are not evaluation results and they are not saved runs.
 */

import assert from "node:assert/strict"
import test from "node:test"

import {
  STAGE1_METRICS,
  STAGE2_METRICS,
  agreesWithSummary,
  caseMetric,
  chartRows,
  failureFindings,
  historyRow,
  loadHistory,
  loadOverview,
  meanSeries,
  metricCaseLabel,
  caseVerdicts,
  metricReport,
  metricSections,
  reportTableRows,
  metricSlotStatus,
  overviewPhase,
  readingsStayWithStore,
  registerCounts,
  storedMean,
  traceReading,
} from "./readings.js"

function metric(name, score, success, extra = {}) {
  return {
    name,
    threshold: 0.5,
    success,
    score,
    reason: extra.reason ?? null,
    evaluation_model: extra.evaluation_model ?? null,
    error: extra.error ?? null,
  }
}

function shell(overrides = {}) {
  return {
    run_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    created_at: "2026-11-09T12:40:00+05:30",
    status: "completed",
    failure: null,
    dataset: {
      id: "original-seven-goldens",
      version: null,
      case_count: 1,
      dataset_v1_used: false,
      reference_date: null,
    },
    agent: { provider: "groq", model: "openai/gpt-oss-120b", temperature: 0 },
    judge: { provider: "nvidia", model: "nvidia/nemotron", temperature: 0 },
    timing: {
      total_seconds: 2,
      agent_seconds: null,
      judge_seconds: 1,
    },
    stage1: {
      status: "not_applicable",
      reason: null,
      tool_alignment: null,
    },
    aggregates: { stage1: [], stage2: [] },
    cases: [],
    ...overrides,
  }
}

test("an empty register has no latest run and no manufactured means", () => {
  const counts = registerCounts([])
  assert.deepEqual(counts, { total: 0, counts: { completed: 0, partial: 0, failed: 0 } })
  assert.equal(overviewPhase({ listPhase: "ready", detailPhase: "idle", summaries: [], latest: null }), "empty")
  assert.deepEqual(meanSeries([]), [])
  assert.equal(storedMean({ name: "Tool Correctness", scores: [null] }), null)
})

test("register counts keep completed, partial, and failed separate", () => {
  const counts = registerCounts([
    { status: "completed" },
    { status: "completed" },
    { status: "partial" },
    { status: "failed" },
  ])
  assert.equal(counts.total, 4)
  assert.deepEqual(counts.counts, { completed: 2, partial: 1, failed: 1 })
})

test("history keeps a null duration and counts only sealed cases", () => {
  const row = historyRow(
    shell({
      timing: { total_seconds: null, agent_seconds: null, judge_seconds: null },
      cases: [
        { case_status: "agent_completed" },
        { case_status: "not_run" },
        { case_status: "judge_failed" },
      ],
    }),
  )
  assert.equal(row.total_seconds, null)
  assert.equal(row.agent_seconds, null)
  assert.equal(row.judge_seconds, null)
  assert.equal(row.sealed_cases, 2)
  assert.equal(row.dataset_version, null)
  assert.equal(row.agent_model, "openai/gpt-oss-120b")
  assert.equal(row.judge_model, "nvidia/nemotron")
})

test("stage sections stay separate and missing scores are not zeroes", () => {
  const run = shell({
    aggregates: {
      stage1: [
        {
          name: "Task Completion",
          threshold: 0.5,
          scores: [1, 0],
          passes: 1,
          fails: 1,
          errors: 0,
          not_scored: 0,
          derived_mean: 0.5,
        },
      ],
      stage2: [
        {
          name: "Tool Correctness",
          threshold: 0.9,
          scores: [null],
          passes: 0,
          fails: 0,
          errors: 0,
          not_scored: 1,
        },
      ],
    },
    cases: [
      {
        ordinal: 0,
        record_id: null,
        stage1_metrics: [metric("Task Completion", 1, true)],
        stage2_metrics: [metric("Tool Correctness", null, null)],
      },
      {
        ordinal: 1,
        record_id: "row-2",
        stage1_metrics: [metric("Step Efficiency", 0, false, { reason: "stored reason" })],
        stage2_metrics: [],
      },
    ],
  })
  const board = metricSections(run)
  assert.deepEqual(
    board.stage1.map((item) => item.name),
    STAGE1_METRICS,
  )
  assert.deepEqual(
    board.stage2.map((item) => item.name),
    STAGE2_METRICS,
  )
  assert.ok(board.stage2.every((item) => !STAGE1_METRICS.includes(item.name)))
  assert.equal(board.stage1[0].cases[0].state, "scored_pass")
  assert.equal(board.stage1[1].aggregate, null)
  assert.equal(board.stage1[1].cases[0].state, "not_scored")
  assert.equal(board.stage1[1].cases[1].state, "scored_fail")
  assert.equal(board.stage1[1].cases[1].metric.score, 0)
  assert.equal(board.stage2[1].cases[0].state, "missing")
  assert.equal(chartRows(board.stage2[1])[0].score, null)
  assert.equal(chartRows(board.stage1[1])[1].score, 0)
  assert.equal(storedMean(run.aggregates.stage2[0]), null)
  assert.deepEqual(meanSeries(run.aggregates.stage1), [{ label: "Task Completion", value: 0.5 }])
  assert.equal(caseMetric(run.cases[0], "Plan Quality", "stage1_metrics").state, "not_scored")
})

test("a metric error is not reported as a zero score", () => {
  const reading = caseMetric(
    { stage2_metrics: [metric("Answer Correctness [GEval]", null, null, { error: "schema failed" })] },
    "Answer Correctness [GEval]",
    "stage2_metrics",
  )
  assert.equal(reading.state, "metric_error")
  assert.equal(reading.metric.score, null)
})

test("partial and failed runs are classified from stored statuses", () => {
  const partial = shell({
    status: "partial",
    failure: {
      phase: "judge",
      case_ordinal: null,
      error_type: "RateLimitError",
      error_message: "judge stopped",
    },
    stage1: { status: "rejected", reason: "iterator_not_finalized", tool_alignment: null },
    cases: [
      {
        ordinal: 0,
        case_status: "agent_completed",
        answer: "stored answer",
        stage1_metrics: [],
        stage2_metrics: [],
        tool_evidence: [],
      },
      {
        ordinal: 1,
        case_status: "not_run",
        answer: null,
        stage1_metrics: [],
        stage2_metrics: [],
        tool_evidence: null,
      },
    ],
  })
  const partialGroups = failureFindings(partial).map((item) => item.group)
  assert.ok(partialGroups.includes("judge"))
  assert.ok(partialGroups.includes("stage1_capture"))
  assert.ok(partialGroups.includes("incomplete"))
  assert.ok(partialGroups.includes("missing_evidence"))
  assert.ok(partialGroups.includes("not_run"))
  assert.equal(partialGroups.includes("agent"), false)

  const failed = shell({
    status: "failed",
    failure: {
      phase: "agent",
      case_ordinal: 0,
      error_type: "TimeoutError",
      error_message: "agent stopped",
    },
    cases: [
      {
        ordinal: 0,
        case_status: "agent_failed",
        answer: null,
        error: { error_type: "TimeoutError", error_message: "agent stopped" },
        stage1_metrics: [],
        stage2_metrics: [],
        tool_evidence: null,
      },
    ],
  })
  const failedFindings = failureFindings(failed)
  assert.equal(failedFindings[0].detail, "TimeoutError: agent stopped")
  assert.equal(failedFindings[0].case_ordinal, 0)
  assert.equal(failedFindings.filter((item) => item.group === "agent").length, 2)
  assert.equal(failedFindings.some((item) => item.group === "not_run"), false)
})

test("trace readings keep matched, unmatched, truncated, and absent values", () => {
  const digest = "ab".repeat(32)
  const trace = {
    uuid: "trace-1",
    status: "SUCCESS",
    start_time: "2026-11-09T12:00:00+05:30",
    end_time: "2026-11-09T12:00:02+05:30",
    llm_spans: [
      {
        name: "plan",
        model: "nvidia/nemotron",
        provider: "nvidia",
        status: "SUCCESS",
        start_time: "2026-11-09T12:00:00+05:30",
        end_time: "2026-11-09T12:00:01+05:30",
        input_token_count: 10,
        output_token_count: null,
      },
    ],
    tool_spans: [],
  }
  const matched = {
    order: 0,
    name: "get_user_purchase_history",
    tool_call_id: "call-1",
    arguments: { user: "fixture" },
    content: "prefix",
    status: "success",
    outcome: "success",
    result_name: "get_user_purchase_history",
    result_observed: true,
    matched: true,
    truncated: true,
    content_sha256: digest,
  }
  const unmatched = {
    order: 1,
    name: null,
    tool_call_id: null,
    arguments: null,
    content: "orphan result",
    status: null,
    outcome: "unmatched_result",
    result_name: null,
    result_observed: true,
    matched: false,
  }
  const reading = traceReading({
    ordinal: 3,
    tool_evidence: [matched, unmatched],
    stage1_trace: trace,
  })
  assert.equal(reading.evidence_state, "stored")
  assert.equal(reading.calls[0], matched)
  assert.equal(reading.calls[0].content, "prefix")
  assert.equal(reading.calls[0].truncated, true)
  assert.equal(reading.calls[1].outcome, "unmatched_result")
  assert.equal(reading.stage1_trace.llm_spans[0].output_token_count, null)
  assert.equal(Object.hasOwn(reading.stage1_trace, "reasoning_content"), false)
  assert.equal(traceReading({ ordinal: 1, tool_evidence: null, stage1_trace: null }).evidence_state, "not_stored")

  const findings = failureFindings(
    shell({
      cases: [
        {
          ordinal: 3,
          case_status: "completed",
          stage1_metrics: [],
          stage2_metrics: [metric("Tool Correctness", 0.2, false, { reason: "arguments differ" })],
          tool_evidence: [
            matched,
            unmatched,
            {
              order: 2,
              name: "issue_refund_ticket",
              tool_call_id: "call-2",
              arguments: {},
              content: "refund_ticket_rejected",
              status: "refund_ticket_rejected",
              outcome: "business_rejection",
              result_name: "issue_refund_ticket",
              result_observed: true,
              matched: true,
            },
            {
              order: 3,
              name: "calculate_right_refund",
              tool_call_id: "call-3",
              arguments: {},
              content: null,
              status: "error",
              outcome: "handled_error",
              result_name: null,
              result_observed: true,
              matched: true,
            },
          ],
        },
      ],
    }),
  )
  const groups = findings.map((item) => item.group)
  assert.ok(groups.includes("missing_evidence"))
  assert.ok(groups.includes("business_rejection"))
  assert.ok(groups.includes("tool_error"))
  assert.ok(groups.includes("scored_fail"))
  assert.equal(groups.includes("agent"), false)
  assert.equal(
    findings.find((item) => item.group === "scored_fail").score,
    0.2,
  )
})

test("load helpers keep an API failure distinct from an empty store", async () => {
  const empty = await loadOverview({
    getHealth: async () => ({ status: "ok" }),
    listRuns: async () => ({ runs: [] }),
    getRun: async () => {
      throw new Error("should not load a run")
    },
  })
  assert.equal(overviewPhase(empty), "empty")
  assert.equal(empty.health, "ready")

  const offline = await loadOverview({
    getHealth: async () => {
      throw new Error("down")
    },
    listRuns: async () => {
      throw new Error("Failed to fetch")
    },
    getRun: async () => null,
  })
  assert.equal(overviewPhase(offline), "error")
  assert.equal(offline.message, "Failed to fetch")
  assert.equal(offline.summaries.length, 0)

  const detailError = await loadOverview({
    getHealth: async () => ({ status: "ok" }),
    listRuns: async () => ({ runs: [{ run_id: "run-1", status: "completed" }] }),
    getRun: async () => {
      throw new Error("run_not_found")
    },
  })
  assert.equal(overviewPhase(detailError), "error")
  assert.equal(detailError.summaries.length, 1)

  let historyReads = 0
  const history = await loadHistory({
    listRuns: async () => ({ runs: [] }),
    getRun: async () => {
      historyReads += 1
      return {}
    },
  })
  assert.deepEqual(history, [])
  assert.equal(historyReads, 0)

  await assert.rejects(
    () => loadHistory({ listRuns: async () => { throw new Error("Failed to fetch") } }),
    /Failed to fetch/,
  )
})

test("pages keep the same stored scores, evidence, and failure class", () => {
  const evidence = [
    { order: 0, name: "lookup", outcome: "success", matched: true, truncated: true, content: "prefix", content_sha256: "ab" },
    { order: 1, name: "lookup", outcome: "unmatched_result", matched: false },
    { order: 2, name: "lookup", outcome: "missing_result", matched: false },
    { order: 3, name: "refund", outcome: "business_rejection", matched: true },
    { order: 4, name: "refund", outcome: "handled_error", matched: true },
  ]
  const zero = metric("Tool Correctness", 0, false)
  const missing = metric("Tool Correctness", null, null)
  const broken = metric("Tool Correctness", null, false, { error: "judge schema failed" })
  const run = shell({
    status: "partial",
    failure: {
      phase: "judge",
      case_ordinal: 1,
      error_type: "RateLimitError",
      error_message: "judge stopped",
    },
    aggregates: {
      stage1: [],
      stage2: [
        {
          name: "Tool Correctness",
          threshold: 0.5,
          scores: [0, null, null],
          passes: 0,
          fails: 1,
          errors: 1,
          not_scored: 1,
        },
      ],
    },
    cases: [
      {
        ordinal: 0,
        record_id: null,
        case_status: "completed",
        answer: "stored",
        tool_evidence: evidence,
        stage1_metrics: [],
        stage2_metrics: [zero],
        stage1_trace: null,
      },
      {
        ordinal: 1,
        record_id: null,
        case_status: "judge_failed",
        error: { error_type: "RateLimitError", error_message: "judge stopped" },
        answer: null,
        tool_evidence: [],
        stage1_metrics: [metric("Task Completion", 0, false)],
        stage2_metrics: [missing],
        stage1_trace: {
          uuid: "trace",
          status: "SUCCESS",
          llm_spans: [{ input_token_count: 4, output_token_count: null }],
          tool_spans: [],
        },
      },
      {
        ordinal: 2,
        record_id: null,
        case_status: "agent_completed",
        answer: "stored",
        tool_evidence: evidence,
        stage1_metrics: [],
        stage2_metrics: [broken],
        stage1_trace: null,
      },
      {
        ordinal: 3,
        record_id: null,
        case_status: "not_run",
        answer: null,
        tool_evidence: null,
        stage1_metrics: [],
        stage2_metrics: [],
        stage1_trace: null,
      },
    ],
  })
  const summary = {
    run_id: run.run_id,
    created_at: run.created_at,
    status: run.status,
    dataset_id: run.dataset.id,
    case_count: run.dataset.case_count,
    sealed_cases: 3,
    schema_version: "agenteval-run-v1",
  }
  run.schema_version = summary.schema_version
  assert.equal(agreesWithSummary(summary, run), true)
  assert.equal(historyRow(run).sealed_cases, summary.sealed_cases)
  assert.equal(readingsStayWithStore(run), true)

  const board = metricSections(run)
  const tool = board.stage2.find((section) => section.name === "Tool Correctness")
  assert.equal(tool.aggregate, run.aggregates.stage2[0])
  assert.equal(tool.cases[0].state, "scored_fail")
  assert.equal(tool.cases[0].metric.score, 0)
  assert.equal(chartRows(tool)[0].score, 0)
  assert.equal(tool.cases[1].state, "missing")
  assert.equal(chartRows(tool)[1].score, null)
  assert.equal(tool.cases[2].state, "metric_error")
  assert.equal(chartRows(tool)[2].score, null)
  assert.equal(tool.cases[3].state, "not_scored")
  assert.equal(chartRows(tool)[3].score, null)
  assert.equal(board.stage1[0].aggregate, null)
  assert.equal(board.stage1[0].cases[1].state, "scored_fail")
  assert.equal(board.stage1[0].cases[1].metric.score, 0)

  const traced = traceReading(run.cases[0])
  assert.equal(traced.calls, evidence)
  assert.equal(traced.calls[0].truncated, true)
  assert.equal(traceReading(run.cases[1]).stage1_trace.llm_spans[0].output_token_count, null)
  assert.equal(traceReading(run.cases[3]).evidence_state, "not_stored")

  const findings = failureFindings(run)
  const classes = findings.map((item) => `${item.group}:${item.title}:${item.case_ordinal}`)
  assert.equal(classes.filter((item) => item.startsWith("metric_error:Tool Correctness:2")).length, 1)
  assert.equal(classes.filter((item) => item.startsWith("scored_fail:Tool Correctness:2")).length, 0)
  assert.equal(classes.filter((item) => item.startsWith("scored_fail:Tool Correctness:0")).length, 1)
  assert.equal(findings.find((item) => item.group === "scored_fail" && item.case_ordinal === 0).score, 0)
  assert.equal(classes.filter((item) => item.includes("success")).length, 0)
  assert.ok(classes.some((item) => item.startsWith("missing_evidence:")))
  assert.ok(classes.some((item) => item.startsWith("business_rejection:")))
  assert.ok(classes.some((item) => item.startsWith("tool_error:")))
  assert.ok(classes.some((item) => item.startsWith("judge:")))
  assert.ok(classes.some((item) => item.startsWith("incomplete:")))
  assert.equal(classes.filter((item) => item.endsWith(":3") && item.startsWith("incomplete")).length, 0)
})

test("a single stage-2 result shows each trace metric once when stage 1 has no score", () => {
  const traced = metric("Task Completion", 0.7, false, { reason: "one evaluation" })
  const run = shell({
    status: "partial",
    aggregates: {
      stage1: [],
      stage2: [
        { name: "Task Completion", threshold: 0.8, scores: [0.7], passes: 0, fails: 1, errors: 0, not_scored: 0, derived_mean: 0.7 },
      ],
    },
    cases: [
      {
        ordinal: 0,
        case_status: "judge_failed",
        stage1_metrics: [],
        stage2_metrics: [traced],
      },
    ],
  })
  const board = metricSections(run)
  assert.equal(board.stage1[0].cases[0].state, "scored_fail")
  assert.equal(board.stage1[0].cases[0].metric.score, 0.7)
  assert.equal(board.stage1[0].cases[0].metric.reason, "one evaluation")
  assert.equal(board.stage1[0].aggregate.derived_mean, 0.7)
  assert.equal(board.stage2.every((section) => section.cases[0].metric?.name !== "Task Completion"), true)
  assert.equal(metricSlotStatus(board.stage1[1]), "not_run")
})

test("all seven metric slots stay visible and absent stages stay Not run", () => {
  const names = [...STAGE1_METRICS, ...STAGE2_METRICS]
  const absent = shell({
    status: "failed",
    cases: [
      { ordinal: 0, case_status: "agent_failed", stage1_metrics: [], stage2_metrics: [] },
      { ordinal: 1, case_status: "not_run", stage1_metrics: [], stage2_metrics: [] },
    ],
  })
  const emptyBoard = metricSections(absent)
  assert.deepEqual(emptyBoard.stage1.map((item) => item.name), STAGE1_METRICS)
  assert.deepEqual(emptyBoard.stage2.map((item) => item.name), STAGE2_METRICS)
  assert.equal(names.length, 7)
  for (const section of [...emptyBoard.stage1, ...emptyBoard.stage2]) {
    assert.equal(metricSlotStatus(section), "not_run")
    assert.equal(section.aggregate, null)
    assert.ok(section.cases.every((item) => metricCaseLabel(item, "not_run") === "Not run"))
    assert.ok(chartRows(section).every((row) => row.score === null))
  }

  const stage2Only = shell({
    aggregates: {
      stage1: [],
      stage2: [
        { name: "Argument Correctness", threshold: 0.5, scores: [null], passes: 0, fails: 0, errors: 0, not_scored: 2 },
        { name: "Tool Correctness", threshold: 0.9, scores: [0], passes: 0, fails: 1, errors: 0, not_scored: 2, derived_mean: 0 },
        { name: "Answer Correctness [GEval]", threshold: 0.5, scores: [null], passes: 0, fails: 0, errors: 1, not_scored: 2 },
      ],
    },
    cases: [
      {
        ordinal: 0,
        case_status: "completed",
        stage1_metrics: [],
        stage2_metrics: [
          metric("Argument Correctness", null, null),
          metric("Tool Correctness", 0, false),
          metric("Answer Correctness [GEval]", null, false, { error: "judge schema failed" }),
        ],
      },
      { ordinal: 1, case_status: "not_run", stage1_metrics: [], stage2_metrics: [] },
      { ordinal: 2, case_status: "completed", stage1_metrics: [], stage2_metrics: [] },
    ],
  })
  const mixed = metricSections(stage2Only)
  assert.ok(mixed.stage1.every((section) => metricSlotStatus(section) === "not_run"))
  assert.equal(metricCaseLabel(mixed.stage1[0].cases[0], "not_run"), "Not run")
  const argument = mixed.stage2[0]
  const tool = mixed.stage2[1]
  const answer = mixed.stage2[2]
  assert.equal(metricSlotStatus(argument), "recorded")
  assert.equal(metricCaseLabel(argument.cases[0], "recorded"), "Completed, not scored")
  assert.equal(argument.cases[0].metric.score, null)
  assert.equal(chartRows(argument)[0].score, null)
  assert.equal(metricCaseLabel(tool.cases[0], "recorded"), "Completed · success false")
  assert.equal(tool.cases[0].metric.score, 0)
  assert.equal(chartRows(tool)[0].score, 0)
  assert.equal(tool.aggregate.derived_mean, 0)
  assert.equal(metricCaseLabel(answer.cases[0], "recorded"), "Evaluation error")
  assert.equal(answer.cases[0].metric.score, null)
  assert.equal(metricCaseLabel(tool.cases[1], "recorded"), "Not run")
  assert.equal(metricCaseLabel(tool.cases[2], "recorded"), "Not scored")
  assert.equal(tool.aggregate.not_scored, 2)

  const stage1Only = shell({
    aggregates: {
      stage1: [
        { name: "Task Completion", threshold: 0.5, scores: [0.8], passes: 1, fails: 0, errors: 0, not_scored: 0, derived_mean: 0.8 },
      ],
      stage2: [],
    },
    cases: [
      {
        ordinal: 0,
        case_status: "agent_completed",
        stage1_metrics: [metric("Task Completion", 0.8, true)],
        stage2_metrics: [],
      },
    ],
  })
  const traces = metricSections(stage1Only)
  assert.equal(metricSlotStatus(traces.stage1[0]), "recorded")
  assert.equal(metricCaseLabel(traces.stage1[0].cases[0], "recorded"), "Completed · success true")
  assert.ok(traces.stage2.every((section) => metricSlotStatus(section) === "not_run"))
  assert.equal(metricCaseLabel(traces.stage2[0].cases[0], "not_run"), "Not run")
  assert.equal(metricCaseLabel({ state: "not_scored", metric: null, case_status: "judge_failed" }, "recorded"), "Unavailable")
})

test("metricReport returns the seven metrics in report order", () => {
  const names = metricReport(shell()).map((row) => row.name)
  assert.deepEqual(names, [...STAGE1_METRICS, ...STAGE2_METRICS])
  assert.equal(names.length, 7)
  assert.equal(new Set(names).size, 7)
})

test("metricReport keeps the stage 1 trace verdict when stage 2 differs", () => {
  const stage1Task = metric("Task Completion", 0.2, false, { reason: "trace copy" })
  const stage2Task = metric("Task Completion", 0.9, true, { reason: "other copy" })
  const stage1Mean = { name: "Task Completion", threshold: 0.8, scores: [0.2], passes: 0, fails: 1, errors: 0, not_scored: 0, derived_mean: 0.2 }
  const stage2Mean = { name: "Task Completion", threshold: 0.8, scores: [0.9], passes: 1, fails: 0, errors: 0, not_scored: 0, derived_mean: 0.9 }
  const report = metricReport(shell({
    aggregates: { stage1: [stage1Mean], stage2: [stage2Mean] },
    cases: [{
      ordinal: 0,
      record_id: "d6-01",
      case_status: "completed",
      stage1_metrics: [stage1Task],
      stage2_metrics: [stage2Task],
    }],
  }))
  const task = report[0]
  assert.equal(task.name, "Task Completion")
  assert.equal(task.cases[0].metric, stage1Task)
  assert.equal(task.cases[0].state, "scored_fail")
  assert.equal(task.cases[0].metric.score, 0.2)
  assert.equal(task.aggregate, stage1Mean)
  assert.equal(chartRows(task)[0].score, 0.2)
})

test("metricReport keeps a stage 1 case verdict when only the stage 2 aggregate exists", () => {
  const stage1Task = metric("Task Completion", 0.2, false, { reason: "trace copy" })
  const stage2Task = metric("Task Completion", 0.9, true, { reason: "other copy" })
  const stage2Mean = {
    name: "Task Completion",
    threshold: 0.8,
    scores: [0.9],
    passes: 1,
    fails: 0,
    errors: 0,
    not_scored: 0,
    derived_mean: 0.9,
  }
  const report = metricReport(shell({
    aggregates: { stage1: [], stage2: [stage2Mean] },
    cases: [{
      ordinal: 0,
      record_id: "d6-01",
      case_status: "completed",
      stage1_metrics: [stage1Task],
      stage2_metrics: [stage2Task],
    }],
  }))
  const task = report[0]
  assert.equal(task.cases[0].metric, stage1Task)
  assert.equal(task.cases[0].state, "scored_fail")
  assert.equal(task.cases[0].metric.score, 0.2)
  assert.equal(task.aggregate, stage2Mean)
  assert.equal(task.aggregate.derived_mean, 0.9)
  assert.notEqual(task.cases[0].metric.score, task.aggregate.derived_mean)
})

test("metricReport uses stage 2 when the stage 1 trace object is absent", () => {
  const stage2Task = metric("Task Completion", 0.4, false, { reason: "only stage 2" })
  const stage2Mean = { name: "Task Completion", threshold: 0.8, scores: [0.4], passes: 0, fails: 1, errors: 0, not_scored: 0, derived_mean: 0.4 }
  const report = metricReport(shell({
    aggregates: { stage1: [], stage2: [stage2Mean] },
    cases: [{
      ordinal: 0,
      record_id: "d6-01",
      case_status: "completed",
      stage1_metrics: [],
      stage2_metrics: [stage2Task],
    }],
  }))
  const task = report[0]
  assert.equal(task.cases[0].metric, stage2Task)
  assert.equal(task.cases[0].state, "scored_fail")
  assert.equal(task.aggregate, stage2Mean)
  assert.equal(metricSlotStatus(report[1]), "not_run")
})

test("metricReport reads the three outcome metrics from stage 2 only", () => {
  const argument = metric("Argument Correctness", 0.75, false)
  const tool = metric("Tool Correctness", 1, true)
  const answer = metric("Answer Correctness [GEval]", 0.8, true)
  const stray = metric("Argument Correctness", 0.1, false, { reason: "not this side" })
  const report = metricReport(shell({
    cases: [{
      ordinal: 0,
      record_id: "d6-01",
      case_status: "completed",
      stage1_metrics: [stray],
      stage2_metrics: [argument, tool, answer],
    }],
  }))
  assert.equal(report[4].cases[0].metric, argument)
  assert.equal(report[5].cases[0].metric, tool)
  assert.equal(report[6].cases[0].metric, answer)
  assert.equal(report[6].name, "Answer Correctness [GEval]")
  assert.equal(report[4].cases[0].metric.score, 0.75)
})

test("metricReport leaves trace metrics not run on a remaining-only run", () => {
  const stage2Task = metric("Task Completion", 0.9, true)
  const stage2Mean = { name: "Task Completion", threshold: 0.8, scores: [0.9], passes: 1, fails: 0, errors: 0, not_scored: 0, derived_mean: 0.9 }
  const tool = metric("Tool Correctness", 1, true)
  const report = metricReport(shell({
    runner: { entrypoint: "evaluations/eval_all.py", remaining_only: true },
    aggregates: { stage1: [], stage2: [stage2Mean, { name: "Tool Correctness", threshold: 0.9, scores: [1], passes: 1, fails: 0, errors: 0, not_scored: 0, derived_mean: 1 }] },
    cases: [{
      ordinal: 0,
      record_id: "d6-01",
      case_status: "completed",
      stage1_metrics: [],
      stage2_metrics: [stage2Task, tool],
    }],
  }))
  for (const row of report.slice(0, 4)) {
    assert.equal(metricSlotStatus(row), "not_run")
    assert.equal(row.aggregate, null)
    assert.equal(row.cases[0].state, "not_scored")
    assert.equal(row.cases[0].metric, null)
    assert.equal(metricCaseLabel(row.cases[0], "not_run"), "Not run")
    assert.equal(chartRows(row)[0].score, null)
  }
  assert.equal(report[0].cases[0].metric, null)
  assert.equal(report[5].cases[0].metric, tool)
  assert.equal(report[5].cases[0].state, "scored_pass")
})

test("metricReport keeps an evaluation error, a zero, a null score, and a missing object distinct", () => {
  const report = metricReport(shell({
    cases: [
      {
        ordinal: 0,
        record_id: "legacy-05",
        case_status: "completed",
        stage1_metrics: [metric("Plan Quality", null, false, { error: "empty schema" })],
        stage2_metrics: [metric("Tool Correctness", 0, false)],
      },
      {
        ordinal: 1,
        record_id: "d6-02",
        case_status: "completed",
        stage1_metrics: [metric("Plan Quality", null, null)],
        stage2_metrics: [],
      },
      {
        ordinal: 2,
        record_id: "d6-03",
        case_status: "completed",
        stage1_metrics: [],
        stage2_metrics: [],
      },
    ],
  }))
  const plan = report[2]
  const tool = report[5]
  assert.equal(plan.cases[0].state, "metric_error")
  assert.equal(plan.cases[0].metric.score, null)
  assert.equal(metricCaseLabel(plan.cases[0], "recorded"), "Evaluation error")
  assert.equal(chartRows(plan)[0].score, null)
  assert.equal(plan.cases[1].state, "missing")
  assert.equal(metricCaseLabel(plan.cases[1], "recorded"), "Completed, not scored")
  assert.equal(chartRows(plan)[1].score, null)
  assert.notEqual(plan.cases[0].state, plan.cases[1].state)
  assert.equal(plan.cases[2].state, "not_scored")
  assert.equal(plan.cases[2].metric, null)
  assert.equal(metricCaseLabel(plan.cases[2], "recorded"), "Not scored")
  assert.equal(chartRows(plan)[2].score, null)
  assert.equal(tool.cases[0].state, "scored_fail")
  assert.equal(tool.cases[0].metric.score, 0)
  assert.equal(chartRows(tool)[0].score, 0)
  assert.equal(tool.cases[2].state, "not_scored")
  assert.notEqual(tool.cases[2].state, "scored_pass")
})

test("run views receive seven unique aggregate rows from metricReport", () => {
  const stage1Mean = { name: "Task Completion", threshold: 0.8, scores: [0.2], passes: 0, fails: 1, errors: 0, not_scored: 0, derived_mean: 0.2 }
  const stage2Mean = { name: "Task Completion", threshold: 0.8, scores: [0.9], passes: 1, fails: 0, errors: 0, not_scored: 0, derived_mean: 0.9 }
  const toolMean = { name: "Tool Correctness", threshold: 0.9, scores: [0], passes: 0, fails: 1, errors: 0, not_scored: 0, derived_mean: 0 }
  const rows = reportTableRows(shell({
    aggregates: { stage1: [stage1Mean], stage2: [stage2Mean, toolMean] },
    cases: [{
      ordinal: 0,
      record_id: "d6-01",
      case_status: "completed",
      stage1_metrics: [metric("Task Completion", 0.2, false)],
      stage2_metrics: [metric("Task Completion", 0.9, true), metric("Tool Correctness", 0, false)],
    }],
  }))
  const names = rows.map((row) => row.name)
  assert.deepEqual(names, [...STAGE1_METRICS, ...STAGE2_METRICS])
  assert.equal(new Set(names).size, 7)
  assert.equal(rows.filter((row) => row.name === "Task Completion").length, 1)
  assert.equal(rows[0], stage1Mean)
  assert.equal(rows[5], toolMean)
  assert.equal(rows[1].stored, false)
  assert.equal(meanSeries(rows).some((item) => item.label === "Task Completion" && item.value === 0.9), false)
  assert.deepEqual(meanSeries(rows), [
    { label: "Task Completion", value: 0.2 },
    { label: "Tool Correctness", value: 0 },
  ])
})

test("case verdicts match metricReport when the stage copies differ", () => {
  const stage1Task = metric("Task Completion", 0.2, false, { reason: "trace copy" })
  const stage2Task = metric("Task Completion", 0.9, true, { reason: "other copy" })
  const error = metric("Plan Quality", null, false, { error: "empty schema" })
  const run = shell({
    runner: { remaining_only: false },
    aggregates: { stage1: [], stage2: [] },
    cases: [
      {
        ordinal: 4,
        record_id: "d6-12",
        case_status: "completed",
        stage1_metrics: [stage1Task, error],
        stage2_metrics: [stage2Task, metric("Tool Correctness", 0, false), metric("Answer Correctness [GEval]", null, null)],
      },
      {
        ordinal: 5,
        record_id: "d6-13",
        case_status: "not_run",
        stage1_metrics: [],
        stage2_metrics: [],
      },
    ],
  })
  const verdicts = caseVerdicts(run, 4)
  const report = metricReport(run)
  assert.deepEqual(verdicts.map((item) => item.name), report.map((item) => item.name))
  assert.equal(verdicts[0].metric, stage1Task)
  assert.equal(verdicts[0].state, report[0].cases[0].state)
  assert.equal(verdicts[0].state, "scored_fail")
  assert.equal(verdicts[2].state, "metric_error")
  assert.equal(metricCaseLabel(verdicts[2], verdicts[2].slot), "Evaluation error")
  assert.equal(verdicts[5].metric.score, 0)
  assert.equal(verdicts[5].state, "scored_fail")
  assert.equal(verdicts[6].state, "missing")
  assert.equal(metricCaseLabel(verdicts[6], verdicts[6].slot), "Completed, not scored")
  const skipped = caseVerdicts(shell({
    runner: { remaining_only: true },
    cases: [{
      ordinal: 0,
      record_id: "d6-01",
      case_status: "completed",
      stage1_metrics: [],
      stage2_metrics: [metric("Task Completion", 1, true), metric("Tool Correctness", 1, true)],
    }],
  }), 0)
  assert.equal(skipped[0].metric, null)
  assert.equal(skipped[0].state, "not_scored")
  assert.equal(metricCaseLabel(skipped[0], skipped[0].slot), "Not run")
  assert.equal(skipped[5].state, "scored_pass")
  assert.equal(caseVerdicts(run, 5)[0].state, "not_scored")
  assert.equal(metricCaseLabel(caseVerdicts(run, 5)[0], caseVerdicts(run, 5)[0].slot), "Not run")
})

function metricErrors(run) {
  return failureFindings(run).filter((item) => item.group === "metric_error")
}

test("a copied trace-metric error produces one finding from stage 1", () => {
  const copied = metric("Task Completion", null, false, { error: "empty schema" })
  const other = metric("Task Completion", null, false, { error: "empty schema" })
  const findings = metricErrors(shell({
    cases: [{
      ordinal: 0,
      case_status: "completed",
      stage1_metrics: [copied],
      stage2_metrics: [other],
    }],
  }))
  assert.equal(findings.length, 1)
  assert.equal(findings[0].title, "Task Completion")
  assert.equal(findings[0].detail, "empty schema")
  assert.equal(findings[0].source, "stage1_metrics.error")
  assert.equal(findings[0].score, null)
  assert.equal(findings[0].group, "metric_error")
})

test("a differing stage 2 trace error is not reported when stage 1 exists", () => {
  const findings = metricErrors(shell({
    cases: [{
      ordinal: 4,
      case_status: "completed",
      stage1_metrics: [metric("Plan Quality", null, false, { error: "trace copy" })],
      stage2_metrics: [metric("Plan Quality", null, false, { error: "other copy" })],
    }],
  }))
  assert.equal(findings.length, 1)
  assert.equal(findings[0].detail, "trace copy")
  assert.equal(findings[0].source, "stage1_metrics.error")
  assert.equal(findings.some((item) => item.detail === "other copy"), false)
})

test("a trace metric absent from stage 1 reports the stage 2 error", () => {
  const findings = metricErrors(shell({
    cases: [{
      ordinal: 1,
      case_status: "completed",
      stage1_metrics: [],
      stage2_metrics: [metric("Step Efficiency", null, false, { error: "stage two only" })],
    }],
  }))
  assert.equal(findings.length, 1)
  assert.equal(findings[0].title, "Step Efficiency")
  assert.equal(findings[0].detail, "stage two only")
  assert.equal(findings[0].source, "stage2_metrics.error")
})

test("outcome metric errors come from stage 2 only", () => {
  const findings = metricErrors(shell({
    cases: [{
      ordinal: 2,
      case_status: "completed",
      stage1_metrics: [metric("Argument Correctness", null, false, { error: "stray stage 1" })],
      stage2_metrics: [
        metric("Argument Correctness", null, false, { error: "outcome copy" }),
        metric("Tool Correctness", 0, false),
        metric("Answer Correctness [GEval]", null, false, { error: "answer schema" }),
      ],
    }],
  }))
  assert.deepEqual(findings.map((item) => item.title), ["Argument Correctness", "Answer Correctness [GEval]"])
  assert.deepEqual(findings.map((item) => item.detail), ["outcome copy", "answer schema"])
  assert.equal(findings.every((item) => item.source === "stage2_metrics.error"), true)
  assert.equal(findings.some((item) => item.detail === "stray stage 1"), false)
  assert.equal(failureFindings(shell({
    cases: [{
      ordinal: 2,
      case_status: "completed",
      stage1_metrics: [metric("Tool Correctness", null, false, { error: "stray tool" })],
      stage2_metrics: [],
    }],
  })).some((item) => item.group === "metric_error"), false)
})

test("remaining_only suppresses trace findings and keeps outcome errors", () => {
  const findings = metricErrors(shell({
    runner: { remaining_only: true },
    cases: [{
      ordinal: 0,
      case_status: "completed",
      stage1_metrics: [],
      stage2_metrics: [
        metric("Task Completion", null, false, { error: "stale trace" }),
        metric("Tool Correctness", null, false, { error: "tool schema" }),
      ],
    }],
  }))
  assert.equal(findings.length, 1)
  assert.equal(findings[0].title, "Tool Correctness")
  assert.equal(findings[0].detail, "tool schema")
  assert.equal(findings[0].source, "stage2_metrics.error")
  assert.equal(findings.some((item) => item.title === "Task Completion"), false)
})

test("distinct metric errors stay separate by case and metric", () => {
  const findings = metricErrors(shell({
    cases: [
      {
        ordinal: 0,
        case_status: "completed",
        stage1_metrics: [
          metric("Plan Quality", null, false, { error: "plan empty" }),
          metric("Plan Adherence", null, false, { error: "adherence empty" }),
        ],
        stage2_metrics: [
          metric("Plan Quality", null, false, { error: "plan empty" }),
          metric("Plan Adherence", null, false, { error: "adherence empty" }),
        ],
      },
      {
        ordinal: 7,
        case_status: "completed",
        stage1_metrics: [metric("Plan Quality", null, false, { error: "other case" })],
        stage2_metrics: [metric("Plan Quality", null, false, { error: "other case" })],
      },
    ],
  }))
  assert.deepEqual(
    findings.map((item) => `${item.case_ordinal}:${item.title}:${item.detail}`),
    [
      "0:Plan Quality:plan empty",
      "0:Plan Adherence:adherence empty",
      "7:Plan Quality:other case",
    ],
  )
  assert.equal(findings.every((item) => item.group === "metric_error" && item.score === null), true)
})
