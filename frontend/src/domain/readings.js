/**
 * Readings over validated agenteval-run-v1 documents.
 *
 * This module does not fetch, score, or fill in missing evidence. Null scores
 * stay null. A metric that the store omitted is not_scored, which is not zero.
 * Metric names match evaluations/run_store.py.
 */

export const STAGE1_METRICS = [
  "Task Completion",
  "Step Efficiency",
  "Plan Quality",
  "Plan Adherence",
]

export const STAGE2_METRICS = [
  "Argument Correctness",
  "Tool Correctness",
  "Answer Correctness [GEval]",
]

const SEALED_STATUSES = new Set(["agent_completed", "judge_failed", "completed"])

export const FAILURE_GROUPS = [
  ["agent", "Agent failures"],
  ["judge", "Judge and evaluator failures"],
  ["tool_error", "Tool errors"],
  ["business_rejection", "Business rejections"],
  ["missing_evidence", "Missing or unmatched tool evidence"],
  ["metric_error", "Metric errors"],
  ["scored_fail", "Scores marked unsuccessful"],
  ["stage1_capture", "Stage 1 attachment"],
  ["persist", "Persistence failures"],
  ["incomplete", "Incomplete cases"],
  ["not_run", "Cases not run"],
]

function messageOf(error) {
  if (error && typeof error.message === "string" && error.message) return error.message
  return "The register could not be read."
}

function finiteOrNull(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return null
  return value
}

export function overviewPhase(payload) {
  if (!payload) return "loading"
  if (payload.listPhase === "error" || payload.detailPhase === "error") return "error"
  if (payload.listPhase !== "ready") return "loading"
  if (!Array.isArray(payload.summaries) || payload.summaries.length === 0) return "empty"
  if (!payload.latest) return "error"
  return "ready"
}

export async function loadOverview(client) {
  let health = "offline"
  try {
    await client.getHealth()
    health = "ready"
  } catch {
    health = "offline"
  }

  let summaries
  try {
    const body = await client.listRuns()
    summaries = Array.isArray(body?.runs) ? body.runs : null
    if (!summaries) {
      return {
        health,
        listPhase: "error",
        detailPhase: "idle",
        message: "The run list could not be read.",
        summaries: [],
        latest: null,
      }
    }
  } catch (error) {
    return {
      health,
      listPhase: "error",
      detailPhase: "idle",
      message: messageOf(error),
      summaries: [],
      latest: null,
    }
  }

  if (summaries.length === 0) {
    return {
      health,
      listPhase: "ready",
      detailPhase: "idle",
      message: "",
      summaries,
      latest: null,
    }
  }

  try {
    const latest = await client.getRun(summaries[0].run_id)
    return {
      health,
      listPhase: "ready",
      detailPhase: "ready",
      message: "",
      summaries,
      latest,
    }
  } catch (error) {
    return {
      health,
      listPhase: "ready",
      detailPhase: "error",
      message: messageOf(error),
      summaries,
      latest: null,
    }
  }
}

export async function loadHistory(client) {
  const body = await client.listRuns()
  const summaries = Array.isArray(body?.runs) ? body.runs : null
  if (!summaries) throw new Error("The run list could not be read.")
  if (summaries.length === 0) return []
  return Promise.all(summaries.map((item) => client.getRun(item.run_id)))
}

export function registerCounts(summaries) {
  const counts = { completed: 0, partial: 0, failed: 0 }
  for (const item of summaries) {
    if (Object.hasOwn(counts, item.status)) counts[item.status] += 1
  }
  return { total: summaries.length, counts }
}

export function runIdentity(run) {
  return {
    run_id: run.run_id,
    created_at: run.created_at,
    status: run.status,
    dataset_id: run.dataset.id,
    dataset_version: run.dataset.version,
    dataset_v1_used: run.dataset.dataset_v1_used,
    reference_date: run.dataset.reference_date,
    case_count: run.dataset.case_count,
    agent_provider: run.agent.provider,
    agent_model: run.agent.model,
    judge_provider: run.judge.provider,
    judge_model: run.judge.model,
    total_seconds: finiteOrNull(run.timing.total_seconds),
  }
}

