import { Link } from "react-router-dom"
import { getRun, listRuns } from "@/api/client"
import { useApi } from "@/api/useApi"
import { DataTable, DataTableColumn, DataTableHead } from "@/components/ui/DataTable"
import { EmptyNote, ErrorNote, LoadingNote } from "@/components/ui/Notice"
import { StatusMark } from "@/components/ui/StatusMark"
import { historyRow, loadHistory } from "@/domain/readings"

function RunRegister() {
  const state = useApi("runs", () => loadHistory({ listRuns, getRun }))

  return (
    <section>
      <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Run register</p>
      <h2 className="mt-3 font-serif text-4xl font-medium">Saved evaluations</h2>
      <p className="mt-3 max-w-2xl text-base leading-relaxed text-ink/80">
        Each row is one validated run. A null duration was not recorded. Model names are the provider and model saved on the run.
      </p>
      <div className="mt-8">
        {state.phase === "loading" ? <LoadingNote /> : null}
        {state.phase === "error" ? <ErrorNote>{state.message}</ErrorNote> : null}
        {state.phase === "ready" && state.data.length === 0 ? (
          <EmptyNote>
            No saved runs are in the store. An interrupted evaluation is not listed here.
          </EmptyNote>
        ) : null}
        {state.phase === "ready" && state.data.length > 0 ? <HistoryTable runs={state.data} /> : null}
      </div>
    </section>
  )
}

function HistoryTable({ runs }) {
  const rows = runs.map(historyRow)
  return (
    <DataTable label="Run history" minWidth="64rem">
      <DataTableHead>
        <DataTableColumn>Created</DataTableColumn>
        <DataTableColumn>Status</DataTableColumn>
        <DataTableColumn>Dataset</DataTableColumn>
        <DataTableColumn>Agent</DataTableColumn>
        <DataTableColumn>Judge</DataTableColumn>
        <DataTableColumn align="right">Duration</DataTableColumn>
        <DataTableColumn flush>Run</DataTableColumn>
      </DataTableHead>
      <tbody>
          {rows.map((row) => (
            <tr key={row.run_id} className="border-t border-line align-top">
              <td className="py-3 pr-4 font-mono text-xs">{row.created_at}</td>
              <td className="py-3 pr-4"><StatusMark status={row.status} /></td>
              <td className="py-3 pr-4 text-sm">
                {row.dataset_id}
                <span className="mt-1 block font-mono text-[11px] text-ink/55">
                  {row.dataset_version === null ? "version null" : row.dataset_version}
                </span>
              </td>
              <td className="py-3 pr-4 text-sm">
                {row.agent_model}
                <span className="mt-1 block font-mono text-[11px] text-ink/55">{row.agent_provider}</span>
              </td>
              <td className="py-3 pr-4 text-sm">
                {row.judge_model}
                <span className="mt-1 block font-mono text-[11px] text-ink/55">{row.judge_provider}</span>
              </td>
              <td className="py-3 pr-4 text-right font-mono text-xs tabular-nums">
                {row.total_seconds === null ? "null" : `${row.total_seconds} s`}
              </td>
              <td className="py-3 font-mono text-xs">
                <Link to={`/runs/${encodeURIComponent(row.run_id)}`} className="text-cobalt break-all">{row.run_id}</Link>
              </td>
            </tr>
          ))}
      </tbody>
    </DataTable>
  )
}

export { RunRegister }
