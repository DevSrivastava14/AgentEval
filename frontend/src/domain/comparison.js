/**
 * Pure comparison of two validated agenteval-run-v1 objects.
 *
 * compareRuns(baseline, candidate) does not mutate its arguments, read
 * files, or call a service. It does not read aggregates. Aggregate `scores`
 * arrays omit cases without a verdict, so an index in that array is not a
 * case ordinal.
 *
 * Compatibility
 * - incompatible: schema_version, dataset.id, or dataset.version differs.
 *   Cases are not paired.
 * - fully_comparable: dataset identity matches, every case pairs, and the
 *   prompt digest, agent provider and model, judge provider and model,
 *   metric thresholds, and execution configuration match.
 * - partially_comparable: dataset identity matches and paired cases are still
 *   compared, while `reasons` lists the remaining differences.
 *
 * Identity
 * - original-seven-goldens pairs on ordinal only when `input` is identical.
 *   A different input at that ordinal stays a coverage difference, and the
 *   result also names that ordinal as a changed definition.
 * - agenteval-dataset-v1 pairs on record_id. Ordinal is not the identity.
 * - Any other dataset id is unsupported: the runs are incompatible and no
 *   case is paired.
 * - Thread ids, trace ids, timestamps, and tool-call ids are never identities.
 *
 * A paired case whose input, expected_output, or expected_tools differ is
 * definition_changed. Its metric transitions and score movement stay empty.
 * The stored metric evidence is still returned.
 *
 * Classification uses the verdict metricReport() selects for each run.
 * The seven metrics stay in one list and the two stored copies are never
 * averaged. score_movement is the candidate score minus the baseline score,
 * and only when both are finite. That number is not an improvement or a
 * regression. Null stays null. A case missing from either run is coverage,
 * never a regression. A paired case whose status is not_run is insufficient
 * evidence, not a missing case. Stored success is never recomputed against
 * the other run's threshold. A remaining_only run leaves its four trace
 * metrics not run, including when Stage 2 still holds a copy.
 *
 * Return value
 * {
 *   compatibility: "incompatible" | "fully_comparable" | "partially_comparable",
 *   reasons: string[],
 *   identity_rule: "not_paired" | "ordinal_and_input" | "record_id" | "unsupported",
 *   schema: { baseline, candidate, same },
 *   dataset: { same_identity, baseline, candidate, differences },
 *   execution_differences: [{ field, baseline, candidate }],
 *   coverage: {
 *     paired, baseline_only, candidate_only, definition_changes,
 *     insufficient_execution, baseline_case_count, candidate_case_count, note
 *   },
 *   metrics: MetricComparison[],
 *   cases: CaseComparison[]
 * }
 *
 * MetricComparison carries the seven known metric names, configuration
 * thresholds, a threshold_changed flag, not-run flags, transition counts,
 * and one row per paired case. It has no mean. A metric case row carries
 * classification, transition, score_movement, and baseline/candidate
 * evidence `{ state, score, success, threshold, error }`. `transition` is
 * null unless classification is a pass/fail transition.
 *
 * CaseComparison.relationship is "paired", "baseline_only", or
 * "candidate_only". Unpaired cases use classification
 * "coverage_difference" and do not contribute metric rows. Paired cases
 * leave classification null and report each of the seven metrics once.
 */

import { STAGE1_METRICS, STAGE2_METRICS, metricReport } from "./readings.js"

export const ORIGINAL_SEVEN_DATASET_ID = "original-seven-goldens"

const DATASET_V1_ID = "agenteval-dataset-v1"

const SUPPORTED_DATASET_IDS = new Set([ORIGINAL_SEVEN_DATASET_ID, DATASET_V1_ID])

const KNOWN_METRICS = [...STAGE1_METRICS, ...STAGE2_METRICS]

const TRANSITIONS = new Set([
  "newly_failing",
  "newly_passing",
  "unchanged_passing",
  "unchanged_failing",
])

