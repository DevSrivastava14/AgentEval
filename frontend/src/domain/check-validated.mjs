/**
 * Checks dashboard readings against API JSON from validated temporary runs.
 * The Python scenario test writes that JSON. This file does not create runs.
 */

import { readFileSync } from "node:fs"
import assert from "node:assert/strict"

import {
  agreesWithSummary,
  caseCounts,
  chartRows,
  failureFindings,
  historyRow,
  metricCaseLabel,
  metricSections,
  metricSlotStatus,
  readingsStayWithStore,
  registerCounts,
  traceReading,
} from "./readings.js"

const payload = JSON.parse(readFileSync(process.argv[2], "utf8"))
const byId = new Map(payload.runs.map((run) => [run.run_id, run]))

const counts = registerCounts(payload.summaries)
assert.equal(counts.total, 4)
assert.deepEqual(counts.counts, { completed: 1, partial: 2, failed: 1 })

for (const summary of payload.summaries) {
  const run = byId.get(summary.run_id)
  assert.ok(run)
  assert.equal(agreesWithSummary(summary, run), true)
  assert.equal(historyRow(run).sealed_cases, summary.sealed_cases)
  assert.equal(readingsStayWithStore(run), true)
  assert.equal(run.dataset.case_count, run.cases.length)
}

const completed = byId.get(payload.ids.completed)
const partial = byId.get(payload.ids.partial)
const failed = byId.get(payload.ids.failed)
const judge = byId.get(payload.ids.judge)

const completedBoard = metricSections(completed)
assert.equal([...completedBoard.stage1, ...completedBoard.stage2].length, 7)
assert.ok(completedBoard.stage1.every((section) => metricSlotStatus(section) === "not_run"))
assert.ok(completedBoard.stage1.every((section) => section.cases.every((item) => metricCaseLabel(item, "not_run") === "Not run")))
assert.ok(completedBoard.stage1.every((section) => section.aggregate === null))
assert.ok(completedBoard.stage1.every((section) => section.cases.every((item) => item.state === "not_scored")))
const tool = completedBoard.stage2.find((section) => section.name === "Tool Correctness")
assert.equal(tool.aggregate.scores[0], 0)
assert.equal(tool.aggregate.scores[1], null)
assert.equal(Object.hasOwn(tool.aggregate, "derived_mean"), true)
assert.equal(metricCaseLabel(tool.cases[0], "recorded"), "Completed · success false")
assert.equal(tool.cases[0].state, "scored_fail")
assert.equal(chartRows(tool)[0].score, 0)
assert.equal(metricCaseLabel(tool.cases[1], "recorded"), "Completed, not scored")
assert.equal(tool.cases[1].state, "missing")
assert.equal(chartRows(tool)[1].score, null)
assert.equal(metricCaseLabel(tool.cases[2], "recorded"), "Evaluation error")
assert.equal(tool.cases[2].state, "metric_error")
assert.equal(chartRows(tool)[2].score, null)
assert.equal(tool.cases[2].metric.success, false)
assert.ok(completed.cases.every((item) => item.stage1_trace === null))

const completedFindings = failureFindings(completed)
const completedKeys = completedFindings.map((item) => `${item.group}:${item.case_ordinal}:${item.title}`)
assert.equal(completedKeys.filter((item) => item.startsWith("metric_error:2:")).length, 1)
assert.equal(completedKeys.filter((item) => item.startsWith("scored_fail:2:")).length, 0)
assert.equal(completedFindings.find((item) => item.group === "scored_fail" && item.case_ordinal === 0).score, 0)
assert.equal(completedKeys.filter((item) => item.startsWith("tool_error:")).length, 2)
assert.ok(completedKeys.some((item) => item.startsWith("missing_evidence:")))
assert.ok(completedKeys.some((item) => item.startsWith("business_rejection:")))
assert.equal(completedFindings.some((item) => item.detail.includes("outcome is success")), false)
assert.equal(completedFindings.some((item) => item.detail.includes("outcome is returned")), false)
assert.equal(traceReading(completed.cases[0]).calls, completed.cases[0].tool_evidence)
assert.equal(completed.cases[6].tool_evidence.some((item) => item.truncated === true), true)

