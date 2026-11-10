import { NavLink } from "react-router-dom"

const PRIMARY_NAV = [
  { to: "/", label: "Overview", end: true },
  { to: "/runs", label: "Register", end: false },
]

function InstrumentFrame({ children }) {
  return (
    <div className="min-h-screen">
      <header className="border-b border-line bg-paper/90">
        <div className="mx-auto flex max-w-5xl flex-col gap-6 px-5 py-7 sm:px-8 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="font-mono text-[11px] tracking-[0.22em] text-cobalt">
              AgentEval
            </p>
            <h1 className="mt-2 font-serif text-4xl leading-none font-medium tracking-tight text-ink sm:text-5xl">
              Observatory
            </h1>
          </div>
          <nav aria-label="Primary" className="flex gap-6 font-mono text-[11px] tracking-[0.18em] uppercase">
            {PRIMARY_NAV.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.end}
                className={({ isActive }) =>
                  isActive
                    ? "border-b border-vermilion pb-1 text-ink"
                    : "border-b border-transparent pb-1 text-ink/70 hover:text-ink"
                }
              >
                {link.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-5 py-10 sm:px-8">{children}</main>
      <footer className="border-t border-line">
        <p className="mx-auto max-w-5xl px-5 py-4 font-mono text-[11px] tracking-[0.08em] text-ink/70 sm:px-8">
          Local read-only register · evaluation_runs · stage 1 and stage 2 stay separate
        </p>
      </footer>
    </div>
  )
}

export { InstrumentFrame }
