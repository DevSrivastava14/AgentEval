const tones = {
  completed: "text-sage",
  partial: "text-cobalt",
  failed: "text-vermilion",
  not_run: "text-ink/55",
  agent_failed: "text-vermilion",
  agent_completed: "text-cobalt",
  judge_failed: "text-vermilion",
}

function StatusMark({ status }) {
  return (
    <span className={`font-mono text-[11px] tracking-[0.14em] uppercase ${tones[status] || "text-ink"}`}>
      {status}
    </span>
  )
}

export { StatusMark }
