import { Outlet, useParams } from "react-router-dom"
import { getRun } from "@/api/client"
import { useApi } from "@/api/useApi"
import { RunNav } from "@/components/run/RunNav"
import { ErrorNote, LoadingNote } from "@/components/ui/Notice"
import { StatusMark } from "@/components/ui/StatusMark"

function RunShell() {
  const { runId } = useParams()
  const state = useApi(runId, () => getRun(runId))

  if (state.phase === "loading") return <LoadingNote />
  if (state.phase === "error") {
    return (
      <section>
        <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Saved run</p>
        <h2 className="mt-3 font-serif text-4xl font-medium">This run could not be read</h2>
        <div className="mt-6">
          <ErrorNote>{state.message}</ErrorNote>
        </div>
      </section>
    )
  }

  const run = state.data
  return (
    <section>
      <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">Saved run</p>
      <div className="mt-3 flex flex-wrap items-end justify-between gap-4">
        <h2 className="font-serif text-4xl font-medium">Run record</h2>
        <StatusMark status={run.status} />
      </div>
      <p className="mt-3 font-mono text-xs break-all">{run.run_id}</p>
      <p className="mt-1 font-mono text-xs text-ink/60">{run.created_at}</p>
      <RunNav runId={run.run_id} />
      <div className="mt-10">
        <Outlet context={{ run }} />
      </div>
    </section>
  )
}

export { RunShell }
