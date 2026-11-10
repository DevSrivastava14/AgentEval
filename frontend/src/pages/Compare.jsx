import { useState } from "react"
import { Link } from "react-router-dom"
import { getRun, listRuns } from "@/api/client"
import { useApi } from "@/api/useApi"
import { FieldList, SectionTitle, Stored } from "@/components/ui/Record"
import { EmptyNote, ErrorNote, LoadingNote } from "@/components/ui/Notice"
import { StatusMark } from "@/components/ui/StatusMark"
import {
  STAGE_SECTIONS,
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
    <section className="min-w-0">
      <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Run comparison</p>
      <h2 className="mt-3 font-serif text-4xl font-medium">Compare saved runs</h2>
      <p className="mt-3 max-w-2xl text-base leading-relaxed text-ink/80">
        The baseline is the reference run. The candidate is the run being compared. Stage 1 and Stage 2 stay separate.
      </p>

      <div className="mt-8">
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
        <div className="mt-8">
          <LoadingNote>Reading the two runs</LoadingNote>
        </div>
      ) : null}
      {requestKey !== "idle" && pair.phase === "error" ? (
        <div className="mt-8">
          <ErrorNote>{pair.message}</ErrorNote>
        </div>
      ) : null}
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
      <span className="font-mono text-[11px] tracking-[0.14em] uppercase">{label}</span>
      <span className="mt-1 block text-sm text-ink/70">{hint}</span>
      <div className="mt-3 grid grid-cols-1">
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="col-start-1 row-start-1 w-full min-w-0 border border-line bg-paper px-3 py-2 font-mono text-xs"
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
    <div className="mt-12 grid min-w-0 gap-12">
      <header>
        <p className="font-mono text-[11px] tracking-[0.18em] text-cobalt uppercase">
          {COMPATIBILITY_LABELS[comparison.compatibility] || comparison.compatibility}
        </p>
        <h3 className="mt-2 font-serif text-3xl font-medium">Comparison</h3>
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
        <FieldList
          items={[
            { label: "Baseline status", value: <StatusMark status={baseline.status} /> },
            { label: "Candidate status", value: <StatusMark status={candidate.status} /> },
            { label: "Baseline created", value: <Stored value={baseline.created_at} /> },
            { label: "Candidate created", value: <Stored value={candidate.created_at} /> },
            { label: "Baseline dataset", value: <DatasetText dataset={comparison.dataset.baseline} /> },
            { label: "Candidate dataset", value: <DatasetText dataset={comparison.dataset.candidate} /> },
            { label: "Baseline agent", value: <ModelText model={baseline.agent} /> },
            { label: "Candidate agent", value: <ModelText model={candidate.agent} /> },
            { label: "Baseline judge", value: <ModelText model={baseline.judge} /> },
            { label: "Candidate judge", value: <ModelText model={candidate.judge} /> },
            { label: "Baseline prompt", value: <Stored value={baseline.prompt?.sha256 ?? null} /> },
            { label: "Candidate prompt", value: <Stored value={candidate.prompt?.sha256 ?? null} /> },
          ]}
        />
      </section>

      <section className="min-w-0">
        <SectionTitle
          kicker="Provenance"
          title="Execution differences"
          text="A listed difference is taken from the comparison. Matching fields are omitted from this list."
        />
        {comparison.execution_differences.length === 0 ? (
          <EmptyNote>No agent, judge, prompt, threshold, or execution differences are recorded.</EmptyNote>
        ) : (
          <div className="min-w-0 max-w-full overflow-x-auto border-t border-line" tabIndex={0} aria-label="Execution differences">
            <table className="w-full min-w-[36rem] border-collapse text-left">
              <caption className="sr-only">Differences between the baseline and candidate runs</caption>
              <thead>
                <tr className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">
                  <th scope="col" className="py-3 pr-4 font-medium">Field</th>
                  <th scope="col" className="py-3 pr-4 font-medium">Baseline</th>
                  <th scope="col" className="py-3 font-medium">Candidate</th>
                </tr>
              </thead>
              <tbody>
                {comparison.execution_differences.map((item) => (
                  <tr key={item.field} className="border-t border-line align-top">
                    <th scope="row" className="py-3 pr-4 text-sm font-medium">{differenceLabel(item.field)}</th>
                    <td className="py-3 pr-4"><Stored value={item.baseline} /></td>
                    <td className="py-3"><Stored value={item.candidate} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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

      {paired ? (
        <>
          {STAGE_SECTIONS.map((stage) => (
            <StageBoard key={stage.key} stage={stage} metrics={comparison[stage.key]} />
          ))}
          <PairedCases cases={comparison.cases} baselineId={baseline.run_id} candidateId={candidate.run_id} />
        </>
      ) : null}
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
                <p className="mt-2 text-sm break-words">{item.input ?? "Input was not stored."}</p>
                <p className="mt-2 font-mono text-[11px] text-ink/60">
                  {item.record_id ? `Record ${item.record_id}` : "No record id"} · ordinal {item.ordinal ?? "null"} ·{" "}
                  {item.case_status ?? "null"}
                </p>
                {change ? (
                  <p className="mt-2 text-sm">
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

function StageBoard({ stage, metrics }) {
  return (
    <section className={stage.key === "stage1" ? "min-w-0 border-l-2 border-cobalt pl-4" : "min-w-0 border-l-2 border-sage pl-4"}>
      <SectionTitle kicker={stage.title} title={`${stage.title} metrics`} text={stage.text} />
      <p className="mb-6 max-w-2xl text-sm leading-relaxed text-ink/80">
        Score movement is the candidate score minus the baseline score. A numeric change is not a pass or fail transition.
      </p>
      <div className="grid min-w-0 gap-8">
        {metrics.map((metric) => (
          <MetricBlock key={metric.name} metric={metric} />
        ))}
      </div>
    </section>
  )
}

function MetricBlock({ metric }) {
  return (
    <article className="min-w-0">
      <h4 className="font-serif text-2xl font-medium">{metric.name}</h4>
      <p className="mt-2 font-mono text-[11px] tracking-[0.12em] text-ink/60 uppercase">
        Baseline threshold <Stored value={metric.baseline_configuration_threshold} />
        {" · "}
        Candidate threshold <Stored value={metric.candidate_configuration_threshold} />
        {" · "}
        {metric.threshold_changed ? "Threshold changed" : "Threshold unchanged"}
      </p>
      {metric.baseline_not_run ? <p className="mt-2 text-sm">Baseline: not run. A missing verdict is not zero.</p> : null}
      {metric.candidate_not_run ? <p className="mt-2 text-sm">Candidate: not run. A missing verdict is not zero.</p> : null}
      <TransitionCounts transitions={metric.transitions} />
      {metric.cases.length === 0 ? (
        <p className="mt-3 text-sm text-ink/70">No paired cases for this metric.</p>
      ) : (
        <div className="mt-3 min-w-0 max-w-full overflow-x-auto" tabIndex={0} aria-label={`${metric.name} comparison`}>
          <table className="w-full min-w-[52rem] border-collapse text-left">
            <caption className="sr-only">{metric.name} baseline and candidate scores</caption>
            <thead>
              <tr className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">
                <th scope="col" className="py-3 pr-3 font-medium">Case</th>
                <th scope="col" className="py-3 pr-3 font-medium">Baseline score</th>
                <th scope="col" className="py-3 pr-3 font-medium">Candidate score</th>
                <th scope="col" className="py-3 pr-3 font-medium">Score movement</th>
                <th scope="col" className="py-3 pr-3 font-medium">Baseline success</th>
                <th scope="col" className="py-3 pr-3 font-medium">Candidate success</th>
                <th scope="col" className="py-3 font-medium">Classification</th>
              </tr>
            </thead>
            <tbody>
              {metric.cases.map((item) => (
                <tr key={item.key} className="border-t border-line align-top">
                  <th scope="row" className="py-3 pr-3 font-mono text-xs font-medium">{item.record_id || item.key}</th>
                  <td className="py-3 pr-3"><Stored value={item.baseline.score} /></td>
                  <td className="py-3 pr-3"><Stored value={item.candidate.score} /></td>
                  <td className="py-3 pr-3">
                    <Stored value={item.score_movement} />
                    <span className="mt-1 block text-[11px] text-ink/55">{movementCaption(item.score_movement)}</span>
                  </td>
                  <td className="py-3 pr-3"><Stored value={item.baseline.success} /></td>
                  <td className="py-3 pr-3"><Stored value={item.candidate.success} /></td>
                  <td className="py-3 text-sm">
                    {classLabel(item.classification)}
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
          </table>
        </div>
      )}
    </article>
  )
}

function TransitionCounts({ transitions }) {
  const visible = Object.entries(transitions).filter(([, count]) => count > 0)
  if (visible.length === 0) return <p className="mt-2 text-sm text-ink/70">No paired case classifications.</p>
  return (
    <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-2">
      {visible.map(([name, count]) => (
        <li key={name} className="font-mono text-[11px] tracking-[0.08em] uppercase">
          {classLabel(name)} {count}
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
        <div className="grid min-w-0 gap-4">
          {paired.map((item) => (
            <article key={item.key} className="min-w-0 border border-line bg-paper px-4 py-4">
              <p className="font-mono text-[11px] tracking-[0.14em] uppercase">
                {item.classification ? classLabel(item.classification) : "Paired case"}
              </p>
              <h3 className="mt-2 font-serif text-2xl font-medium break-all">
                {item.baseline?.record_id || item.candidate?.record_id || item.key}
              </h3>
              <p className="mt-3 text-sm leading-relaxed break-words">{item.baseline?.input || item.candidate?.input || "Input was not stored."}</p>
              <div className="mt-4 grid min-w-0 gap-3 sm:grid-cols-2">
                <CaseSide label="Baseline" runId={baselineId} record={item.baseline} />
                <CaseSide label="Candidate" runId={candidateId} record={item.candidate} />
              </div>
              {item.changed_fields.length > 0 ? (
                <p className="mt-4 text-sm">
                  Changed definition: {item.changed_fields.map(definitionFieldLabel).join(", ")}. A changed definition is not a regression.
                </p>
              ) : null}
              <MetricClassList title="Stage 1" rows={item.stage1} />
              <MetricClassList title="Stage 2" rows={item.stage2} />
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
      <p className="font-mono text-[11px] tracking-[0.14em] uppercase">{label}</p>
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

function MetricClassList({ title, rows }) {
  return (
    <div className="mt-4">
      <h4 className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">{title}</h4>
      <ul className="mt-2 grid gap-2">
        {rows.map((row) => (
          <li key={row.name} className="text-sm">
            <span className="font-medium">{row.name}</span>
            <span className="text-ink/70"> · {classLabel(row.classification)}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export { Compare }
