import { useState } from "react"
import { Link } from "react-router-dom"
import { getRun, listRuns } from "@/api/client"
import { useApi } from "@/api/useApi"
import { DataTable, DataTableColumn, DataTableHead } from "@/components/ui/DataTable"
import { FieldList, SectionTitle, Stored } from "@/components/ui/Record"
import { EmptyNote, ErrorNote, LoadingNote } from "@/components/ui/Notice"
import { StatusMark } from "@/components/ui/StatusMark"
import {
  caseHref,
  classLabel,
  compareAvailability,
  comparisonRequestKey,
  definitionFieldLabel,
  differenceLabel,
  loadComparison,
  movementCaption,
  ordinalDefinitionChange,
  resolveSelection,
  runOptionLabel,
  showPairedResults,
  summariesFromList,
  traceHref,
  COMPATIBILITY_LABELS,
} from "@/domain/compareView"

function loadSummaries() {
  return listRuns().then((body) => {
    const runs = summariesFromList(body)
    if (!runs) throw new Error("The run list could not be read.")
    return runs
  })
}

function classTone(classification) {
  if (classification === "newly_passing" || classification === "unchanged_passing") return "text-sage"
  if (classification === "newly_failing" || classification === "unchanged_failing" || classification === "evaluation_error") {
    return "text-vermilion"
  }
  if (classification === "insufficient_evidence") return "text-ink/75"
  return "text-ink"
}

function Compare() {
  const list = useApi("compare-list", loadSummaries)
  const [baselineId, setBaselineId] = useState("")
  const [candidateId, setCandidateId] = useState("")
  const summaries = list.phase === "ready" && Array.isArray(list.data) ? list.data : []
  const availability = compareAvailability(summaries)
  const selection = resolveSelection(summaries, baselineId, candidateId)
  const requestKey = comparisonRequestKey(selection.baselineId, selection.candidateId)
  const pair = useApi(requestKey, () => {
    if (requestKey === "idle") return Promise.resolve(null)
    return loadComparison({ getRun }, selection.baselineId, selection.candidateId)
  })

  return (
    <section className="min-w-0 space-y-12">
      <header>
        <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Run comparison</p>
        <h2 className="mt-3 font-serif text-4xl font-medium">Compare saved runs</h2>
        <p className="mt-3 max-w-2xl text-base leading-relaxed text-ink/80">
          The baseline is the reference run. The candidate is the run being compared. Each metric is compared once.
        </p>
      </header>

      <div>
        {list.phase === "loading" ? <LoadingNote>Reading saved runs</LoadingNote> : null}
        {list.phase === "error" ? <ErrorNote>{list.message}</ErrorNote> : null}
        {list.phase === "ready" && availability === "empty" ? (
          <EmptyNote>
            No saved evaluations are currently available. Comparisons will appear after evaluations are saved.
          </EmptyNote>
        ) : null}
        {list.phase === "ready" && availability === "need_second" ? (
          <div>
            <EmptyNote>
              Two saved evaluations are needed before a comparison can be performed. One run is in the store.
            </EmptyNote>
            <p className="mt-4 font-mono text-xs break-all">{runOptionLabel(summaries[0])}</p>
          </div>
        ) : null}
        {list.phase === "ready" && availability === "choose" ? (
          <RunSelectors
            runs={summaries}
            baselineId={selection.baselineId}
            candidateId={selection.candidateId}
            onBaseline={setBaselineId}
            onCandidate={setCandidateId}
          />
        ) : null}
        {selection.sameRun ? (
          <p className="mt-4 max-w-xl text-sm leading-relaxed">
            The baseline and the candidate are the same run. Choose two different saved evaluations.
          </p>
        ) : null}
      </div>

      {requestKey !== "idle" && pair.phase === "loading" ? (
        <LoadingNote>Reading the two runs</LoadingNote>
      ) : null}
      {requestKey !== "idle" && pair.phase === "error" ? <ErrorNote>{pair.message}</ErrorNote> : null}
      {requestKey !== "idle" && pair.phase === "ready" && pair.data ? (
        <ComparisonReport
          baseline={pair.data.baseline}
          candidate={pair.data.candidate}
          comparison={pair.data.comparison}
        />
      ) : null}
    </section>
  )
}