const EXECUTION_FIELDS = [
  ["prompt.sha256", (run) => run?.prompt?.sha256 ?? null],
  ["agent.provider", (run) => run?.agent?.provider ?? null],
  ["agent.model", (run) => run?.agent?.model ?? null],
  ["judge.provider", (run) => run?.judge?.provider ?? null],
  ["judge.model", (run) => run?.judge?.model ?? null],
  ["runner.remaining_only", (run) => run?.runner?.remaining_only ?? null],
  ["configuration.use_cache", (run) => run?.configuration?.use_cache ?? null],
  ["configuration.write_cache", (run) => run?.configuration?.write_cache ?? null],
  ["configuration.run_async", (run) => run?.configuration?.run_async ?? null],
  ["configuration.inspect_after_run", (run) => run?.configuration?.inspect_after_run ?? null],
]

function isRecord(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value)
}

function finiteOrNull(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return null
  return value
}

function casesOf(run) {
  return Array.isArray(run?.cases) ? run.cases : []
}

function text(value) {
  return typeof value === "string" ? value : null
}

function recordId(caseRecord) {
  return typeof caseRecord?.record_id === "string" && caseRecord.record_id ? caseRecord.record_id : null
}

function sameInput(left, right) {
  const baseline = text(left?.input)
  const candidate = text(right?.input)
  return baseline !== null && baseline === candidate
}

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map((item) => canonical(item)).join(",")}]`
  if (value && typeof value === "object") {
    const keys = Object.keys(value).sort()
    return `{${keys.map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`).join(",")}}`
  }
  return JSON.stringify(value ?? null)
}

function cloneData(value) {
  if (value === undefined) return null
  return structuredClone(value)
}

function changedDefinitionFields(left, right) {
  const changed = []
  if (text(left?.input) !== text(right?.input)) changed.push("input")
  if (text(left?.expected_output) !== text(right?.expected_output)) changed.push("expected_output")
  const leftTools = left?.expected_tools === undefined ? null : left.expected_tools
  const rightTools = right?.expected_tools === undefined ? null : right.expected_tools
  if (canonical(leftTools) !== canonical(rightTools)) changed.push("expected_tools")
  return changed
}

function definitionSnapshot(caseRecord) {
  const ref = caseRef(caseRecord)
  return {
    ...ref,
    expected_output: text(caseRecord?.expected_output),
    expected_tools: cloneData(caseRecord?.expected_tools),
  }
}

function definitionChange(relationship, key, baselineCase, candidateCase, changedFields) {
  return {
    relationship,
    key,
    changed_fields: changedFields,
    baseline: definitionSnapshot(baselineCase),
    candidate: definitionSnapshot(candidateCase),
  }
}

function caseRef(caseRecord) {
  if (!caseRecord) return null
  return {
    ordinal: Number.isInteger(caseRecord.ordinal) ? caseRecord.ordinal : null,
    record_id: recordId(caseRecord),
    input: text(caseRecord.input),
    case_status: text(caseRecord.case_status),
  }
}

function unpairedKey(side, caseRecord) {
  const id = recordId(caseRecord)
  if (id) return `${side}:record:${id}`
  return `${side}:ordinal:${Number.isInteger(caseRecord?.ordinal) ? caseRecord.ordinal : "none"}`
}

function datasetView(run) {
  const dataset = isRecord(run?.dataset) ? run.dataset : {}
  return {
    id: dataset.id ?? null,
    version: dataset.version ?? null,
    case_count: dataset.case_count ?? null,
    dataset_v1_used: dataset.dataset_v1_used ?? null,
    reference_date: dataset.reference_date ?? null,
  }
}

function schemaView(run) {
  return isRecord(run) ? (run.schema_version ?? null) : null
}

function datasetIdOf(run) {
  if (!isRecord(run)) return null
  return run.dataset?.id ?? null
}

function unsupportedReasons(baseline, candidate) {
  if (!isRecord(baseline) || !isRecord(candidate)) return []
  const left = datasetIdOf(baseline)
  const right = datasetIdOf(candidate)
  const reasons = []
  if (!SUPPORTED_DATASET_IDS.has(left)) reasons.push(`dataset.id ${JSON.stringify(left)} is unsupported`)
  if (right !== left && !SUPPORTED_DATASET_IDS.has(right)) {
    reasons.push(`dataset.id ${JSON.stringify(right)} is unsupported`)
  }
  return reasons
}

