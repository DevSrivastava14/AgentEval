import { Link, useNavigate, useOutletContext, useParams } from "react-router-dom"
import { CaseIndex } from "@/components/run/CaseIndex"
import { DataTable, DataTableColumn, DataTableHead } from "@/components/ui/DataTable"
import { SectionTitle, Stored } from "@/components/ui/Record"
import { StatusMark } from "@/components/ui/StatusMark"
import { answerReading, caseVerdicts, evidenceState, metricCaseLabel } from "@/domain/readings"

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
    <div className="grid min-w-0 gap-12 lg:grid-cols-[16rem_minmax(0,1fr)]">
      <div className="min-w-0 lg:hidden">
        <CaseSelect runId={run.run_id} cases={run.cases} ordinal={ordinal} />
      </div>
      <div className="hidden min-w-0 lg:block">
        <CaseIndex runId={run.run_id} cases={run.cases} base="cases" active={ordinal} />
      </div>
      <div className="min-w-0">
        {ordinal === undefined ? (
          <p className="border-l-2 border-line pl-4 text-sm leading-relaxed">
            Select a case. The list is the stored case order, and an ordinal that is not in the run is not filled in.
          </p>
        ) : null}
        {selected ? <CaseDetail run={run} runId={run.run_id} caseRecord={selected} /> : null}
        {ordinal !== undefined && !selected ? (
          <p className="border-l-2 border-vermilion pl-4 text-sm">
            Case ordinal {ordinal} is not in this run.
          </p>
        ) : null}
      </div>
    </div>
  )
}

function CaseSelect({ runId, cases, ordinal }) {
  const navigate = useNavigate()
  const known = cases.some((item) => String(item.ordinal) === ordinal)
  return (
    <label className="block min-w-0 border-t border-line pt-4">
      <span className="font-mono text-[11px] tracking-[0.14em] text-ink/75 uppercase">Case</span>
      <select
        className="mt-2 w-full min-w-0 rounded-instrument border border-line bg-paper px-3 py-2 font-mono text-xs"
        aria-label="Case ordinal"
        value={known ? ordinal : ""}
        onChange={(event) => {
          const next = event.target.value
          const target = next === "" ? `/runs/${encodeURIComponent(runId)}/cases` : `/runs/${encodeURIComponent(runId)}/cases/${next}`
          navigate(target)
        }}
      >
        <option value="">Select a case</option>
        {cases.map((item) => (
          <option key={item.ordinal} value={String(item.ordinal)}>
            {item.ordinal} · {item.case_status} · {item.record_id === null || item.record_id === undefined ? "record id null" : item.record_id}
          </option>
        ))}
      </select>
    </label>
  )
}

function CaseDetail({ run, runId, caseRecord }) {
  const answer = answerReading(caseRecord)
  const evidence = evidenceState(caseRecord.tool_evidence)
  const verdicts = caseVerdicts(run, caseRecord.ordinal)
  return (
    <div className="min-w-0 space-y-12">
      <header>
        <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Case {caseRecord.ordinal}</p>
        <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
          <h3 className="font-serif text-3xl leading-tight font-medium">Case record</h3>
          <StatusMark status={caseRecord.case_status} />
        </div>
        <p className="mt-4 max-w-2xl font-mono text-xs break-all">
          record id <Stored value={caseRecord.record_id} />
        </p>
      </header>

      <MetricList verdicts={verdicts} />

      <Block title="User input" text={caseRecord.input} />
      <Block title="Expected output" text={caseRecord.expected_output} />

      <section>
        <h3 className="font-serif text-xl leading-tight font-medium">Actual answer</h3>
        <p className="mt-4 max-w-2xl text-sm leading-relaxed text-ink/80">{answerNote[answer]}</p>
        <div className="mt-4 max-w-2xl break-words"><Stored value={caseRecord.answer} /></div>
      </section>

      <section>
        <h3 className="font-serif text-xl leading-tight font-medium">Expected tools</h3>
        <ToolList tools={caseRecord.expected_tools} empty="expected_tools is empty." />
      </section>

      <section>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <h3 className="font-serif text-xl leading-tight font-medium">Tool evidence</h3>
          <Link to={`/runs/${encodeURIComponent(runId)}/traces/${caseRecord.ordinal}`} className="font-mono text-[11px] tracking-[0.14em] text-cobalt uppercase">
            Open the trace
          </Link>
        </div>
        <p className="mt-4 max-w-2xl text-sm leading-relaxed text-ink/80">{evidenceNote[evidence]}</p>
        {evidence === "stored" ? <EvidenceTable evidence={caseRecord.tool_evidence} /> : null}
      </section>

      <section>
        <h3 className="font-serif text-xl leading-tight font-medium">Case error</h3>
        <div className="mt-4 max-w-2xl break-words">
          {caseRecord.error === null ? (
            <p className="text-sm">error is null.</p>
          ) : (
            <Stored value={caseRecord.error} />
          )}
        </div>
      </section>

      <section>
        <SectionTitle kicker="Identity" title="Thread" />
        <p className="max-w-2xl text-sm break-all">thread id <Stored value={caseRecord.thread_id} /></p>
        <p className="mt-4 max-w-2xl text-sm break-words">conversation <Stored value={caseRecord.conversation} /></p>
      </section>
    </div>
  )
}

