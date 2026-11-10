import { Link, useOutletContext, useParams } from "react-router-dom"
import { CaseIndex } from "@/components/run/CaseIndex"
import { SectionTitle, Stored } from "@/components/ui/Record"
import { StatusMark } from "@/components/ui/StatusMark"
import { answerReading, caseMetric, evidenceState, STAGE1_METRICS, STAGE2_METRICS } from "@/domain/readings"

const answerNote = {
  stored: "The answer text below is the stored answer.",
  unavailable: "No answer is stored. The case status explains that this evidence was not produced.",
  missing: "The answer field is null.",
}

const evidenceNote = {
  stored: "Tool evidence was stored. Open the trace view for the call order.",
  empty: "tool_evidence is an empty list. That is different from a missing field.",
  not_stored: "tool_evidence is null. No calls were stored for this case.",
}

function CaseExplorer() {
  const { run } = useOutletContext()
  const { ordinal } = useParams()
  const selected = run.cases.find((item) => String(item.ordinal) === ordinal) ?? null

  return (
    <div className="grid gap-10 lg:grid-cols-[16rem_minmax(0,1fr)]">
      <CaseIndex runId={run.run_id} cases={run.cases} base="cases" active={ordinal} />
      <div>
        {ordinal === undefined ? (
          <p className="border-l-2 border-line pl-4 text-sm leading-relaxed">
            Select a case. The list is the stored case order, and an ordinal that is not in the run is not filled in.
          </p>
        ) : null}
        {selected ? <CaseDetail runId={run.run_id} caseRecord={selected} /> : null}
        {ordinal !== undefined && !selected ? (
          <p className="border-l-2 border-vermilion pl-4 text-sm">
            Case ordinal {ordinal} is not in this run.
          </p>
        ) : null}
      </div>
    </div>
  )
}

function CaseDetail({ runId, caseRecord }) {
  const answer = answerReading(caseRecord)
  const evidence = evidenceState(caseRecord.tool_evidence)
  return (
    <div className="space-y-10">
      <header>
        <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Case {caseRecord.ordinal}</p>
        <div className="mt-3 flex flex-wrap items-end justify-between gap-3">
          <h3 className="font-serif text-3xl font-medium">Case record</h3>
          <StatusMark status={caseRecord.case_status} />
        </div>
        <p className="mt-3 font-mono text-xs">
          record id <Stored value={caseRecord.record_id} />
        </p>
      </header>

      <Block title="User input" text={caseRecord.input} />
      <Block title="Expected output" text={caseRecord.expected_output} />

      <section>
        <h3 className="font-serif text-2xl">Actual answer</h3>
        <p className="mt-2 text-sm text-ink/70">{answerNote[answer]}</p>
        <div className="mt-3"><Stored value={caseRecord.answer} /></div>
      </section>

      <section>
        <h3 className="font-serif text-2xl">Expected tools</h3>
        <ToolList tools={caseRecord.expected_tools} empty="expected_tools is empty." />
      </section>

      <section>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h3 className="font-serif text-2xl">Tool evidence</h3>
          <Link to={`/runs/${encodeURIComponent(runId)}/traces/${caseRecord.ordinal}`} className="font-mono text-[11px] tracking-[0.14em] text-cobalt uppercase">
            Open the trace
          </Link>
        </div>
        <p className="mt-2 text-sm text-ink/70">{evidenceNote[evidence]}</p>
        {evidence === "stored" ? <EvidenceTable evidence={caseRecord.tool_evidence} /> : null}
      </section>

      <section>
        <h3 className="font-serif text-2xl">Case error</h3>
        <div className="mt-3">
          {caseRecord.error === null ? (
            <p className="text-sm">error is null.</p>
          ) : (
            <Stored value={caseRecord.error} />
          )}
        </div>
      </section>

      <MetricList title="Stage 1 metrics" names={STAGE1_METRICS} caseRecord={caseRecord} field="stage1_metrics" />
      <MetricList title="Stage 2 metrics" names={STAGE2_METRICS} caseRecord={caseRecord} field="stage2_metrics" />

      <section>
        <SectionTitle kicker="Identity" title="Thread" />
        <p className="text-sm">thread id <Stored value={caseRecord.thread_id} /></p>
        <p className="mt-2 text-sm">conversation <Stored value={caseRecord.conversation} /></p>
      </section>
    </div>
  )
}