export function historyRow(run) {
  const sealed = run.cases.filter((item) => SEALED_STATUSES.has(item.case_status)).length
  return {
    ...runIdentity(run),
    sealed_cases: sealed,
    agent_seconds: finiteOrNull(run.timing.agent_seconds),
    judge_seconds: finiteOrNull(run.timing.judge_seconds),
  }
}

export function caseCounts(run) {
  const counts = {
    not_run: 0,
    agent_failed: 0,
    agent_completed: 0,
    judge_failed: 0,
    completed: 0,
  }
  for (const item of run.cases) {
    if (Object.hasOwn(counts, item.case_status)) counts[item.case_status] += 1
  }
  return counts
}

export function storedMean(row) {
  if (!row || !Object.hasOwn(row, "derived_mean")) return null
  return finiteOrNull(row.derived_mean)
}

export function meanSeries(rows) {
  if (!Array.isArray(rows)) return []
  return rows
    .filter((row) => storedMean(row) !== null)
    .map((row) => ({ label: row.name, value: storedMean(row) }))
}

export function caseMetric(caseRecord, name, field) {
  const list = caseRecord[field]
  if (!Array.isArray(list)) return { state: "not_scored", metric: null }
  const metric = list.find((item) => item && item.name === name) ?? null
  if (!metric) return { state: "not_scored", metric: null }
  if (typeof metric.error === "string" && metric.error) return { state: "metric_error", metric }
  if (finiteOrNull(metric.score) === null) return { state: "missing", metric }
  if (metric.success === true) return { state: "scored_pass", metric }
  if (metric.success === false) return { state: "scored_fail", metric }
  return { state: "scored", metric }
}

export function caseMetricForStage(caseRecord, name, field) {
  const primary = caseMetric(caseRecord, name, field)
  if (primary.metric || field !== "stage1_metrics") return primary
  return caseMetric(caseRecord, name, "stage2_metrics")
}

function aggregateFor(run, name, aggregateKey) {
  const primary = Array.isArray(run.aggregates?.[aggregateKey]) ? run.aggregates[aggregateKey] : []
  const found = primary.find((row) => row.name === name)
  if (found) return found
  if (aggregateKey !== "stage1") return null
  const secondary = Array.isArray(run.aggregates?.stage2) ? run.aggregates.stage2 : []
  return secondary.find((row) => row.name === name) ?? null
}

function metricSection(run, aggregateKey, names, field) {
  return names.map((name) => {
    const aggregate = aggregateFor(run, name, aggregateKey)
    const cases = run.cases.map((caseRecord) => ({
      ordinal: caseRecord.ordinal,
      record_id: caseRecord.record_id,
      case_status: caseRecord.case_status,
      ...caseMetricForStage(caseRecord, name, field),
    }))
    return { name, aggregate, cases }
  })
}

export function metricSections(run) {
  return {
    stage1: metricSection(run, "stage1", STAGE1_METRICS, "stage1_metrics"),
    stage2: metricSection(run, "stage2", STAGE2_METRICS, "stage2_metrics"),
  }
}

const REPORT_METRICS = [...STAGE1_METRICS, ...STAGE2_METRICS]

function caseRows(cases, readingFor) {
  return cases.map((caseRecord) => ({
    ordinal: caseRecord.ordinal,
    record_id: caseRecord.record_id,
    case_status: caseRecord.case_status,
    ...readingFor(caseRecord),
  }))
}