function VerdictCell({ reading, field }) {
  if (!reading.metric) return <span className="font-mono text-xs text-ink/50">no verdict</span>
  return <Stored value={reading.metric[field]} />
}

function Block({ title, text }) {
  return (
    <section>
      <h3 className="font-serif text-xl leading-tight font-medium">{title}</h3>
      <p className="mt-4 max-w-2xl whitespace-pre-wrap break-words text-sm leading-relaxed">{text}</p>
    </section>
  )
}

function ToolList({ tools, empty }) {
  if (!tools || tools.length === 0) return <p className="mt-4 text-sm">{empty}</p>
  return (
    <ol className="mt-4 border-t border-line">
      {tools.map((tool, index) => (
        <li key={`${tool.name}-${index}`} className="border-b border-line py-3">
          <p className="text-sm">{tool.name}</p>
          <div className="mt-2 min-w-0 break-words"><Stored value={tool.arguments} /></div>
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
    <DataTable label="Tool evidence" minWidth="40rem" className="mt-6">
      <DataTableHead>
        <DataTableColumn align="right">Order</DataTableColumn>
        <DataTableColumn>Name</DataTableColumn>
        <DataTableColumn>Outcome</DataTableColumn>
        <DataTableColumn>Matched</DataTableColumn>
        <DataTableColumn flush>Truncated</DataTableColumn>
      </DataTableHead>
      <tbody>
        {evidence.map((item, index) => (
          <tr key={`${item.order}-${index}`} className="border-t border-line">
            <td className="py-3 pr-4 text-right font-mono text-xs tabular-nums">{item.order}</td>
            <td className="py-3 pr-4 text-sm break-words">{item.name === null ? "null" : item.name}</td>
            <td className="py-3 pr-4 font-mono text-[11px] tracking-[0.14em] uppercase">{item.outcome}</td>
            <td className="py-3 pr-4"><Stored value={item.matched} /></td>
            <td className="py-3 font-mono text-xs">{truncationMark(item)}</td>
          </tr>
        ))}
      </tbody>
    </DataTable>
  )
}

function MetricList({ verdicts }) {
  return (
    <section className="min-w-0">
      <h3 className="font-serif text-xl leading-tight font-medium">Metrics</h3>
      <DataTable label="Case metrics" minWidth="44rem" className="mt-4">
        <DataTableHead>
          <DataTableColumn>Metric</DataTableColumn>
          <DataTableColumn>State</DataTableColumn>
          <DataTableColumn align="right">Score</DataTableColumn>
          <DataTableColumn>Success</DataTableColumn>
          <DataTableColumn flush>Error</DataTableColumn>
        </DataTableHead>
        <tbody>
          {verdicts.map((reading) => (
            <tr key={reading.name} className="border-t border-line align-top">
              <td className="py-3 pr-4 text-sm">{reading.name}</td>
              <td className="py-3 pr-4 text-sm">{metricCaseLabel(reading, reading.slot)}</td>
              <td className="py-3 pr-4 text-right"><VerdictCell reading={reading} field="score" /></td>
              <td className="py-3 pr-4"><VerdictCell reading={reading} field="success" /></td>
              <td className="py-3"><VerdictCell reading={reading} field="error" /></td>
            </tr>
          ))}
        </tbody>
      </DataTable>
    </section>
  )
}

export { CaseExplorer }
