function Stored({ value }) {
  if (value === null || value === undefined) {
    return <span className="font-mono text-xs text-ink/70">null</span>
  }
  if (typeof value === "boolean") {
    return <span className="font-mono text-xs">{value ? "true" : "false"}</span>
  }
  if (typeof value === "number") {
    return <span className="font-mono text-xs tabular-nums">{Number.isFinite(value) ? String(value) : "null"}</span>
  }
  if (typeof value === "string") {
    return <span className="break-words whitespace-pre-wrap">{value}</span>
  }
  return (
    <pre className="max-h-80 overflow-auto rounded-instrument border border-line bg-paper-deep px-3 py-3 font-mono text-xs leading-relaxed break-all whitespace-pre-wrap text-ink/80">
      {JSON.stringify(value, null, 2)}
    </pre>
  )
}

function FieldList({ items }) {
  return (
    <dl>
      {items.map((item) => (
        <div key={item.label} className="grid gap-1 border-t border-line py-3 sm:grid-cols-[12rem_minmax(0,1fr)] sm:items-baseline sm:gap-6">
          <dt className="font-mono text-xs tracking-[0.08em] text-ink/75 uppercase">{item.label}</dt>
          <dd className="min-w-0 text-sm leading-relaxed">{item.value}</dd>
        </div>
      ))}
    </dl>
  )
}

function SectionTitle({ kicker, title, text }) {
  return (
    <header className="mb-4">
      {kicker ? <p className="font-mono text-xs tracking-[0.12em] text-sage uppercase">{kicker}</p> : null}
      <h3 className="mt-2 font-serif text-2xl leading-tight font-medium">{title}</h3>
      {text ? <p className="mt-3 max-w-2xl text-sm leading-relaxed text-ink/80">{text}</p> : null}
    </header>
  )
}

export { FieldList, SectionTitle, Stored }
