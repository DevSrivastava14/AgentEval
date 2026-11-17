import { Link, useOutletContext } from "react-router-dom"
import { EmptyNote } from "@/components/ui/Notice"
import { SectionTitle } from "@/components/ui/Record"
import { FAILURE_GROUPS, failureFindings } from "@/domain/readings"

const FAILURE_RULES = {
  agent: "border-l-vermilion",
  judge: "border-l-vermilion",
  tool_error: "border-l-vermilion",
  business_rejection: "border-l-vermilion",
  metric_error: "border-l-vermilion",
  scored_fail: "border-l-vermilion",
  persist: "border-l-vermilion",
  missing_evidence: "border-l-ink/30",
  not_run: "border-l-ink/30",
  incomplete: "border-l-cobalt",
  stage1_capture: "border-l-cobalt",
}

function FailureAnalysis() {
  const { run } = useOutletContext()
  const findings = failureFindings(run)
  return (
    <div className="min-w-0">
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
        <div className="grid min-w-0 gap-12">
          {FAILURE_GROUPS.map(([group, title]) => {
            const items = findings.filter((item) => item.group === group)
            if (items.length === 0) return null
            return (
              <section key={group} className="min-w-0">
                <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
                  <h3 className="font-serif text-2xl leading-tight font-medium">{title}</h3>
                  <p className="font-mono text-xs tabular-nums text-ink/75">{items.length}</p>
                </div>
                <ol className="mt-4">
                  {items.map((item, index) => (
                    <li
                      key={`${item.source}-${item.case_ordinal}-${index}`}
                      className={`min-w-0 border-t border-t-line border-l-2 py-4 pl-4 ${FAILURE_RULES[group] || "border-l-line"}`}
                    >
                      <p className="max-w-2xl font-mono text-[11px] leading-relaxed tracking-[0.14em] text-ink/75 uppercase">
                        {item.case_ordinal === null || item.case_ordinal === undefined ? "Run" : `Case ${item.case_ordinal}`}
                        {" · "}
                        <span className="break-all">{item.source}</span>
                      </p>
                      <h4 className="mt-2 font-serif text-xl leading-tight font-medium">{item.title}</h4>
                      <p className="mt-2 max-w-2xl text-sm leading-relaxed break-words">{item.detail}</p>
                      {Object.hasOwn(item, "score") ? (
                        <p className="mt-2 font-mono text-xs tabular-nums">score {item.score === null ? "null" : item.score}</p>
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
