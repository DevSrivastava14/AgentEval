import { Link } from "react-router-dom"
import { StatusMark } from "@/components/ui/StatusMark"

function CaseIndex({ runId, cases, base, active }) {
  return (
    <ol className="border-t border-line">
      {cases.map((item) => {
        const current = String(item.ordinal) === active
        return (
          <li key={item.ordinal} className="border-b border-line">
            <Link
              to={`/runs/${encodeURIComponent(runId)}/${base}/${item.ordinal}`}
              className={`grid grid-cols-[2.5rem_1fr] gap-3 py-3 ${current ? "border-l-2 border-vermilion pl-3" : "border-l-2 border-transparent pl-3"}`}
            >
              <span className="font-mono text-xs">{item.ordinal}</span>
              <span>
                <StatusMark status={item.case_status} />
                <span className="mt-1 block truncate font-mono text-[11px] text-ink/55">
                  {item.record_id === null || item.record_id === undefined ? "record id null" : item.record_id}
                </span>
              </span>
            </Link>
          </li>
        )
      })}
    </ol>
  )
}

export { CaseIndex }
