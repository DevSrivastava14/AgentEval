import { Link, useOutletContext } from "react-router-dom"
import { AggregateTable } from "@/components/metrics/AggregateTable"
import { ScoreChart } from "@/components/metrics/ScoreChart"
import { DataTable, DataTableColumn, DataTableHead } from "@/components/ui/DataTable"
import { SectionTitle, Stored } from "@/components/ui/Record"
import { chartRows, metricCaseLabel, metricReport, metricSlotStatus, reportTableRows, storedMean } from "@/domain/readings"

function MetricsBoard() {
  const { run } = useOutletContext()
  const sections = metricReport(run)
  const absent = sections.every((section) => metricSlotStatus(section) === "not_run")
  return (
    <div className="min-w-0 space-y-12">
      <section>
        <SectionTitle
          kicker="Metrics"
          title="Seven metrics"
          text="Each metric appears once, in report order. A stored count is shown as recorded. It is not recalculated here."
        />
        {absent ? (
          <p className="mb-6 max-w-2xl border-l-2 border-line pl-4 text-sm leading-relaxed">
            Not run. No verdict is stored for these metrics. A missing metric is not a successful evaluation.
          </p>
        ) : null}
        <AggregateTable
          title="Metric aggregates"
          rows={reportTableRows(run)}
          empty="This run has no metric aggregate rows."
        />
      </section>
      {sections.map((section) => (
        <MetricBlock key={section.name} section={section} runId={run.run_id} />
      ))}
    </div>
  )
}

function MetricBlock({ section, runId }) {
  const rows = chartRows(section)
  const slot = metricSlotStatus(section)
  const mean = storedMean(section.aggregate)
  const numeric = rows.filter((row) => typeof row.score === "number").length
  return (
    <article className="min-w-0 border-t-2 border-cobalt pt-6">
      <h3 className="font-serif text-xl leading-tight font-medium">{section.name}</h3>
      {slot === "not_run" ? (
        <p className="mt-4 max-w-2xl text-sm leading-relaxed">
          Not run. No verdict is stored for this metric. That absence is not a zero and it is not a successful evaluation.
        </p>
      ) : section.aggregate === null ? (
        <p className="mt-4 max-w-2xl text-sm leading-relaxed">
          Unavailable. The store has no aggregate row for this metric. Cases without a verdict are not scored, and that absence is not a zero.
        </p>
      ) : (
        <dl className="mt-6 grid min-w-0 grid-cols-2 gap-px bg-line sm:grid-cols-3">
          <Stat label="Threshold" value={section.aggregate.threshold} />
          <Stat label="Passes" value={section.aggregate.passes} />
          <Stat label="Fails" value={section.aggregate.fails} />
          <Stat label="Errors" value={section.aggregate.errors} />
          <Stat label="Not scored" value={section.aggregate.not_scored} />
          <Stat label="Derived mean" value={mean === null ? "not stored" : mean} />
        </dl>
      )}
      {numeric >= 2 ? <ScoreChart rows={rows} threshold={rows[0]?.threshold ?? null} label={section.name} /> : (
        <p className="mt-6 text-sm text-ink/70">
          {slot === "not_run"
            ? "Not run, so there is no chart."
            : numeric === 0
              ? "No numeric score is stored, so there is no chart."
              : "One numeric score is stored. A chart would not add a comparison, so the table carries it."}
        </p>
      )}
      <DataTable label={`${section.name} cases`} minWidth="48rem" className="mt-6">
        <DataTableHead>
          <DataTableColumn>Case</DataTableColumn>
          <DataTableColumn>State</DataTableColumn>
          <DataTableColumn align="right">Score</DataTableColumn>
          <DataTableColumn>Success</DataTableColumn>
          <DataTableColumn>Error</DataTableColumn>
          <DataTableColumn flush>Reason</DataTableColumn>
        </DataTableHead>
        <tbody>
          {section.cases.map((item) => (
            <tr key={item.ordinal} className="border-t border-line align-top">
              <td className="py-3 pr-4 font-mono text-xs">
                <Link to={`/runs/${encodeURIComponent(runId)}/cases/${item.ordinal}`} className="text-cobalt">{item.ordinal}</Link>
              </td>
              <td className="py-3 pr-4 text-sm">{metricCaseLabel(item, slot)}</td>
              <td className="py-3 pr-4 text-right"><MetricValue metric={item.metric} field="score" /></td>
              <td className="py-3 pr-4"><MetricValue metric={item.metric} field="success" /></td>
              <td className="py-3 pr-4"><MetricValue metric={item.metric} field="error" /></td>
              <td className="py-3"><MetricValue metric={item.metric} field="reason" /></td>
            </tr>
          ))}
        </tbody>
      </DataTable>
    </article>
  )
}

function MetricValue({ metric, field }) {
  if (!metric) return <span className="font-mono text-xs text-ink/50">no verdict</span>
  return <Stored value={metric[field]} />
}

function Stat({ label, value }) {
  return (
    <div className="min-w-0 bg-paper px-3 py-4">
      <p className="font-mono text-[11px] tracking-[0.14em] text-ink/75 uppercase">{label}</p>
      <p className="mt-2 font-serif text-3xl leading-tight break-all tabular-nums">{String(value)}</p>
    </div>
  )
}

export { MetricsBoard }