function RunSelectors({ runs, baselineId, candidateId, onBaseline, onCandidate }) {
  return (
    <div className="grid min-w-0 gap-4 sm:grid-cols-2">
      <RunSelect
        id="baseline-run"
        label="Baseline"
        hint="Reference run"
        runs={runs}
        value={baselineId}
        blockedId={candidateId}
        onChange={onBaseline}
      />
      <RunSelect
        id="candidate-run"
        label="Candidate"
        hint="Run being compared"
        runs={runs}
        value={candidateId}
        blockedId={baselineId}
        onChange={onCandidate}
      />
    </div>
  )
}

function RunSelect({ id, label, hint, runs, value, blockedId, onChange }) {
  return (
    <label htmlFor={id} className="block min-w-0 border-t border-line pt-4">
      <span className="font-mono text-[11px] tracking-[0.14em] text-ink/75 uppercase">{label}</span>
      <span className="mt-1 block text-sm text-ink/70">{hint}</span>
      <div className="mt-3 grid grid-cols-1">
        <select
          id={id}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="col-start-1 row-start-1 w-full min-w-0 rounded-instrument border border-line bg-paper px-3 py-2 font-mono text-xs"
        >
          <option value="">Select a run</option>
          {runs.map((run) => (
            <option key={run.run_id} value={run.run_id} disabled={run.run_id === blockedId}>
              {runOptionLabel(run)}
            </option>
          ))}
        </select>
      </div>
    </label>
  )
}

