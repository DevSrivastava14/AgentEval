import { Link } from "react-router-dom"
import { getRun, listRuns } from "@/api/client"
import { useApi } from "@/api/useApi"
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
    <div className="overflow-x-auto border-t border-line" tabIndex={0} aria-label="Run history">
      <table className="w-full min-w-[64rem] border-collapse text-left">
        <thead>
          <tr className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">
            <th scope="col" className="py-3 pr-4 font-medium">Created</th>
            <th scope="col" className="py-3 pr-4 font-medium">Status</th>
            <th scope="col" className="py-3 pr-4 font-medium">Dataset</th>
            <th scope="col" className="py-3 pr-4 font-medium">Agent</th>
            <th scope="col" className="py-3 pr-4 font-medium">Judge</th>
            <th scope="col" className="py-3 pr-4 font-medium">Duration</th>
            <th scope="col" className="py-3 font-medium">Run</th>
          </tr>
        </thead>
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
              <td className="py-3 pr-4 font-mono text-xs">
                {row.total_seconds === null ? "null" : `${row.total_seconds} s`}
              </td>
              <td className="py-3 font-mono text-xs">
                <Link to={`/runs/${encodeURIComponent(row.run_id)}`} className="text-cobalt break-all">{row.run_id}</Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export { RunRegister }