function incompatibilityReasons(baseline, candidate) {
  if (!isRecord(baseline) || !isRecord(candidate)) return ["one run is missing"]
  const reasons = []
  if (schemaView(baseline) !== schemaView(candidate)) reasons.push("schema_version differs")
  if ((baseline.dataset?.id ?? null) !== (candidate.dataset?.id ?? null)) reasons.push("dataset.id differs")
  if ((baseline.dataset?.version ?? null) !== (candidate.dataset?.version ?? null)) {
    reasons.push("dataset.version differs")
  }
  return reasons
}

function pairOriginalSeven(baseCases, candCases) {
  const candByOrdinal = new Map()
  for (const item of candCases) {
    if (Number.isInteger(item?.ordinal) && !candByOrdinal.has(item.ordinal)) candByOrdinal.set(item.ordinal, item)
  }
  const used = new Set()
  const paired = []
  const baselineOnly = []
  const ordinalDefinitionChanges = []
  for (const item of baseCases) {
    const match = Number.isInteger(item?.ordinal) ? candByOrdinal.get(item.ordinal) : null
    if (match && !used.has(match) && sameInput(item, match)) {
      used.add(match)
      paired.push({ key: `ordinal:${item.ordinal}`, baseline: item, candidate: match })
    } else {
      if (match && !used.has(match)) {
        ordinalDefinitionChanges.push(
          definitionChange(
            "unpaired_ordinal",
            `ordinal:${item.ordinal}`,
            item,
            match,
            changedDefinitionFields(item, match),
          ),
        )
      }
      baselineOnly.push(item)
    }
  }
  return {
    paired,
    baselineOnly,
    candidateOnly: candCases.filter((item) => !used.has(item)),
    ordinalDefinitionChanges,
  }
}

function pairByRecordId(baseCases, candCases) {
  const candById = new Map()
  for (const item of candCases) {
    const id = recordId(item)
    if (id && !candById.has(id)) candById.set(id, item)
  }
  const used = new Set()
  const paired = []
  const baselineOnly = []
  for (const item of baseCases) {
    const id = recordId(item)
    const match = id ? candById.get(id) : null
    if (match && !used.has(match)) {
      used.add(match)
      paired.push({ key: `record:${id}`, baseline: item, candidate: match })
    } else {
      baselineOnly.push(item)
    }
  }
  return {
    paired,
    baselineOnly,
    candidateOnly: candCases.filter((item) => !used.has(item)),
    ordinalDefinitionChanges: [],
  }
}

function pairCases(baseline, candidate) {
  const baseCases = casesOf(baseline)
  const candCases = casesOf(candidate)
  if ((baseline?.dataset?.id ?? null) === ORIGINAL_SEVEN_DATASET_ID) return pairOriginalSeven(baseCases, candCases)
  return pairByRecordId(baseCases, candCases)
}

function thresholdMap(run) {
  const map = new Map()
  const metrics = run?.configuration?.metrics
  if (!Array.isArray(metrics)) return map
  for (const item of metrics) {
    if (!item || typeof item.name !== "string" || map.has(item.name)) continue
    map.set(item.name, finiteOrNull(item.threshold))
  }
  return map
}

function executionDifferences(baseline, candidate) {
  const differences = []
  for (const [field, read] of EXECUTION_FIELDS) {
    const left = read(baseline)
    const right = read(candidate)
    if (left !== right) differences.push({ field, baseline: left, candidate: right })
  }
  const leftThresholds = thresholdMap(baseline)
  const rightThresholds = thresholdMap(candidate)
  for (const name of KNOWN_METRICS) {
    if (!leftThresholds.has(name) && !rightThresholds.has(name)) continue
    const left = leftThresholds.has(name) ? leftThresholds.get(name) : null
    const right = rightThresholds.has(name) ? rightThresholds.get(name) : null
    if (left !== right) {
      differences.push({
        field: `configuration.metrics.${name}.threshold`,
        baseline: left,
        candidate: right,
      })
    }
  }
  return differences
}

function datasetDifferences(baselineView, candidateView) {
  const differences = []
  for (const field of ["id", "version", "case_count", "dataset_v1_used", "reference_date"]) {
    if (baselineView[field] !== candidateView[field]) {
      differences.push({
        field: `dataset.${field}`,
        baseline: baselineView[field],
        candidate: candidateView[field],
      })
    }
  }
  return differences
}