/**
 * One ordered report for the seven metrics.
 *
 * A trace metric uses its Stage 1 object when that object is stored, and
 * Stage 2 only when the Stage 1 object is absent. Argument Correctness, Tool
 * Correctness, and Answer Correctness use Stage 2. A run with
 * runner.remaining_only set to true leaves the four trace metrics not run
 * and does not read a Stage 2 copy of those names. The two stored copies are
 * never averaged.
 *
 * Returns seven rows of { name, aggregate, cases }. Each case carries the
 * caseMetric() state and the chosen metric object.
 */
export function metricReport(run) {
  const remainingOnly = run?.runner?.remaining_only === true
  const cases = Array.isArray(run?.cases) ? run.cases : []
  return REPORT_METRICS.map((name) => {
    const trace = STAGE1_METRICS.includes(name)
    if (trace && remainingOnly) {
      return {
        name,
        aggregate: null,
        cases: caseRows(cases, () => ({ state: "not_scored", metric: null })),
      }
    }
    const field = trace ? "stage1_metrics" : "stage2_metrics"
    const aggregateKey = trace ? "stage1" : "stage2"
    return {
      name,
      aggregate: aggregateFor(run, name, aggregateKey),
      cases: caseRows(cases, (caseRecord) => caseMetricForStage(caseRecord, name, field)),
    }
  })
}

export function reportTableRows(run) {
  return metricReport(run).map((row) => row.aggregate ?? { name: row.name, stored: false })
}

export function caseVerdicts(run, ordinal) {
  return metricReport(run).map((row) => {
    const item = row.cases.find((entry) => entry.ordinal === ordinal)
    return {
      name: row.name,
      slot: metricSlotStatus(row),
      state: item?.state ?? "not_scored",
      metric: item?.metric ?? null,
      case_status: item?.case_status,
    }
  })
}

export function metricSlotStatus(section) {
  const recorded = section.cases.some((item) => item.metric)
  if (!recorded && section.aggregate == null) return "not_run"
  return "recorded"
}

export function metricCaseLabel(item, slotStatus) {
  if (item.state === "scored_pass") return "Completed · success true"
  if (item.state === "scored_fail") return "Completed · success false"
  if (item.state === "scored") return "Completed · score stored"
  if (item.state === "metric_error") return "Evaluation error"
  if (item.state === "missing") return "Completed, not scored"
  if (slotStatus === "not_run") return "Not run"
  if (item.case_status === "not_run" || item.case_status === "agent_failed") return "Not run"
  if (item.case_status === "completed") return "Not scored"
  return "Unavailable"
}

export function chartRows(section) {
  const threshold = finiteOrNull(section.aggregate?.threshold)
  return section.cases.map((item) => {
    const score = item.state === "not_scored" || item.state === "missing" ? null : finiteOrNull(item.metric?.score)
    return {
      ordinal: item.ordinal,
      score,
      state: item.state,
      threshold,
    }
  })
}

export function answerReading(caseRecord) {
  if (typeof caseRecord.answer === "string") return "stored"
  if (caseRecord.case_status === "not_run" || caseRecord.case_status === "agent_failed") return "unavailable"
  return "missing"
}

export function evidenceState(value) {
  if (!Array.isArray(value)) return "not_stored"
  if (value.length === 0) return "empty"
  return "stored"
}

export function traceReading(caseRecord) {
  return {
    ordinal: caseRecord.ordinal,
    evidence_state: evidenceState(caseRecord.tool_evidence),
    calls: Array.isArray(caseRecord.tool_evidence) ? caseRecord.tool_evidence : [],
    stage1_trace: caseRecord.stage1_trace ?? null,
  }
}

function errorDetail(error) {
  if (!error || typeof error.error_type !== "string" || typeof error.error_message !== "string") {
    return "The case is marked failed and no error object was stored."
  }
  return `${error.error_type}: ${error.error_message}`
}

function phaseGroup(phase) {
  if (phase === "agent" || phase === "judge" || phase === "persist" || phase === "stage1_capture") return phase
  return "incomplete"
}

