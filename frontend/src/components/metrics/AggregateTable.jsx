import { storedMean } from "@/domain/readings"

function scoreText(score) {
  return typeof score === "number" && Number.isFinite(score) ? String(score) : "missing"
}

function AggregateTable({ rows, empty, title = "Aggregate" }) {
  if (!rows || rows.length === 0) {
    return <p className="border-l-2 border-line pl-4 text-sm leading-relaxed">{empty}</p>
  }
  return (
    <div>
      <p className="mb-3 max-w-3xl text-sm leading-relaxed text-ink/70">
        Each scores list includes only cases that have this verdict, in case order. A null entry is a missing score. Cases without a verdict are counted under not scored and are left out of the list.
      </p>
      <div className="overflow-x-auto border-t border-line" tabIndex={0} aria-label={`${title} scores`}>
      <table className="w-full min-w-[44rem] border-collapse text-left">
        <thead>
          <tr className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">
            <th scope="col" className="py-3 pr-4 font-medium">Metric</th>
            <th scope="col" className="py-3 pr-4 font-medium">Threshold</th>
            <th scope="col" className="py-3 pr-4 font-medium">Passes</th>
            <th scope="col" className="py-3 pr-4 font-medium">Fails</th>
            <th scope="col" className="py-3 pr-4 font-medium">Errors</th>
            <th scope="col" className="py-3 pr-4 font-medium">Not scored</th>
            <th scope="col" className="py-3 pr-4 font-medium">Derived mean</th>
            <th scope="col" className="py-3 font-medium">Scores</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const mean = storedMean(row)
            return (
              <tr key={row.name} className="border-t border-line align-top">
                <td className="py-3 pr-4 text-sm">{row.name}</td>
                <td className="py-3 pr-4 font-mono text-xs">{row.threshold}</td>
                <td className="py-3 pr-4 font-mono text-xs">{row.passes}</td>
                <td className="py-3 pr-4 font-mono text-xs">{row.fails}</td>
                <td className="py-3 pr-4 font-mono text-xs">{row.errors}</td>
                <td className="py-3 pr-4 font-mono text-xs">{row.not_scored}</td>
                <td className="py-3 pr-4 font-mono text-xs">{mean === null ? "not stored" : mean}</td>
                <td className="py-3 font-mono text-xs">{row.scores.map(scoreText).join(", ")}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      </div>
    </div>
  )
}

export { AggregateTable }