function evidenceOf(reading) {
  const metric = reading?.metric
  return {
    state: reading?.state ?? "not_scored",
    score: finiteOrNull(metric?.score),
    success: metric?.success === true || metric?.success === false ? metric.success : null,
    threshold: finiteOrNull(metric?.threshold),
    error: typeof metric?.error === "string" && metric.error ? metric.error : null,
  }
}

function emptyTransitions() {
  return {
    newly_failing: 0,
    newly_passing: 0,
    unchanged_passing: 0,
    unchanged_failing: 0,
    evaluation_error: 0,
    insufficient_evidence: 0,
    definition_changed: 0,
  }
}

const ABSENT_READING = { state: "not_scored", metric: null }

function reportIndex(run) {
  const report = metricReport(run)
  const byCase = new Map()
  casesOf(run).forEach((caseRecord, index) => {
    const byName = new Map()
    for (const row of report) byName.set(row.name, row.cases[index] ?? ABSENT_READING)
    byCase.set(caseRecord, byName)
  })
  return { report, byCase }
}

function readingFor(index, caseRecord, name) {
  return index.byCase.get(caseRecord)?.get(name) ?? ABSENT_READING
}

function classifyPair(baselineCase, candidateCase, name, baselineReading, candidateReading, options) {
  const baseline = evidenceOf(baselineReading)
  const candidate = evidenceOf(candidateReading)
  const changedFields = Array.isArray(options.changedFields) ? options.changedFields : []
  const scoreMovement =
    changedFields.length > 0 || baseline.score === null || candidate.score === null
      ? null
      : candidate.score - baseline.score
  const baselinePassFail = baselineReading.state === "scored_pass" || baselineReading.state === "scored_fail"
  const candidatePassFail = candidateReading.state === "scored_pass" || candidateReading.state === "scored_fail"

  let classification = "insufficient_evidence"
  if (changedFields.length > 0) {
    classification = "definition_changed"
  } else if (baselineReading.state === "metric_error" || candidateReading.state === "metric_error") {
    classification = "evaluation_error"
  } else if (baselineCase?.case_status === "not_run" || candidateCase?.case_status === "not_run") {
    classification = "insufficient_evidence"
  } else if (baselinePassFail && candidatePassFail) {
    if (baselineReading.state === "scored_pass" && candidateReading.state === "scored_fail") {
      classification = "newly_failing"
    } else if (baselineReading.state === "scored_fail" && candidateReading.state === "scored_pass") {
      classification = "newly_passing"
    } else if (baselineReading.state === "scored_pass") {
      classification = "unchanged_passing"
    } else {
      classification = "unchanged_failing"
    }
  }

  return {
    name,
    classification,
    transition: TRANSITIONS.has(classification) ? classification : null,
    score_movement: scoreMovement,
    changed_fields: changedFields,
    baseline,
    candidate,
  }
}

function sideNotRun(index, name) {
  const row = index.report.find((item) => item.name === name)
  if (!row) return true
  return !row.cases.some((item) => item.metric)
}

function storedThreshold(caseRecord, reading) {
  if (caseRecord?.case_status === "not_run") return null
  if (!reading?.metric || reading.state === "not_scored") return null
  return finiteOrNull(reading.metric.threshold)
}

function storedThresholdChanged(pairs, name, leftIndex, rightIndex) {
  return pairs.some((pair) => {
    const left = storedThreshold(pair.baseline, readingFor(leftIndex, pair.baseline, name))
    const right = storedThreshold(pair.candidate, readingFor(rightIndex, pair.candidate, name))
    return left !== null && right !== null && left !== right
  })
}

