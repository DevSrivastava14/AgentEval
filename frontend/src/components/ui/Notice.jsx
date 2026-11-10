function LoadingNote({ children = "Reading the store" }) {
  return (
    <p className="font-mono text-[11px] tracking-[0.14em] uppercase" role="status">
      {children}
    </p>
  )
}

function ErrorNote({ children }) {
  return (
    <p className="max-w-xl border-l-2 border-vermilion pl-4 text-sm leading-relaxed break-words" role="alert">
      {children}
    </p>
  )
}

function EmptyNote({ children }) {
  return <p className="max-w-xl border-l-2 border-line pl-4 text-sm leading-relaxed">{children}</p>
}

export { EmptyNote, ErrorNote, LoadingNote }
