/**
 * Selection, labels, and links for the Compare page.
 * Metric and case classifications come from compareRuns().
 */

import { compareRuns } from "./comparison.js"

export const COMPATIBILITY_LABELS = {
  fully_comparable: "Fully comparable",
  partially_comparable: "Partially comparable",
  incompatible: "Incompatible",
}

export const CLASS_LABELS = {
  newly_failing: "Newly failing",
  newly_passing: "Newly passing",
  unchanged_passing: "Unchanged passing",
  unchanged_failing: "Unchanged failing",
  evaluation_error: "Evaluation error",
  insufficient_evidence: "Insufficient evidence",
  definition_changed: "Definition changed",
  coverage_difference: "Coverage difference",
}

export const DEFINITION_FIELD_LABELS = {
  input: "Input",
  expected_output: "Expected output",
  expected_tools: "Expected tools",
}

export const STAGE_SECTIONS = [
  { key: "stage1", title: "Stage 1", text: "Task Completion, Step Efficiency, Plan Quality, and Plan Adherence." },
  { key: "stage2", title: "Stage 2", text: "Argument Correctness, Tool Correctness, and Answer Correctness [GEval]." },
]

const DIFFERENCE_LABELS = {
  "prompt.sha256": "Prompt digest",
  "agent.provider": "Agent provider",
  "agent.model": "Agent model",
  "judge.provider": "Judge provider",
  "judge.model": "Judge model",
  "runner.remaining_only": "Remaining only",
  "configuration.use_cache": "Use cache",
  "configuration.write_cache": "Write cache",
  "configuration.run_async": "Run async",
  "configuration.inspect_after_run": "Inspect after run",
}

const REGRESSIONS = new Set(["newly_failing", "newly_passing", "unchanged_passing", "unchanged_failing"])

export function summariesFromList(body) {
  return Array.isArray(body?.runs) ? body.runs : null
}

export function runOptionLabel(run) {
  const created = typeof run?.created_at === "string" && run.created_at ? run.created_at : "time unavailable"
  const status = typeof run?.status === "string" && run.status ? run.status : "status unavailable"
  const dataset = run?.dataset_id || run?.dataset?.id || "dataset unavailable"
  const id = typeof run?.run_id === "string" && run.run_id ? run.run_id : "run id unavailable"
  return `${created} · ${status} · ${dataset} · ${id}`
}

export function compareAvailability(runs) {
  const list = Array.isArray(runs) ? runs : []
  if (list.length === 0) return "empty"
  if (list.length === 1) return "need_second"
  return "choose"
}

export function resolveSelection(runs, baselineId, candidateId) {
  const ids = new Set((Array.isArray(runs) ? runs : []).map((run) => run.run_id))
  const baseline = ids.has(baselineId) ? baselineId : ""
  const candidate = ids.has(candidateId) ? candidateId : ""
  const sameRun = Boolean(baseline) && baseline === candidate
  return {
    baselineId: baseline,
    candidateId: candidate,
    sameRun,
    ready: Boolean(baseline && candidate && !sameRun),
  }
}

export function comparisonRequestKey(baselineId, candidateId) {
  if (!baselineId || !candidateId || baselineId === candidateId) return "idle"
  return `${baselineId}\n${candidateId}`
}

export function classLabel(classification) {
  return CLASS_LABELS[classification] || "Insufficient evidence"
}

export function regressionLabel(classification) {
  if (!REGRESSIONS.has(classification)) return null
  return CLASS_LABELS[classification]
}

export function definitionFieldLabel(field) {
  return DEFINITION_FIELD_LABELS[field] || field
}

export function differenceLabel(field) {
  if (DIFFERENCE_LABELS[field]) return DIFFERENCE_LABELS[field]
  const threshold = /^configuration\.metrics\.(.+)\.threshold$/.exec(field)
  if (threshold) return `${threshold[1]} threshold`
  return field
}

export function movementCaption(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "No numeric score movement"
  return "Score movement"
}

export function showPairedResults(comparison) {
  return comparison?.compatibility !== "incompatible"
}

export function caseHref(runId, ordinal) {
  if (typeof runId !== "string" || !runId || !Number.isInteger(ordinal)) return null
  return `/runs/${encodeURIComponent(runId)}/cases/${ordinal}`
}

export function traceHref(runId, ordinal) {
  if (typeof runId !== "string" || !runId || !Number.isInteger(ordinal)) return null
  return `/runs/${encodeURIComponent(runId)}/traces/${ordinal}`
}

export function ordinalDefinitionChange(definitionChanges, ordinal) {
  if (!Array.isArray(definitionChanges) || !Number.isInteger(ordinal)) return null
  return (
    definitionChanges.find(
      (change) => change.relationship === "unpaired_ordinal" && change.baseline?.ordinal === ordinal,
    ) ?? null
  )
}

export async function loadComparison(client, baselineId, candidateId) {
  const [baseline, candidate] = await Promise.all([client.getRun(baselineId), client.getRun(candidateId)])
  return {
    baseline,
    candidate,
    comparison: compareRuns(baseline, candidate),
  }
}