function phaseTitle(phase) {
  if (phase === "agent") return "Run failure during the agent"
  if (phase === "judge") return "Run failure during the judge"
  if (phase === "stage1_capture") return "Run failure during stage 1 capture"
  if (phase === "persist") return "Run failure while saving"
  return "Run failure"
}

function selectedMetricField(caseRecord, name, metric) {
  if (STAGE1_METRICS.includes(name)) {
    const list = caseRecord.stage1_metrics
    if (Array.isArray(list) && list.includes(metric)) return "stage1_metrics"
  }
  return "stage2_metrics"
}

function recordSelectedMetric(findings, caseRecord, name, reading) {
  const metric = reading?.metric
  if (!metric) return
  const field = selectedMetricField(caseRecord, name, metric)
  const ordinal = caseRecord.ordinal
  if (typeof metric.error === "string" && metric.error) {
    findings.push({
      group: "metric_error",
      case_ordinal: ordinal,
      title: metric.name,
      detail: metric.error,
      source: `${field}.error`,
      score: finiteOrNull(metric.score),
    })
    return
  }
  if (metric.success === false) {
    findings.push({
      group: "scored_fail",
      case_ordinal: ordinal,
      title: metric.name,
      detail: scoredFailDetail(metric),
      source: `${field}.success`,
      score: finiteOrNull(metric.score),
    })
  }
}

function scoredFailDetail(metric) {
  const score = finiteOrNull(metric.score) === null ? "Score was not stored" : `Score ${metric.score}`
  const threshold = finiteOrNull(metric.threshold) === null ? "threshold was not stored" : `threshold ${metric.threshold}`
  const reason = typeof metric.reason === "string" && metric.reason ? ` Reason: ${metric.reason}` : ""
  return `${score}. Stored ${threshold}. success is false.${reason}`
}

function toolFinding(item, ordinal, index) {
  const title = typeof item.name === "string" && item.name ? item.name : "Unnamed tool evidence"
  const base = {
    case_ordinal: ordinal,
    title,
    source: `tool_evidence[${index}].outcome`,
  }
  if (item.outcome === "missing_result") {
    return { ...base, group: "missing_evidence", detail: "outcome is missing_result. No matching tool result was stored." }
  }
  if (item.outcome === "unmatched_result") {
    return {
      ...base,
      group: "missing_evidence",
      detail: "outcome is unmatched_result. A tool result was stored without a matching call.",
    }
  }
  if (item.outcome === "malformed_call") {
    return { ...base, group: "tool_error", detail: "outcome is malformed_call." }
  }
  if (item.outcome === "handled_error") {
    return { ...base, group: "tool_error", detail: "outcome is handled_error." }
  }
  if (item.outcome === "business_rejection") {
    return { ...base, group: "business_rejection", detail: "outcome is business_rejection." }
  }
  return null
}

export function agreesWithSummary(summary, run) {
  const row = historyRow(run)
  return (
    summary.run_id === run.run_id &&
    summary.status === run.status &&
    summary.created_at === run.created_at &&
    summary.dataset_id === run.dataset.id &&
    summary.case_count === run.dataset.case_count &&
    summary.sealed_cases === row.sealed_cases &&
    summary.schema_version === run.schema_version
  )
}

