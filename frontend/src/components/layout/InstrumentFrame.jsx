import { NavLink } from "react-router-dom"
import { PRIMARY_NAV } from "@/navigation"

function InstrumentFrame({ children }) {
  return (
    <div className="min-h-screen">
      <header className="border-b border-line bg-gradient-to-b from-paper/80 to-paper-deep/90">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-7 sm:px-8 lg:flex-row lg:items-end lg:justify-between">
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
      <main className="mx-auto max-w-6xl px-5 py-10 sm:px-8">{children}</main>
      <footer className="border-t border-line">
        <p className="mx-auto max-w-6xl px-5 py-4 font-mono text-[11px] tracking-[0.08em] text-ink/70 sm:px-8">
          AgentEval · Making agent reliability measurable.
        </p>
      </footer>
    </div>
  )
}

export { InstrumentFrame }
