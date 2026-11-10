function Stored({ value }) {
  if (value === null || value === undefined) {
    return <span className="font-mono text-xs text-ink/50">null</span>
  }
  if (typeof value === "boolean") {
    return <span className="font-mono text-xs">{value ? "true" : "false"}</span>
  }
  if (typeof value === "number") {
    return <span className="font-mono text-xs">{Number.isFinite(value) ? String(value) : "null"}</span>
  }
  if (typeof value === "string") {
    return <span className="break-words whitespace-pre-wrap">{value}</span>
  }
  return (
    <pre className="max-h-80 overflow-auto border border-line bg-paper-deep px-3 py-3 font-mono text-xs leading-relaxed break-all whitespace-pre-wrap">
      {JSON.stringify(value, null, 2)}
    </pre>
  )
}

function FieldList({ items }) {
  return (
    <dl>
      {items.map((item) => (
        <div key={item.label} className="grid gap-1 border-t border-line py-3 sm:grid-cols-[13rem_1fr] sm:gap-6">
          <dt className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">{item.label}</dt>
          <dd className="min-w-0 text-sm leading-relaxed">{item.value}</dd>
        </div>
      ))}
    </dl>
  )
}

function SectionTitle({ kicker, title, text }) {
  return (
    <header className="mb-4">
      {kicker ? <p className="font-mono text-[11px] tracking-[0.18em] text-sage uppercase">{kicker}</p> : null}
      <h3 className="mt-2 font-serif text-3xl font-medium">{title}</h3>
      {text ? <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink/80">{text}</p> : null}
    </header>
  )
}

export { FieldList, SectionTitle, Stored }
