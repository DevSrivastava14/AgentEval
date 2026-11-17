function DataTable({ label, minWidth = "44rem", className = "", children }) {
  return (
    <div className={`max-w-full overflow-x-auto border-t border-line ${className}`} tabIndex={0} role="region" aria-label={label}>
      <table className="w-full border-collapse text-left" style={{ minWidth }}>
        {children}
      </table>
    </div>
  )
}

function DataTableHead({ children }) {
  return (
    <thead>
      <tr className="font-mono text-xs tracking-[0.08em] text-ink/75 uppercase">
        {children}
      </tr>
    </thead>
  )
}

function DataTableColumn({ align = "left", flush = false, children }) {
  const alignClass = align === "right" ? "text-right" : "text-left"
  const pad = flush ? "py-3" : "py-3 pr-4"
  return (
    <th scope="col" className={`${pad} ${alignClass} font-medium`}>
      {children}
    </th>
  )
}

export { DataTable, DataTableColumn, DataTableHead }
