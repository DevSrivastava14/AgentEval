import { useOutletContext, useParams } from "react-router-dom"
import { CaseIndex } from "@/components/run/CaseIndex"
import { Stored } from "@/components/ui/Record"
import { traceReading } from "@/domain/readings"

const outcomeTone = {
  success: "text-sage",
  returned: "text-sage",
  business_rejection: "text-cobalt",
  missing_result: "text-vermilion",
  unmatched_result: "text-vermilion",
  handled_error: "text-vermilion",
  malformed_call: "text-vermilion",
}

function TraceLab() {
  const { run } = useOutletContext()
  const { ordinal } = useParams()
  const selected = run.cases.find((item) => String(item.ordinal) === ordinal) ?? null

  return (
    <div className="grid gap-10 lg:grid-cols-[16rem_minmax(0,1fr)]">
      <CaseIndex runId={run.run_id} cases={run.cases} base="traces" active={ordinal} />
      <div>
        {ordinal === undefined ? (
          <p className="border-l-2 border-line pl-4 text-sm leading-relaxed">
            Select a case to read its stored tool evidence and stage 1 spans.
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

function TraceDetail({ caseRecord }) {
  const reading = traceReading(caseRecord)
  return (
    <div className="space-y-12">
      <header>
        <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Case {caseRecord.ordinal}</p>
        <h3 className="mt-2 font-serif text-3xl font-medium">Trace lab</h3>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-ink/75">
          Only stored calls, results, spans, timestamps, and token counts are shown. A missing field stays null.
        </p>
      </header>
      <section>
        <h3 className="font-serif text-2xl">Tool calls</h3>
        {reading.evidence_state === "not_stored" ? (
          <p className="mt-3 border-l-2 border-line pl-4 text-sm">No tool evidence is stored for this case.</p>
        ) : null}
        {reading.evidence_state === "empty" ? (
          <p className="mt-3 border-l-2 border-line pl-4 text-sm">tool_evidence is an empty list.</p>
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
  return (
    <article className="border-t border-line py-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h4 className="font-serif text-2xl">{call.name === null || call.name === undefined ? "null name" : call.name}</h4>
        <p className={`font-mono text-[11px] tracking-[0.14em] uppercase ${outcomeTone[call.outcome] || "text-ink"}`}>
          {call.outcome}
        </p>
      </div>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <TraceFact label="Order" value={call.order} />
        <TraceFact label="tool_call_id" value={call.tool_call_id} />
        <TraceFact label="Status" value={call.status} />
        <TraceFact label="Result name" value={call.result_name} />
        <TraceFact label="Result observed" value={call.result_observed} />
        <TraceFact label="Matched" value={call.matched} />
      </div>
      <div className="mt-4">
        <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">Arguments</p>
        <div className="mt-2"><Stored value={call.arguments} /></div>
      </div>
      <div className="mt-4">
        <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">Result content</p>
        {call.truncated === true ? (
          <p className="mt-2 text-sm">
            The store kept a prefix of this content. content_sha256 <span className="font-mono text-xs">{call.content_sha256}</span>
          </p>
        ) : null}
        <div className="mt-2"><Stored value={call.content} /></div>
      </div>
    </article>
  )
}

function StageTrace({ trace }) {
  return (
    <section>
      <h3 className="font-serif text-2xl">Stage 1 trace</h3>
      {trace === null ? (
        <p className="mt-3 border-l-2 border-line pl-4 text-sm">No stage 1 trace is attached to this case.</p>
      ) : (
        <div className="mt-4 space-y-8">
          <div className="grid gap-4 sm:grid-cols-2">
            <TraceFact label="UUID" value={trace.uuid} />
            <TraceFact label="Status" value={trace.status} />
            <TraceFact label="Start" value={trace.start_time} />
            <TraceFact label="End" value={trace.end_time} />
          </div>
          <div>
            <h4 className="font-serif text-xl">Model spans</h4>
            {trace.llm_spans.length === 0 ? <p className="mt-3 text-sm">llm_spans is empty.</p> : null}
            {trace.llm_spans.map((span, index) => (
              <article key={`${span.name}-${index}`} className="border-t border-line py-4">
                <h5 className="font-serif text-lg">{span.name}</h5>
                <div className="mt-3 grid gap-4 sm:grid-cols-2">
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
          <div>
            <h4 className="font-serif text-xl">Tool spans</h4>
            {trace.tool_spans.length === 0 ? <p className="mt-3 text-sm">tool_spans is empty.</p> : null}
            {trace.tool_spans.map((span, index) => (
              <article key={`${span.name}-${index}`} className="border-t border-line py-4">
                <h5 className="font-serif text-lg">{span.name}</h5>
                <div className="mt-3 grid gap-4 sm:grid-cols-2">
                  <TraceFact label="Status" value={span.status} />
                  <TraceFact label="Start" value={span.start_time} />
                  <TraceFact label="End" value={span.end_time} />
                </div>
                <div className="mt-3">
                  <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">Arguments</p>
                  <div className="mt-2"><Stored value={span.arguments} /></div>
                </div>
                <div className="mt-3">
                  <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">Content</p>
                  {span.truncated === true ? (
                    <p className="mt-2 text-sm">
                      The store kept a prefix of this content. content_sha256 <span className="font-mono text-xs">{span.content_sha256}</span>
                    </p>
                  ) : null}
                  <div className="mt-2"><Stored value={span.content} /></div>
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
    <div className="border-t border-line pt-2">
      <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">{label}</p>
      <div className="mt-1"><Stored value={value} /></div>
    </div>
  )
}

export { TraceLab }