function metricStateLabel(state) {
  if (state === "not_scored") return "not scored"
  if (state === "missing") return "score missing"
  if (state === "metric_error") return "metric error"
  if (state === "scored_pass") return "success true"
  if (state === "scored_fail") return "success false"
  return "score stored"
}

function VerdictCell({ reading, field }) {
  if (!reading.metric) return <span className="font-mono text-xs text-ink/50">no verdict</span>
  return <Stored value={reading.metric[field]} />
}

function Block({ title, text }) {
  return (
    <section>
      <h3 className="font-serif text-2xl">{title}</h3>
      <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed">{text}</p>
    </section>
  )
}

function ToolList({ tools, empty }) {
  if (!tools || tools.length === 0) return <p className="mt-3 text-sm">{empty}</p>
  return (
    <ol className="mt-3 border-t border-line">
      {tools.map((tool, index) => (
        <li key={`${tool.name}-${index}`} className="border-b border-line py-3">
          <p className="text-sm">{tool.name}</p>
          <div className="mt-2"><Stored value={tool.arguments} /></div>
        </li>
      ))}
    </ol>
  )
}

function truncationMark(item) {
  if (item.truncated === true) return "prefix stored"
  if (item.truncated === false) return "false"
  return "omitted"
}

function EvidenceTable({ evidence }) {
  return (
    <div className="mt-4 overflow-x-auto border-t border-line" tabIndex={0} aria-label="Tool evidence">
      <table className="w-full min-w-[40rem] border-collapse text-left">
        <thead>
          <tr className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">
            <th scope="col" className="py-3 pr-4 font-medium">Order</th>
            <th scope="col" className="py-3 pr-4 font-medium">Name</th>
            <th scope="col" className="py-3 pr-4 font-medium">Outcome</th>
            <th scope="col" className="py-3 pr-4 font-medium">Matched</th>
            <th scope="col" className="py-3 font-medium">Truncated</th>
          </tr>
        </thead>
        <tbody>
          {evidence.map((item, index) => (
            <tr key={`${item.order}-${index}`} className="border-t border-line">
              <td className="py-3 pr-4 font-mono text-xs">{item.order}</td>
              <td className="py-3 pr-4 text-sm break-words">{item.name === null ? "null" : item.name}</td>
              <td className="py-3 pr-4 font-mono text-[11px] tracking-[0.14em] uppercase">{item.outcome}</td>
              <td className="py-3 pr-4"><Stored value={item.matched} /></td>
              <td className="py-3 font-mono text-xs">{truncationMark(item)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function MetricList({ title, names, caseRecord, field }) {
  return (
    <section>
      <h3 className="font-serif text-2xl">{title}</h3>
      <div className="mt-3 overflow-x-auto border-t border-line">
        <table className="w-full min-w-[44rem] border-collapse text-left">
          <thead>
            <tr className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">
              <th className="py-3 pr-4 font-medium">Metric</th>
              <th className="py-3 pr-4 font-medium">State</th>
              <th className="py-3 pr-4 font-medium">Score</th>
              <th className="py-3 pr-4 font-medium">Success</th>
              <th className="py-3 font-medium">Error</th>
            </tr>
          </thead>
          <tbody>
            {names.map((name) => {
              const reading = caseMetric(caseRecord, name, field)
              return (
                <tr key={name} className="border-t border-line align-top">
                  <td className="py-3 pr-4 text-sm">{name}</td>
                  <td className="py-3 pr-4 text-sm">{metricStateLabel(reading.state)}</td>
                  <td className="py-3 pr-4"><VerdictCell reading={reading} field="score" /></td>
                  <td className="py-3 pr-4"><VerdictCell reading={reading} field="success" /></td>
                  <td className="py-3"><VerdictCell reading={reading} field="error" /></td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export { CaseExplorer }
