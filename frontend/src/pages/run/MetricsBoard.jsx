import { Link, useOutletContext } from "react-router-dom"
import { ScoreChart } from "@/components/metrics/ScoreChart"
import { SectionTitle, Stored } from "@/components/ui/Record"
import { chartRows, metricCaseLabel, metricSections, metricSlotStatus, storedMean } from "@/domain/readings"

function MetricsBoard() {
  const { run } = useOutletContext()
  const board = metricSections(run)
  return (
    <div className="space-y-16">
      <MetricStage
        kicker="Stage 1"
        title="Trace metrics"
        text="Task Completion, Step Efficiency, Plan Quality, and Plan Adherence stay in stage 1. They are not averaged with stage 2."
        sections={board.stage1}
        runId={run.run_id}
      />
      <MetricStage
        kicker="Stage 2"
        title="Verdict metrics"
        text="Argument Correctness, Tool Correctness, and Answer Correctness stay in stage 2. The stored answer metric keeps its full name."
        sections={board.stage2}
        runId={run.run_id}
      />
    </div>
  )
}

function MetricStage({ kicker, title, text, sections, runId }) {
  const absent = sections.every((section) => metricSlotStatus(section) === "not_run")
  return (
    <section className="space-y-10">
      <SectionTitle kicker={kicker} title={title} text={text} />
      {absent ? (
        <p className="max-w-2xl border-l-2 border-line pl-4 text-sm leading-relaxed">
          Not run. No verdict is stored for this stage. A missing stage is not a successful evaluation.
        </p>
      ) : null}
      {sections.map((section) => (
        <MetricBlock key={section.name} section={section} runId={runId} />
      ))}
    </section>
  )
}

function MetricBlock({ section, runId }) {
  const rows = chartRows(section)
  const slot = metricSlotStatus(section)
  const mean = storedMean(section.aggregate)
  const numeric = rows.filter((row) => typeof row.score === "number").length
  return (
    <article className="border-t-2 border-cobalt pt-4">
      <h3 className="font-serif text-2xl">{section.name}</h3>
      {slot === "not_run" ? (
        <p className="mt-3 max-w-2xl text-sm leading-relaxed">
          Not run. No verdict is stored for this metric. That absence is not a zero and it is not a successful evaluation.
        </p>
      ) : section.aggregate === null ? (
        <p className="mt-3 max-w-2xl text-sm leading-relaxed">
          Unavailable. The store has no aggregate row for this metric. Cases without a verdict are not scored, and that absence is not a zero.
        </p>
      ) : (
        <dl className="mt-4 grid gap-4 sm:grid-cols-4">
          <Stat label="Threshold" value={section.aggregate.threshold} />
          <Stat label="Passes" value={section.aggregate.passes} />
          <Stat label="Fails" value={section.aggregate.fails} />
          <Stat label="Errors" value={section.aggregate.errors} />
          <Stat label="Not scored" value={section.aggregate.not_scored} />
          <Stat label="Derived mean" value={mean === null ? "not stored" : mean} />
        </dl>
      )}
      {numeric >= 2 ? <ScoreChart rows={rows} threshold={rows[0]?.threshold ?? null} label={section.name} /> : (
        <p className="mt-4 text-sm text-ink/70">
          {slot === "not_run"
            ? "Not run, so there is no chart."
            : numeric === 0
              ? "No numeric score is stored, so there is no chart."
              : "One numeric score is stored. A chart would not add a comparison, so the table carries it."}
        </p>
      )}
      <div className="mt-4 overflow-x-auto border-t border-line">
        <table className="w-full min-w-[48rem] border-collapse text-left">
          <thead>
            <tr className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">
              <th className="py-3 pr-4 font-medium">Case</th>
              <th className="py-3 pr-4 font-medium">State</th>
              <th className="py-3 pr-4 font-medium">Score</th>
              <th className="py-3 pr-4 font-medium">Success</th>
              <th className="py-3 pr-4 font-medium">Error</th>
              <th className="py-3 font-medium">Reason</th>
            </tr>
          </thead>
          <tbody>
            {section.cases.map((item) => (
              <tr key={item.ordinal} className="border-t border-line align-top">
                <td className="py-3 pr-4 font-mono text-xs">
                  <Link to={`/runs/${encodeURIComponent(runId)}/cases/${item.ordinal}`} className="text-cobalt">{item.ordinal}</Link>
                </td>
                <td className="py-3 pr-4 text-sm">{metricCaseLabel(item, slot)}</td>
                <td className="py-3 pr-4"><MetricValue metric={item.metric} field="score" /></td>
                <td className="py-3 pr-4"><MetricValue metric={item.metric} field="success" /></td>
                <td className="py-3 pr-4"><MetricValue metric={item.metric} field="error" /></td>
                <td className="py-3"><MetricValue metric={item.metric} field="reason" /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </article>
  )
}

function MetricValue({ metric, field }) {
  if (!metric) return <span className="font-mono text-xs text-ink/50">no verdict</span>
  return <Stored value={metric[field]} />
}

function Stat({ label, value }) {
  return (
    <div className="border-t border-line pt-3">
      <p className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">{label}</p>
      <p className="mt-1 font-mono text-xs">{String(value)}</p>
    </div>
  )
}

export { MetricsBoard }
