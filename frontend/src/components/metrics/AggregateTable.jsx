import { DataTable, DataTableColumn, DataTableHead } from "@/components/ui/DataTable"
import { storedMean } from "@/domain/readings"

function scoreText(score) {
  return typeof score === "number" && Number.isFinite(score) ? String(score) : "missing"
}

const numericCell = "py-3 pr-4 text-right font-mono text-xs tabular-nums"

function AggregateTable({ rows, empty, title = "Aggregate" }) {
  if (!rows || rows.length === 0) {
    return <p className="border-l-2 border-line pl-4 text-sm leading-relaxed">{empty}</p>
  }
  return (
    <div>
      <p className="mb-3 max-w-3xl text-sm leading-relaxed text-ink/80">
        Each scores list includes only cases that have this verdict, in case order. A null entry is a missing score. Cases without a verdict are counted under not scored and are left out of the list.
      </p>
      <DataTable label={`${title} scores`}>
        <DataTableHead>
          <DataTableColumn>Metric</DataTableColumn>
          <DataTableColumn align="right">Threshold</DataTableColumn>
          <DataTableColumn align="right">Passes</DataTableColumn>
          <DataTableColumn align="right">Fails</DataTableColumn>
          <DataTableColumn align="right">Errors</DataTableColumn>
          <DataTableColumn align="right">Not scored</DataTableColumn>
          <DataTableColumn align="right">Derived mean</DataTableColumn>
          <DataTableColumn align="left" flush>Scores</DataTableColumn>
        </DataTableHead>
        <tbody>
          {rows.map((row) => {
            if (row.stored === false) {
              return (
                <tr key={row.name} className="border-t border-line align-top">
                  <td className="py-3 pr-4 text-sm font-medium">{row.name}</td>
                  <td className="py-3 text-left font-mono text-xs text-ink/75" colSpan={7}>not stored</td>
                </tr>
              )
            }
            const mean = storedMean(row)
            return (
              <tr key={row.name} className="border-t border-line align-top">
                <td className="py-3 pr-4 text-sm font-medium">{row.name}</td>
                <td className={numericCell}>{row.threshold}</td>
                <td className={numericCell}>{row.passes}</td>
                <td className={numericCell}>{row.fails}</td>
                <td className={numericCell}>{row.errors}</td>
                <td className={numericCell}>{row.not_scored}</td>
                <td className="py-3 pr-4 text-right font-mono text-sm font-medium tabular-nums">{mean === null ? "not stored" : mean}</td>
                <td className="py-3 text-left font-mono text-xs tabular-nums">{row.scores.map(scoreText).join(", ")}</td>
              </tr>
            )
          })}
        </tbody>
      </DataTable>
    </div>
  )
}

export { AggregateTable }