function buildMetrics(baseline, candidate, pairs) {
  const left = reportIndex(baseline)
  const right = reportIndex(candidate)
  const leftThresholds = thresholdMap(baseline)
  const rightThresholds = thresholdMap(candidate)
  return left.report.map((section) => {
    const name = section.name
    const cases = pairs.map((pair) => {
      const row = classifyPair(
        pair.baseline,
        pair.candidate,
        name,
        readingFor(left, pair.baseline, name),
        readingFor(right, pair.candidate, name),
        { changedFields: changedDefinitionFields(pair.baseline, pair.candidate) },
      )
      return {
        key: pair.key,
        baseline_ordinal: Number.isInteger(pair.baseline?.ordinal) ? pair.baseline.ordinal : null,
        candidate_ordinal: Number.isInteger(pair.candidate?.ordinal) ? pair.candidate.ordinal : null,
        record_id: recordId(pair.baseline) ?? recordId(pair.candidate),
        ...row,
      }
    })
    const transitions = emptyTransitions()
    for (const item of cases) {
      if (Object.hasOwn(transitions, item.classification)) transitions[item.classification] += 1
    }
    const baselineConfigurationThreshold = leftThresholds.has(name) ? leftThresholds.get(name) : null
    const candidateConfigurationThreshold = rightThresholds.has(name) ? rightThresholds.get(name) : null
    return {
      name,
      baseline_not_run: sideNotRun(left, name),
      candidate_not_run: sideNotRun(right, name),
      baseline_configuration_threshold: baselineConfigurationThreshold,
      candidate_configuration_threshold: candidateConfigurationThreshold,
      threshold_changed:
        baselineConfigurationThreshold !== candidateConfigurationThreshold ||
        storedThresholdChanged(pairs, name, left, right),
      transitions,
      cases,
    }
  })
}

function coverageNote(incompatible, baselineCount, candidateCount, paired, baselineOnly, candidateOnly) {
  if (incompatible) {
    return "Cases were not paired because the schema version or dataset identity differs. Cases present on only one side are coverage differences, not regressions."
  }
  const sentences = [
    `The baseline lists ${baselineCount} cases and the candidate lists ${candidateCount} cases.`,
    `${paired.length} cases pair.`,
  ]
  if (baselineOnly.length === 1) {
    sentences.push("1 baseline case has no candidate match.")
  } else if (baselineOnly.length > 1) {
    sentences.push(`${baselineOnly.length} baseline cases have no candidate match.`)
  }
  if (candidateOnly.length === 1) {
    sentences.push("1 candidate case has no baseline match.")
  } else if (candidateOnly.length > 1) {
    sentences.push(`${candidateOnly.length} candidate cases have no baseline match.`)
  }
  const unrun = paired.filter(
    (pair) => pair.baseline?.case_status === "not_run" || pair.candidate?.case_status === "not_run",
  ).length
  if (unrun === 1) {
    sentences.push("1 paired case has status not_run and is insufficient evidence.")
  } else if (unrun > 1) {
    sentences.push(`${unrun} paired cases have status not_run and are insufficient evidence.`)
  }
  return sentences.join(" ")
}

function countPhrase(count, side, other) {
  const noun = count === 1 ? "case has" : "cases have"
  return `${count} ${side} ${noun} no matching ${other} case`
}

function partialReasons(execution, datasetDiffs, pairing) {
  const reasons = execution.map((item) => `${item.field} differs`)
  for (const item of datasetDiffs) {
    if (item.field === "dataset.id" || item.field === "dataset.version") continue
    reasons.push(`${item.field} differs`)
  }
  if (pairing.baselineOnly.length > 0) reasons.push(countPhrase(pairing.baselineOnly.length, "baseline", "candidate"))
  if (pairing.candidateOnly.length > 0) reasons.push(countPhrase(pairing.candidateOnly.length, "candidate", "baseline"))
  for (const pair of pairing.paired) {
    const changed = changedDefinitionFields(pair.baseline, pair.candidate)
    if (changed.length > 0) reasons.push(`case ${pair.key} definition changed: ${changed.join(", ")}`)
  }
  for (const change of pairing.ordinalDefinitionChanges) {
    reasons.push(`ordinal ${change.baseline.ordinal} definition changed: ${change.changed_fields.join(", ")}`)
  }
  return reasons
}

function caseComparison(pair, metrics, index) {
  const notRun = pair.baseline?.case_status === "not_run" || pair.candidate?.case_status === "not_run"
  const changedFields = changedDefinitionFields(pair.baseline, pair.candidate)
  return {
    key: pair.key,
    relationship: "paired",
    classification: changedFields.length > 0 ? "definition_changed" : null,
    changed_fields: changedFields,
    input_match: sameInput(pair.baseline, pair.candidate),
    insufficient_execution: notRun,
    baseline: definitionSnapshot(pair.baseline),
    candidate: definitionSnapshot(pair.candidate),
    metrics: metrics.map((metric) => metric.cases[index]),
  }
}

