import { NavLink } from "react-router-dom"

function RunNav({ runId }) {
  const base = `/runs/${encodeURIComponent(runId)}`
  const items = [
    { to: base, label: "Summary", end: true },
    { to: `${base}/metrics`, label: "Metrics", end: false },
    { to: `${base}/cases`, label: "Cases", end: false },
    { to: `${base}/traces`, label: "Traces", end: false },
    { to: `${base}/failures`, label: "Failures", end: false },
  ]
  return (
    <nav aria-label="Run sections" className="mt-6 flex flex-wrap gap-x-5 gap-y-3 border-t border-line pt-4 font-mono text-[11px] tracking-[0.16em] uppercase">
      {items.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) =>
            isActive ? "border-b border-vermilion pb-1 text-ink" : "border-b border-transparent pb-1 text-ink/60 hover:text-ink"
          }
        >
          {item.label}
        </NavLink>
      ))}
    </nav>
  )
}

export { RunNav }
