import { useNavigate, useOutletContext, useParams } from "react-router-dom"
import { CaseIndex } from "@/components/run/CaseIndex"
import { Stored } from "@/components/ui/Record"
import { StatusMark } from "@/components/ui/StatusMark"
import { traceReading } from "@/domain/readings"

const outcomeTone = {
  success: "text-sage",
  returned: "text-sage",
  business_rejection: "text-cobalt",
  missing_result: "text-ink/75",
  unmatched_result: "text-ink/75",
  handled_error: "text-vermilion",
  malformed_call: "text-vermilion",
}

function TraceLab() {
  const { run } = useOutletContext()
  const { ordinal } = useParams()
  const selected = run.cases.find((item) => String(item.ordinal) === ordinal) ?? null

  return (
    <div className="grid min-w-0 gap-12 lg:grid-cols-[16rem_minmax(0,1fr)]">
      <div className="min-w-0 lg:hidden">
        <TraceSelect runId={run.run_id} cases={run.cases} ordinal={ordinal} />
      </div>
      <div className="hidden min-w-0 lg:block">
        <CaseIndex runId={run.run_id} cases={run.cases} base="traces" active={ordinal} />
      </div>
      <div className="min-w-0">
        {ordinal === undefined ? (
          <p className="border-l-2 border-line pl-4 text-sm leading-relaxed">
            Select a case to read its stored tool evidence and attached spans.
          </p>
        ) : null}
        {selected ? <TraceDetail caseRecord={selected} /> : null}
        {ordinal !== undefined && !selected ? (
          <p className="mt-4 border-l-2 border-vermilion pl-4 text-sm">
            Case ordinal {ordinal} is not in this run.
          </p>
        ) : null}
      </div>
    </div>
  )
}

