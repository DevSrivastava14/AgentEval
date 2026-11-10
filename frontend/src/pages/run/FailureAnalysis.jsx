import { Link, useOutletContext } from "react-router-dom"
import { EmptyNote } from "@/components/ui/Notice"
import { SectionTitle } from "@/components/ui/Record"
import { FAILURE_GROUPS, failureFindings } from "@/domain/readings"

function FailureAnalysis() {
  const { run } = useOutletContext()
  const findings = failureFindings(run)
  return (
    <div>
      <SectionTitle
        kicker="Failures"
        title="What the record supports"
        text="Each note quotes a stored status, error, outcome, or metric field. The page does not choose a root cause beyond that field."
      />
      {findings.length === 0 ? (
        <EmptyNote>
          This run has no stored failure, tool-evidence fault, metric error, unsuccessful score, or unfinished case.
        </EmptyNote>
      ) : (
        <div className="space-y-10">
          {FAILURE_GROUPS.map(([group, title]) => {
            const items = findings.filter((item) => item.group === group)
            if (items.length === 0) return null
            return (
              <section key={group}>
                <h3 className="font-serif text-2xl">{title}</h3>
                <ol className="mt-3">
                  {items.map((item, index) => (
                    <li key={`${item.source}-${item.case_ordinal}-${index}`} className="border-t border-line py-4">
                      <p className="font-mono text-[11px] tracking-[0.14em] text-ink/55 uppercase">
                        {item.case_ordinal === null || item.case_ordinal === undefined ? "Run" : `Case ${item.case_ordinal}`}
                        {" · "}
                        {item.source}
                      </p>
                      <h4 className="mt-2 font-serif text-xl">{item.title}</h4>
                      <p className="mt-2 max-w-3xl text-sm leading-relaxed">{item.detail}</p>
                      {Object.hasOwn(item, "score") ? (
                        <p className="mt-2 font-mono text-xs">score {item.score === null ? "null" : item.score}</p>
                      ) : null}
                      {typeof item.case_ordinal === "number" ? (
                        <Link
                          to={`/runs/${encodeURIComponent(run.run_id)}/cases/${item.case_ordinal}`}
                          className="mt-3 inline-block font-mono text-[11px] tracking-[0.14em] text-cobalt uppercase"
                        >
                          Open case
                        </Link>
                      ) : null}
                    </li>
                  ))}
                </ol>
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}

export { FailureAnalysis }
