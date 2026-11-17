import { lazy, Suspense } from "react"
import { Link } from "react-router-dom"
import { getHealth, getRun, listRuns } from "@/api/client"
import { useApi } from "@/api/useApi"
import { Button } from "@/components/ui/button"
import { DataTable, DataTableColumn, DataTableHead } from "@/components/ui/DataTable"
import { AggregateTable } from "@/components/metrics/AggregateTable"
import { EmptyNote, ErrorNote, LoadingNote } from "@/components/ui/Notice"
import { SectionTitle } from "@/components/ui/Record"
import { StatusMark } from "@/components/ui/StatusMark"
import { palette } from "@/design/tokens"
import { loadOverview, meanSeries, overviewPhase, registerCounts, reportTableRows, runIdentity } from "@/domain/readings"

const MeanChart = lazy(() => import("@/components/metrics/ScoreChart").then((module) => ({ default: module.MeanChart })))

const notes = [
  {
    label: "Evidence",
    text: "Saved runs are read from the approved evaluation_runs directory after the existing validator accepts them.",
  },
  {
    label: "Metrics",
    text: "Each metric is shown once. A missing score remains unscored.",
  },
  {
    label: "Boundary",
    text: "This instrument does not start an evaluation, and it does not treat an unfinished export as a run.",
  },
]

function Overview() {
  const state = useApi("overview", () => loadOverview({ getHealth, listRuns, getRun }))
  const health = state.data?.health ?? "checking"
  const healthLabel = health === "ready" ? "API ready" : health === "offline" ? "API offline" : "Checking API"
  const dot = health === "ready" ? palette.sage : health === "offline" ? palette.vermilion : palette.ink

  return (
    <div className="space-y-12">
      <header>
        <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Evaluation register</p>
        <h2 className="mt-4 max-w-2xl font-serif text-4xl leading-tight font-medium text-ink">
          A paper record of what the agent did, and of what the judge scored.
        </h2>
        <p className="mt-4 max-w-2xl text-base leading-relaxed text-ink/80">
          Observatory reads the saved runs in evaluation_runs. Open a run for its metrics, cases, traces, and
          failure notes.
        </p>
        <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-3">
          <Button asChild variant="cobalt">
            <Link to="/runs">Open the register</Link>
          </Button>
          <p className="font-mono text-[11px] tracking-[0.14em] uppercase">
            <span className="mr-2 inline-block h-2 w-2 align-middle" style={{ backgroundColor: dot }} />
            {healthLabel}
          </p>
        </div>
      </header>
      <section aria-label="Project notes">
        <ol className="grid gap-6 lg:grid-cols-3">
          {notes.map((note, index) => (
            <li key={note.label} className="border-t border-line pt-4">
              <div className="flex items-baseline gap-3">
                <span className="font-mono text-[11px] text-cobalt">0{index + 1}</span>
                <h3 className="font-serif text-xl font-medium">{note.label}</h3>
              </div>
              <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink/80">{note.text}</p>
            </li>
          ))}
        </ol>
      </section>
      <RegisterPanel state={state} />
    </div>
  )
}