const partialBoard = metricSections(partial)
assert.ok(partialBoard.stage1.every((section) => section.aggregate === null))
const partialTool = partialBoard.stage2.find((section) => section.name === "Tool Correctness")
assert.equal(partialTool.aggregate.not_scored, 6)
assert.equal(Object.hasOwn(partialTool.aggregate, "derived_mean"), false)
assert.equal(metricCaseLabel(partialTool.cases[1], "recorded"), "Completed, not scored")
assert.equal(partialTool.cases[1].state, "missing")
assert.equal(metricCaseLabel(partialTool.cases[0], "recorded"), "Unavailable")
assert.equal(partialTool.cases[0].state, "not_scored")
assert.equal(metricCaseLabel(partialTool.cases[2], "recorded"), "Not run")
assert.equal(chartRows(partialTool)[1].score, null)
assert.deepEqual(caseCounts(partial), {
  not_run: 5,
  agent_failed: 0,
  agent_completed: 1,
  judge_failed: 0,
  completed: 1,
})
assert.ok(partial.cases.slice(2).every((item) => item.case_status === "not_run"))
assert.equal(traceReading(partial.cases[2]).evidence_state, "not_stored")
assert.equal(traceReading(partial.cases[0]).calls, partial.cases[0].tool_evidence)

const failedFindings = failureFindings(failed)
assert.ok(failedFindings.some((item) => item.group === "agent" && item.source === "run.failure"))
assert.ok(failedFindings.some((item) => item.group === "agent" && item.source === "case.error"))
assert.equal(failedFindings.some((item) => item.group === "judge"), false)
assert.equal(caseCounts(failed).agent_failed, 1)
assert.equal(caseCounts(failed).not_run, 6)
const failedBoard = metricSections(failed)
assert.ok([...failedBoard.stage1, ...failedBoard.stage2].every((section) => metricSlotStatus(section) === "not_run"))
assert.ok(failedBoard.stage1.every((section) => section.aggregate === null))
assert.ok(failedBoard.stage2.every((section) => section.aggregate === null))

const judgeBoard = metricSections(judge)
assert.ok(judgeBoard.stage2.every((section) => metricSlotStatus(section) === "not_run"))
assert.ok(judgeBoard.stage2.every((section) => section.aggregate === null))
assert.ok(judgeBoard.stage2.every((section) => section.cases.every((item) => item.state === "not_scored")))
const task = judgeBoard.stage1.find((section) => section.name === "Task Completion")
assert.equal(task.aggregate.scores[0], 0)
assert.equal(task.aggregate.not_scored, 6)
assert.equal(metricCaseLabel(task.cases[0], "recorded"), "Completed · success false")
assert.equal(metricCaseLabel(task.cases[1], "recorded"), "Not run")
assert.equal(task.cases[0].state, "scored_fail")
assert.equal(chartRows(task)[0].score, 0)
assert.equal(chartRows(task)[1].score, null)
const steps = judgeBoard.stage1.find((section) => section.name === "Step Efficiency")
assert.equal(metricCaseLabel(steps.cases[0], "recorded"), "Completed, not scored")
assert.equal(steps.cases[0].state, "missing")
assert.equal(steps.aggregate.scores[0], null)
const plan = judgeBoard.stage1.find((section) => section.name === "Plan Adherence")
assert.equal(metricCaseLabel(plan.cases[0], "recorded"), "Evaluation error")
assert.equal(plan.cases[0].state, "metric_error")
const judgeFindings = failureFindings(judge)
assert.equal(
  judgeFindings.filter((item) => item.group === "metric_error" && item.title === "Plan Adherence").length,
  1,
)
assert.equal(
  judgeFindings.filter((item) => item.group === "scored_fail" && item.title === "Plan Adherence").length,
  0,
)
assert.ok(judgeFindings.some((item) => item.group === "judge" && item.source === "case.error"))
assert.equal(judge.cases[0].stage1_trace.llm_spans[0].output_token_count, null)
assert.equal(typeof judge.cases[0].stage1_trace.llm_spans[0].input_token_count, "number")
assert.equal(traceReading(judge.cases[0]).stage1_trace, judge.cases[0].stage1_trace)
assert.equal(judge.cases[0].stage1_trace.tool_spans.some((span) => span.truncated === true), true)
assert.ok(judge.cases.slice(1).every((item) => item.stage1_trace === null))

console.log("validated dashboard readings agree")