function TraceSelect({ runId, cases, ordinal }) {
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
          const target = next === "" ? `/runs/${encodeURIComponent(runId)}/traces` : `/runs/${encodeURIComponent(runId)}/traces/${next}`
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

function TraceDetail({ caseRecord }) {
  const reading = traceReading(caseRecord)
  return (
    <div className="min-w-0 space-y-12">
      <header>
        <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Case {caseRecord.ordinal}</p>
        <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
          <h3 className="font-serif text-3xl leading-tight font-medium">Trace lab</h3>
          <StatusMark status={caseRecord.case_status} />
        </div>
        <p className="mt-4 max-w-2xl font-mono text-xs break-all">
          record id <Stored value={caseRecord.record_id} />
        </p>
        <p className="mt-4 max-w-2xl text-sm leading-relaxed text-ink/75">
          Only stored calls, results, spans, timestamps, and token counts are shown. A missing field stays null.
        </p>
      </header>
      <section className="min-w-0">
        <h3 className="font-serif text-2xl leading-tight font-medium">Tool calls</h3>
        {reading.evidence_state === "not_stored" ? (
          <p className="mt-4 max-w-2xl border-l-2 border-line pl-4 text-sm">No tool evidence is stored for this case.</p>
        ) : null}
        {reading.evidence_state === "empty" ? (
          <p className="mt-4 max-w-2xl border-l-2 border-line pl-4 text-sm">tool_evidence is an empty list.</p>
        ) : null}
        {reading.calls.map((call, index) => (
          <CallCard key={`${call.order}-${index}`} call={call} />
        ))}
      </section>
      <StageTrace trace={reading.stage1_trace} />
    </div>
  )
}

function CallCard({ call }) {
  const name = call.name === null || call.name === undefined ? "null name" : call.name
  return (
    <article className="min-w-0 border-t border-line py-6">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div className="min-w-0">
          <p className="font-mono text-[11px] tracking-[0.14em] text-ink/75 uppercase">Order {call.order}</p>
          <h4 className="mt-2 font-serif text-xl leading-tight font-medium break-words">{name}</h4>
        </div>
        <p className={`font-mono text-[11px] tracking-[0.14em] uppercase ${outcomeTone[call.outcome] || "text-ink"}`}>
          {call.outcome}
        </p>
      </div>
      <div className="mt-4 grid min-w-0 gap-4 sm:grid-cols-2">
        <TraceFact label="Order" value={call.order} />
        <TraceFact label="tool_call_id" value={call.tool_call_id} />
        <TraceFact label="Status" value={call.status} />
        <TraceFact label="Result name" value={call.result_name} />
        <TraceFact label="Result observed" value={call.result_observed} />
        <TraceFact label="Matched" value={call.matched} />
      </div>
      <div className="mt-6 min-w-0">
        <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">Arguments</p>
        <div className="mt-2 min-w-0 break-words"><Stored value={call.arguments} /></div>
      </div>
      <div className="mt-6 min-w-0">
        <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">Result content</p>
        {call.truncated === true ? (
          <p className="mt-2 max-w-2xl text-sm break-all">
            The store kept a prefix of this content. content_sha256 <span className="font-mono text-xs">{call.content_sha256}</span>
          </p>
        ) : null}
        <div className="mt-2 min-w-0 break-words"><Stored value={call.content} /></div>
      </div>
    </article>
  )
}

function StageTrace({ trace }) {
  return (
    <section className="min-w-0">
      <h3 className="font-serif text-2xl leading-tight font-medium">Attached trace</h3>
      {trace === null ? (
        <p className="mt-4 max-w-2xl border-l-2 border-line pl-4 text-sm">No stage 1 trace is attached to this case.</p>
      ) : (
        <div className="mt-4 space-y-8">
          <div className="grid min-w-0 gap-4 sm:grid-cols-2">
            <TraceFact label="UUID" value={trace.uuid} />
            <TraceFact label="Status" value={trace.status} />
            <TraceFact label="Start" value={trace.start_time} />
            <TraceFact label="End" value={trace.end_time} />
          </div>
          <div className="min-w-0">
            <h4 className="font-serif text-xl leading-tight font-medium">Model spans</h4>
            {trace.llm_spans.length === 0 ? <p className="mt-3 text-sm">llm_spans is empty.</p> : null}
            {trace.llm_spans.map((span, index) => (
              <article key={`${span.name}-${index}`} className="min-w-0 border-t border-line py-4">
                <h5 className="font-serif text-lg leading-tight break-words">{span.name}</h5>
                <div className="mt-3 grid min-w-0 gap-4 sm:grid-cols-2">
                  <TraceFact label="Model" value={span.model} />
                  <TraceFact label="Provider" value={span.provider} />
                  <TraceFact label="Status" value={span.status} />
                  <TraceFact label="Start" value={span.start_time} />
                  <TraceFact label="End" value={span.end_time} />
                  <TraceFact label="Input tokens" value={span.input_token_count} />
                  <TraceFact label="Output tokens" value={span.output_token_count} />
                </div>
              </article>
            ))}
          </div>
          <div className="min-w-0">
            <h4 className="font-serif text-xl leading-tight font-medium">Tool spans</h4>
            {trace.tool_spans.length === 0 ? <p className="mt-3 text-sm">tool_spans is empty.</p> : null}
            {trace.tool_spans.map((span, index) => (
              <article key={`${span.name}-${index}`} className="min-w-0 border-t border-line py-4">
                <h5 className="font-serif text-lg leading-tight break-words">{span.name}</h5>
                <div className="mt-3 grid min-w-0 gap-4 sm:grid-cols-2">
                  <TraceFact label="Status" value={span.status} />
                  <TraceFact label="Start" value={span.start_time} />
                  <TraceFact label="End" value={span.end_time} />
                </div>
                <div className="mt-4 min-w-0">
                  <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">Arguments</p>
                  <div className="mt-2 min-w-0 break-words"><Stored value={span.arguments} /></div>
                </div>
                <div className="mt-4 min-w-0">
                  <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">Content</p>
                  {span.truncated === true ? (
                    <p className="mt-2 max-w-2xl text-sm break-all">
                      The store kept a prefix of this content. content_sha256 <span className="font-mono text-xs">{span.content_sha256}</span>
                    </p>
                  ) : null}
                  <div className="mt-2 min-w-0 break-words"><Stored value={span.content} /></div>
                </div>
              </article>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}

function TraceFact({ label, value }) {
  return (
    <div className="min-w-0 border-t border-line pt-2">
      <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">{label}</p>
      <div className="mt-1 min-w-0 break-words"><Stored value={value} /></div>
    </div>
  )
}

export { TraceLab }