function RegisterPanel({ state }) {
  if (state.phase === "loading") return <LoadingNote />
  if (state.phase === "error") return <ErrorNote>{state.message}</ErrorNote>
  const phase = overviewPhase(state.data)
  if (phase === "loading") return <LoadingNote />
  if (phase === "error") return <ErrorNote>{state.data?.message || "The register could not be read."}</ErrorNote>
  if (phase === "empty") {
    return (
      <EmptyNote>
        No saved runs are in the store. An interrupted evaluation is not listed here. This page does not invent
        counts, models, or scores.
      </EmptyNote>
    )
  }
  const { summaries, latest } = state.data
  const counts = registerCounts(summaries)
  const identity = runIdentity(latest)
  const latestSummary = summaries[0]
  return (
    <div className="space-y-12">
      <section aria-label="Run counts">
        <div className="grid grid-cols-2 gap-px bg-line sm:grid-cols-4">
          <Count label="Saved runs" value={counts.total} />
          <Count label="Completed" value={counts.counts.completed} />
          <Count label="Partial" value={counts.counts.partial} />
          <Count label="Failed" value={counts.counts.failed} />
        </div>
      </section>
      <section className="border-t-2 border-cobalt pt-6">
        <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Latest run</p>
        <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
          <h3 className="font-serif text-3xl leading-tight font-medium">{identity.dataset_id}</h3>
          <StatusMark status={identity.status} />
        </div>
        <div className="mt-6 grid gap-x-8 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
          <Fact label="Created" value={identity.created_at} />
          <Fact label="Sealed" value={`${latestSummary.sealed_cases}/${latestSummary.case_count}`} />
          <Fact label="Dataset version" value={identity.dataset_version} />
          <Fact label="Reference date" value={identity.reference_date} />
          <Fact label="Agent" value={`${identity.agent_provider} · ${identity.agent_model}`} />
          <Fact label="Judge" value={`${identity.judge_provider} · ${identity.judge_model}`} />
        </div>
        <Link to={`/runs/${encodeURIComponent(identity.run_id)}`} className="mt-6 inline-block font-mono text-[11px] tracking-[0.14em] text-cobalt uppercase">
          Open this run
        </Link>
      </section>
      <StageBlock
        kicker="Metrics"
        title="Latest metric aggregates"
        rows={reportTableRows(latest)}
        color={palette.cobalt}
        empty="The latest run has no metric aggregate rows. A missing aggregate is not scored as zero."
      />
      <section>
        <SectionTitle kicker="Recent runs" title="Register" />
        <DataTable label="Recent runs" minWidth="40rem">
          <DataTableHead>
            <DataTableColumn>Created</DataTableColumn>
            <DataTableColumn>Status</DataTableColumn>
            <DataTableColumn>Dataset</DataTableColumn>
            <DataTableColumn>Sealed</DataTableColumn>
            <DataTableColumn flush>Run</DataTableColumn>
          </DataTableHead>
          <tbody>
            {summaries.slice(0, 8).map((run) => (
              <tr key={run.run_id} className="border-t border-line align-top">
                <td className="py-3 pr-4 font-mono text-xs">{run.created_at}</td>
                <td className="py-3 pr-4"><StatusMark status={run.status} /></td>
                <td className="py-3 pr-4 text-sm">{run.dataset_id}</td>
                <td className="py-3 pr-4 font-mono text-xs">{run.sealed_cases}/{run.case_count}</td>
                <td className="py-3 font-mono text-xs">
                  <Link to={`/runs/${encodeURIComponent(run.run_id)}`} className="text-cobalt break-all">{run.run_id}</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      </section>
    </div>
  )
}

function StageBlock({ kicker, title, rows, color, empty }) {
  const series = meanSeries(rows)
  return (
    <section>
      <SectionTitle
        kicker={kicker}
        title={title}
        text="These rows belong to the latest run only. A derived mean is shown when the store recorded one, and it is not compared with another run."
      />
      {series.length >= 2 ? (
        <Suspense fallback={<LoadingNote>Reading the chart</LoadingNote>}>
          <MeanChart series={series} color={color} />
        </Suspense>
      ) : null}
      <div className="mt-6">
        <AggregateTable title={title} rows={rows} empty={empty} />
      </div>
    </section>
  )
}

function Count({ label, value }) {
  return (
    <div className="bg-paper px-4 py-5">
      <p className="font-mono text-[11px] tracking-[0.14em] text-ink/75 uppercase">{label}</p>
      <p className="mt-2 font-serif text-4xl tabular-nums">{value}</p>
    </div>
  )
}

function Fact({ label, value }) {
  const text = value === null || value === undefined ? "null" : String(value)
  return (
    <div className="border-t border-line pt-2">
      <p className="font-mono text-[11px] tracking-[0.14em] text-ink/75 uppercase">{label}</p>
      <p className="mt-2 font-mono text-xs break-words">{text}</p>
    </div>
  )
}

export { Overview }
