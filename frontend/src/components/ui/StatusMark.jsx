const tones = {
  completed: "text-sage",
  partial: "text-cobalt",
  failed: "text-vermilion",
  not_run: "text-ink/75",
  agent_failed: "text-vermilion",
  agent_completed: "text-cobalt",
  judge_failed: "text-vermilion",
}

function StatusMark({ status }) {
  return (
    <span className={`font-mono text-xs tracking-[0.08em] uppercase ${tones[status] || "text-ink"}`}>
      {status}
    </span>
  )
}

export { StatusMark }