export function readingsStayWithStore(run) {
  const board = metricSections(run)
  for (const stage of ["stage1", "stage2"]) {
    const field = stage === "stage1" ? "stage1_metrics" : "stage2_metrics"
    for (const section of board[stage]) {
      const stored = (run.aggregates?.[stage] || []).find((row) => row.name === section.name) ?? null
      if (section.aggregate !== stored) return false
      for (const item of section.cases) {
        const raw = (run.cases.find((caseRecord) => caseRecord.ordinal === item.ordinal)?.[field] || []).find(
          (metric) => metric.name === section.name,
        ) ?? null
        if (item.state === "not_scored") {
          if (raw !== null) return false
          continue
        }
        if (item.metric !== raw) return false
        if (item.state === "missing" && finiteOrNull(raw.score) !== null) return false
        const plotted = chartRows(section).find((point) => point.ordinal === item.ordinal)
        if (item.state === "missing" || item.state === "not_scored") {
          if (plotted.score !== null) return false
        } else if (plotted.score !== finiteOrNull(raw.score)) {
          return false
        }
      }
    }
  }
  for (const caseRecord of run.cases) {
    const trace = traceReading(caseRecord)
    if (Array.isArray(caseRecord.tool_evidence) && trace.calls !== caseRecord.tool_evidence) return false
    if (!Array.isArray(caseRecord.tool_evidence) && trace.calls.length !== 0) return false
    if ((caseRecord.stage1_trace ?? null) !== trace.stage1_trace) return false
  }
  return true
}

export function failureFindings(run) {
  const findings = []
  if (run.failure) {
    findings.push({
      group: phaseGroup(run.failure.phase),
      case_ordinal: run.failure.case_ordinal ?? null,
      title: phaseTitle(run.failure.phase),
      detail: `${run.failure.error_type}: ${run.failure.error_message}`,
      source: "run.failure",
    })
  }
  if (run.stage1?.status === "rejected") {
    findings.push({
      group: "stage1_capture",
      case_ordinal: null,
      title: "Stage 1 attachment was rejected",
      detail: run.stage1.reason ? `Stored reason: ${run.stage1.reason}` : "The rejection reason was not stored.",
      source: "stage1.status",
    })
  }
  if (run.stage1?.tool_alignment === "differ") {
    findings.push({
      group: "stage1_capture",
      case_ordinal: null,
      title: "Stage 1 tool names differ",
      detail: "stage1.tool_alignment is differ. The store recorded a tool-name mismatch.",
      source: "stage1.tool_alignment",
    })
  }

  const report = metricReport(run)
  run.cases.forEach((caseRecord, index) => {
    const ordinal = caseRecord.ordinal
    if (caseRecord.case_status === "not_run") {
      findings.push({
        group: "not_run",
        case_ordinal: ordinal,
        title: "Case was not run",
        detail: "case_status is not_run. No answer or tool evidence is stored for this case.",
        source: "case.case_status",
      })
    }
    if (caseRecord.case_status === "agent_failed") {
      findings.push({
        group: "agent",
        case_ordinal: ordinal,
        title: "Agent failure",
        detail: errorDetail(caseRecord.error),
        source: "case.error",
      })
    }
    if (caseRecord.case_status === "judge_failed") {
      findings.push({
        group: "judge",
        case_ordinal: ordinal,
        title: "Judge failure",
        detail: errorDetail(caseRecord.error),
        source: "case.error",
      })
    }
    if (caseRecord.case_status === "agent_completed") {
      const stage2Empty = !Array.isArray(caseRecord.stage2_metrics) || caseRecord.stage2_metrics.length === 0
      findings.push({
        group: "incomplete",
        case_ordinal: ordinal,
        title: "Judge did not finish this case",
        detail: stage2Empty
          ? "case_status is agent_completed. Stage 2 metrics are empty."
          : "case_status is agent_completed.",
        source: "case.case_status",
      })
    }
    for (const row of report) {
      recordSelectedMetric(findings, caseRecord, row.name, row.cases[index])
    }
    if (Array.isArray(caseRecord.tool_evidence)) {
      if (caseRecord.tool_evidence.length === 0 && SEALED_STATUSES.has(caseRecord.case_status)) {
        findings.push({
          group: "missing_evidence",
          case_ordinal: ordinal,
          title: "No tool calls were stored",
          detail: "tool_evidence is an empty list.",
          source: "case.tool_evidence",
        })
      }
      caseRecord.tool_evidence.forEach((item, evidenceIndex) => {
        const finding = toolFinding(item, ordinal, evidenceIndex)
        if (finding) findings.push(finding)
      })
    }
  })
  return findings
}