function coverageCase(side, caseRecord) {
  return {
    key: unpairedKey(side, caseRecord),
    relationship: side === "baseline" ? "baseline_only" : "candidate_only",
    classification: "coverage_difference",
    input_match: null,
    insufficient_execution: false,
    baseline: side === "baseline" ? caseRef(caseRecord) : null,
    candidate: side === "candidate" ? caseRef(caseRecord) : null,
    metrics: [],
  }
}

/**
 * Compare a reference run with a later run.
 * Both arguments are treated as validated agenteval-run-v1 documents.
 */
export function compareRuns(baseline, candidate) {
  const baselineSchema = schemaView(baseline)
  const candidateSchema = schemaView(candidate)
  const baselineDataset = datasetView(baseline)
  const candidateDataset = datasetView(candidate)
  const differences = datasetDifferences(baselineDataset, candidateDataset)
  const unsupported = unsupportedReasons(baseline, candidate)
  const blocking = unsupported.length > 0 ? unsupported : incompatibilityReasons(baseline, candidate)
  const incompatible = blocking.length > 0
  const identityRule =
    unsupported.length > 0
      ? "unsupported"
      : incompatible
        ? "not_paired"
        : datasetIdOf(baseline) === ORIGINAL_SEVEN_DATASET_ID
          ? "ordinal_and_input"
          : "record_id"
  const pairing = incompatible
    ? { paired: [], baselineOnly: casesOf(baseline), candidateOnly: casesOf(candidate), ordinalDefinitionChanges: [] }
    : pairCases(baseline, candidate)
  const execution = executionDifferences(baseline, candidate)
  const reasons = incompatible ? blocking : partialReasons(execution, differences, pairing)
  const metrics = buildMetrics(baseline, candidate, pairing.paired)
  const cases = [
    ...pairing.paired.map((pair, index) => caseComparison(pair, metrics, index)),
    ...pairing.baselineOnly.map((item) => coverageCase("baseline", item)),
    ...pairing.candidateOnly.map((item) => coverageCase("candidate", item)),
  ]
  const baselineCount = casesOf(baseline).length
  const candidateCount = casesOf(candidate).length
  return {
    compatibility: incompatible ? "incompatible" : reasons.length > 0 ? "partially_comparable" : "fully_comparable",
    reasons,
    identity_rule: identityRule,
    schema: {
      baseline: baselineSchema,
      candidate: candidateSchema,
      same: baselineSchema === candidateSchema,
    },
    dataset: {
      same_identity: baselineDataset.id === candidateDataset.id && baselineDataset.version === candidateDataset.version,
      baseline: baselineDataset,
      candidate: candidateDataset,
      differences,
    },
    execution_differences: execution,
    coverage: {
      paired: pairing.paired.map((pair) => ({
        key: pair.key,
        input_match: sameInput(pair.baseline, pair.candidate),
        changed_fields: changedDefinitionFields(pair.baseline, pair.candidate),
        baseline: caseRef(pair.baseline),
        candidate: caseRef(pair.candidate),
      })),
      baseline_only: pairing.baselineOnly.map((item) => caseRef(item)),
      candidate_only: pairing.candidateOnly.map((item) => caseRef(item)),
      definition_changes: [
        ...pairing.paired.flatMap((pair) => {
          const changed = changedDefinitionFields(pair.baseline, pair.candidate)
          if (changed.length === 0) return []
          return [definitionChange("paired", pair.key, pair.baseline, pair.candidate, changed)]
        }),
        ...pairing.ordinalDefinitionChanges,
      ],
      insufficient_execution: cases
        .filter((item) => item.insufficient_execution)
        .map((item) => ({
          key: item.key,
          baseline_status: item.baseline?.case_status ?? null,
          candidate_status: item.candidate?.case_status ?? null,
        })),
      baseline_case_count: baselineCount,
      candidate_case_count: candidateCount,
      note: coverageNote(incompatible, baselineCount, candidateCount, pairing.paired, pairing.baselineOnly, pairing.candidateOnly),
    },
    metrics,
    cases,
  }
}