function ComparisonReport({ baseline, candidate, comparison }) {
  const paired = showPairedResults(comparison)
  return (
    <div className="grid min-w-0 gap-12">
      <header>
        <p className="font-mono text-[11px] tracking-[0.18em] text-cobalt uppercase">
          {COMPATIBILITY_LABELS[comparison.compatibility] || comparison.compatibility}
        </p>
        <h3 className="mt-2 font-serif text-3xl leading-tight font-medium">Comparison</h3>
        {comparison.reasons.length > 0 ? (
          <ul className="mt-4 max-w-2xl list-disc pl-5 text-sm leading-relaxed">
            {comparison.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 max-w-2xl text-sm leading-relaxed text-ink/80">
            Dataset identity, case definitions, models, prompt digest, and thresholds match.
          </p>
        )}
        {paired ? null : (
          <p className="mt-4 max-w-2xl border-l-2 border-vermilion pl-4 text-sm leading-relaxed">
            These runs were not paired. Unmatched cases are coverage differences. They are not regressions.
          </p>
        )}
      </header>

      <section className="min-w-0">
        <SectionTitle kicker="Runs" title="Identity" text="Model, prompt, and dataset values are the ones stored on each run." />
        <div className="grid min-w-0 gap-8 lg:grid-cols-2">
          <RunIdentity
            title="Baseline"
            runId={baseline.run_id}
            items={[
              { label: "Baseline status", value: <StatusMark status={baseline.status} /> },
              { label: "Baseline created", value: <Stored value={baseline.created_at} /> },
              { label: "Baseline dataset", value: <DatasetText dataset={comparison.dataset.baseline} /> },
              { label: "Baseline agent", value: <ModelText model={baseline.agent} /> },
              { label: "Baseline judge", value: <ModelText model={baseline.judge} /> },
              { label: "Baseline prompt", value: <Stored value={baseline.prompt?.sha256 ?? null} /> },
            ]}
          />
          <RunIdentity
            title="Candidate"
            runId={candidate.run_id}
            items={[
              { label: "Candidate status", value: <StatusMark status={candidate.status} /> },
              { label: "Candidate created", value: <Stored value={candidate.created_at} /> },
              { label: "Candidate dataset", value: <DatasetText dataset={comparison.dataset.candidate} /> },
              { label: "Candidate agent", value: <ModelText model={candidate.agent} /> },
              { label: "Candidate judge", value: <ModelText model={candidate.judge} /> },
              { label: "Candidate prompt", value: <Stored value={candidate.prompt?.sha256 ?? null} /> },
            ]}
          />
        </div>
      </section>

      {paired ? (
        <>
          <MetricBoard metrics={comparison.metrics} />
          <PairedCases cases={comparison.cases} baselineId={baseline.run_id} candidateId={candidate.run_id} />
        </>
      ) : null}

      <section className="min-w-0">
        <SectionTitle
          kicker="Provenance"
          title="Execution differences"
          text="A listed difference is taken from the comparison. Matching fields are omitted from this list."
        />
        {comparison.execution_differences.length === 0 ? (
          <EmptyNote>No agent, judge, prompt, threshold, or execution differences are recorded.</EmptyNote>
        ) : (
          <DataTable label="Execution differences" minWidth="36rem">
            <caption className="sr-only">Differences between the baseline and candidate runs</caption>
            <DataTableHead>
              <DataTableColumn>Field</DataTableColumn>
              <DataTableColumn>Baseline</DataTableColumn>
              <DataTableColumn flush>Candidate</DataTableColumn>
            </DataTableHead>
            <tbody>
              {comparison.execution_differences.map((item) => (
                <tr key={item.field} className="border-t border-line align-top">
                  <th scope="row" className="py-3 pr-4 text-sm font-medium">{differenceLabel(item.field)}</th>
                  <td className="py-3 pr-4"><Stored value={item.baseline} /></td>
                  <td className="py-3"><Stored value={item.candidate} /></td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </section>

      <section className="min-w-0">
        <SectionTitle kicker="Coverage" title="Case coverage" text={comparison.coverage.note} />
        {comparison.coverage.insufficient_execution.length > 0 ? (
          <p className="mb-4 max-w-2xl text-sm leading-relaxed">
            {comparison.coverage.insufficient_execution.length} paired
            {comparison.coverage.insufficient_execution.length === 1 ? " case has" : " cases have"} status not_run.
            A not_run case is insufficient evidence.
          </p>
        ) : null}
        <CoverageList
          title="Baseline only"
          runs={comparison.coverage.baseline_only}
          side="baseline"
          definitionChanges={comparison.coverage.definition_changes}
        />
        <CoverageList
          title="Candidate only"
          runs={comparison.coverage.candidate_only}
          side="candidate"
          definitionChanges={comparison.coverage.definition_changes}
        />
      </section>
    </div>
  )
}

function RunIdentity({ title, runId, items }) {
  return (
    <div className="min-w-0 border-t-2 border-cobalt pt-4">
      <h3 className="font-serif text-xl leading-tight font-medium">{title}</h3>
      <p className="mt-2 max-w-2xl font-mono text-xs break-all">{runId}</p>
      <FieldList items={items} />
    </div>
  )
}

function DatasetText({ dataset }) {
  return (
    <span>
      {dataset.id ?? "null"}
      <span className="mt-1 block font-mono text-[11px] text-ink/55">
        {dataset.version === null || dataset.version === undefined ? "version null" : dataset.version}
      </span>
    </span>
  )
}

function ModelText({ model }) {
  if (!model) return <Stored value={null} />
  return (
    <span>
      {model.model ?? "null"}
      <span className="mt-1 block font-mono text-[11px] text-ink/55">{model.provider ?? "null"}</span>
    </span>
  )
}

function CoverageList({ title, runs, side, definitionChanges }) {
  return (
    <div className="mt-6">
      <h3 className="font-mono text-[11px] tracking-[0.14em] uppercase">{title}</h3>
      {runs.length === 0 ? (
        <p className="mt-2 text-sm text-ink/70">No unmatched cases on this side.</p>
      ) : (
        <ul className="mt-3 grid gap-3">
          {runs.map((item, index) => {
            const change = ordinalDefinitionChange(definitionChanges, item.ordinal)
            return (
              <li key={`${side}-${item.record_id ?? "ordinal"}-${item.ordinal ?? index}`} className="border-t border-line py-3">
                <p className="font-mono text-[11px] tracking-[0.14em] text-cobalt uppercase">Coverage difference</p>
                <p className="mt-2 text-sm">This case is in the {side} run. An unmatched case is not a failure.</p>
                <p className="mt-2 max-w-2xl text-sm break-words">{item.input ?? "Input was not stored."}</p>
                <p className="mt-2 font-mono text-[11px] text-ink/60">
                  {item.record_id ? `Record ${item.record_id}` : "No record id"} · ordinal {item.ordinal ?? "null"} ·{" "}
                  {item.case_status ?? "null"}
                </p>
                {change ? (
                  <p className="mt-2 max-w-2xl text-sm">
                    Same ordinal, definition changed: {change.changed_fields.map(definitionFieldLabel).join(", ")}.
                    This is not a regression.
                  </p>
                ) : null}
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

function MetricBoard({ metrics }) {
  return (
    <section className="min-w-0">
      <SectionTitle
        kicker="Metrics"
        title="Seven metrics"
        text="Task Completion, Step Efficiency, Plan Quality, Plan Adherence, Argument Correctness, Tool Correctness, and Answer Correctness [GEval]."
      />
      <p className="mb-6 max-w-2xl text-sm leading-relaxed text-ink/80">
        Score movement is the candidate score minus the baseline score. A numeric change is not a pass or fail transition.
      </p>
      <div className="grid min-w-0 gap-10">
        {metrics.map((metric) => (
          <MetricBlock key={metric.name} metric={metric} />
        ))}
      </div>
    </section>
  )
}

function MetricBlock({ metric }) {
  return (
    <article className="min-w-0 border-t border-line pt-6">
      <h4 className="font-serif text-xl leading-tight font-medium">{metric.name}</h4>
      <p className="mt-3 max-w-2xl font-mono text-[11px] leading-relaxed tracking-[0.12em] text-ink/60 uppercase break-words">
        Baseline threshold <Stored value={metric.baseline_configuration_threshold} />
        {" · "}
        Candidate threshold <Stored value={metric.candidate_configuration_threshold} />
        {" · "}
        {metric.threshold_changed ? "Threshold changed" : "Threshold unchanged"}
      </p>
      {metric.baseline_not_run ? <p className="mt-2 max-w-2xl text-sm">Baseline: not run. A missing verdict is not zero.</p> : null}
      {metric.candidate_not_run ? <p className="mt-2 max-w-2xl text-sm">Candidate: not run. A missing verdict is not zero.</p> : null}
      <TransitionCounts transitions={metric.transitions} />
      {metric.cases.length === 0 ? (
        <p className="mt-3 text-sm text-ink/70">No paired cases for this metric.</p>
      ) : (
        <DataTable label={`${metric.name} comparison`} minWidth="52rem" className="mt-4">
          <caption className="sr-only">{metric.name} baseline and candidate scores</caption>
          <DataTableHead>
            <DataTableColumn>Case</DataTableColumn>
            <DataTableColumn align="right">Baseline score</DataTableColumn>
            <DataTableColumn align="right">Candidate score</DataTableColumn>
            <DataTableColumn align="right">Score movement</DataTableColumn>
            <DataTableColumn>Baseline success</DataTableColumn>
            <DataTableColumn>Candidate success</DataTableColumn>
            <DataTableColumn flush>Classification</DataTableColumn>
          </DataTableHead>
          <tbody>
            {metric.cases.map((item) => (
              <tr key={item.key} className="border-t border-line align-top">
                <th scope="row" className="py-3 pr-4 font-mono text-xs font-medium">{item.record_id || item.key}</th>
                <td className="py-3 pr-4 text-right"><Stored value={item.baseline.score} /></td>
                <td className="py-3 pr-4 text-right"><Stored value={item.candidate.score} /></td>
                <td className="py-3 pr-4">
                  <div className="text-right"><Stored value={item.score_movement} /></div>
                  <span className="mt-1 block text-[11px] text-ink/55">{movementCaption(item.score_movement)}</span>
                </td>
                <td className="py-3 pr-4"><Stored value={item.baseline.success} /></td>
                <td className="py-3 pr-4"><Stored value={item.candidate.success} /></td>
                <td className="py-3 text-sm">
                  <span className={classTone(item.classification)}>{classLabel(item.classification)}</span>
                  {item.classification === "evaluation_error" ? (
                    <span className="mt-1 block break-words text-ink/70">
                      {item.baseline.error || item.candidate.error || "An evaluation error was stored."}
                    </span>
                  ) : null}
                  {item.changed_fields.length > 0 ? (
                    <span className="mt-1 block text-ink/70">
                      Changed definition: {item.changed_fields.map(definitionFieldLabel).join(", ")}. Not a regression.
                    </span>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      )}
    </article>
  )
}

function TransitionCounts({ transitions }) {
  const visible = Object.entries(transitions).filter(([, count]) => count > 0)
  if (visible.length === 0) return <p className="mt-4 text-sm text-ink/70">No paired case classifications.</p>
  return (
    <ul className="mt-4 grid min-w-0 grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3 lg:grid-cols-4">
      {visible.map(([name, count]) => (
        <li key={name} className="min-w-0 border-t border-line pt-2">
          <p className={`font-mono text-[11px] leading-snug tracking-[0.08em] uppercase break-words ${classTone(name)}`}>
            {classLabel(name)}
          </p>
          <p className="mt-1 font-serif text-2xl leading-tight tabular-nums">{count}</p>
        </li>
      ))}
    </ul>
  )
}

function PairedCases({ cases, baselineId, candidateId }) {
  const paired = cases.filter((item) => item.relationship === "paired")
  return (
    <section className="min-w-0">
      <SectionTitle
        kicker="Cases"
        title="Paired cases"
        text="Links open the stored case and trace for that run. This page does not create answers or traces."
      />
      {paired.length === 0 ? (
        <EmptyNote>No shared cases. A case missing from either run is a coverage difference, not a regression.</EmptyNote>
      ) : (
        <div className="grid min-w-0">
          {paired.map((item) => (
            <article key={item.key} className="min-w-0 border-t border-line py-5">
              <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
                <h3 className="font-serif text-xl leading-tight font-medium break-all">
                  {item.baseline?.record_id || item.candidate?.record_id || item.key}
                </h3>
                <p className={`font-mono text-[11px] tracking-[0.14em] uppercase ${item.classification ? classTone(item.classification) : "text-ink"}`}>
                  {item.classification ? classLabel(item.classification) : "Paired case"}
                </p>
              </div>
              <div className="mt-4 grid min-w-0 gap-4 sm:grid-cols-2">
                <CaseSide label="Baseline" runId={baselineId} record={item.baseline} />
                <CaseSide label="Candidate" runId={candidateId} record={item.candidate} />
              </div>
              {item.changed_fields.length > 0 ? (
                <p className="mt-4 max-w-2xl text-sm">
                  Changed definition: {item.changed_fields.map(definitionFieldLabel).join(", ")}. A changed definition is not a regression.
                </p>
              ) : null}
              <MetricMarks rows={item.metrics} />
              <p className="mt-4 max-w-2xl text-sm leading-relaxed break-words">{item.baseline?.input || item.candidate?.input || "Input was not stored."}</p>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}

function CaseSide({ label, runId, record }) {
  const caseLink = caseHref(runId, record?.ordinal)
  const traceLink = traceHref(runId, record?.ordinal)
  return (
    <div className="min-w-0 border-t border-line pt-3">
      <p className="font-mono text-[11px] tracking-[0.14em] text-ink/75 uppercase">{label}</p>
      <p className="mt-2 text-sm">
        Ordinal {record?.ordinal ?? "null"} · <StatusMark status={record?.case_status || "null"} />
      </p>
      <p className="mt-3 flex flex-wrap gap-4 font-mono text-[11px] tracking-[0.12em] uppercase">
        {caseLink ? <Link className="text-cobalt" to={caseLink}>{label} case</Link> : <span>No case ordinal</span>}
        {traceLink ? <Link className="text-cobalt" to={traceLink}>{label} trace</Link> : <span>No trace ordinal</span>}
      </p>
    </div>
  )
}

function MetricMarks({ rows }) {
  return (
    <ol className="mt-4 grid min-w-0 grid-cols-2 gap-x-3 gap-y-3 sm:grid-cols-4 lg:grid-cols-7">
      {rows.map((row) => (
        <li key={row.name} className="min-w-0 border-t border-line pt-2">
          <p className="font-mono text-[11px] leading-snug tracking-[0.06em] text-ink/60 uppercase break-words">{row.name}</p>
          <p className={`mt-1 text-xs leading-snug break-words ${classTone(row.classification)}`}>{classLabel(row.classification)}</p>
        </li>
      ))}
    </ol>
  )
}

export { Compare }
