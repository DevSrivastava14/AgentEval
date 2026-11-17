import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { palette } from "@/design/tokens"

const fills = {
  scored_pass: palette.sage,
  scored_fail: palette.vermilion,
  scored: palette.cobalt,
  metric_error: palette.vermilion,
}

const monoTick = { fill: palette.ink, fontSize: 12, fontFamily: "var(--font-mono)" }
const nameTick = { fill: palette.ink, fontSize: 12, fontFamily: "var(--font-sans)" }

function TipFrame({ children }) {
  return <div className="rounded-instrument border border-line bg-paper px-3 py-2 text-sm text-ink">{children}</div>
}

function ScoreTip({ active, payload }) {
  if (!active || !payload?.length) return null
  const point = payload[0].payload
  return (
    <TipFrame>
      <p className="font-mono text-xs tracking-[0.08em] text-ink/75 uppercase">Case {point.ordinal}</p>
      <p className="mt-1 font-mono text-sm font-medium tabular-nums">{point.score === null ? "not plotted" : point.score}</p>
      <p className="mt-1 text-ink/80">{point.state}</p>
    </TipFrame>
  )
}

function MeanTip({ active, payload }) {
  if (!active || !payload?.length) return null
  const point = payload[0].payload
  return (
    <TipFrame>
      <p className="max-w-48 text-sm">{point.label}</p>
      <p className="mt-1 font-mono text-sm font-medium tabular-nums">{point.value}</p>
    </TipFrame>
  )
}

function ScoreChart({ rows, threshold, label }) {
  const numeric = rows.filter((row) => typeof row.score === "number")
  if (numeric.length < 2) return null
  return (
    <div className="mt-4">
      <div
        className="h-56 overflow-x-auto"
        role="img"
        aria-label={`${label}. Missing scores and cases with no verdict are omitted. The table lists every case.`}
        tabIndex={0}
      >
        <div className="h-full min-w-[28rem]">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 12, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid stroke={palette.line} vertical={false} />
            <XAxis dataKey="ordinal" stroke={palette.ink} tick={monoTick} />
            <YAxis stroke={palette.ink} tick={monoTick} width={48} />
            <Tooltip content={<ScoreTip />} cursor={{ fill: "rgb(32 42 53 / 0.04)" }} />
            {typeof threshold === "number" ? (
              <ReferenceLine y={threshold} stroke={palette.vermilion} strokeDasharray="3 3" />
            ) : null}
            <Bar dataKey="score" maxBarSize={28}>
              {rows.map((row) => (
                <Cell key={row.ordinal} fill={fills[row.state] || palette.ink} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
        </div>
      </div>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink/70">
        Cases of {label}. A gap is a missing score or a case with no stored verdict. It is not a zero.
        {typeof threshold === "number" ? " The vermilion line is the stored threshold." : ""}
      </p>
    </div>
  )
}

function MeanChart({ series, color }) {
  if (!series || series.length < 2) return null
  return (
    <div
      className="mt-4 h-64 overflow-x-auto"
      role="img"
      aria-label="Derived means from the stored aggregate rows. A metric without a stored mean is absent."
      tabIndex={0}
    >
      <div className="h-full min-w-[36rem]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={series} layout="vertical" margin={{ top: 8, right: 16, left: 8, bottom: 0 }}>
          <CartesianGrid stroke={palette.line} horizontal={false} />
          <XAxis type="number" stroke={palette.ink} tick={monoTick} />
          <YAxis
            type="category"
            dataKey="label"
            stroke={palette.ink}
            tick={nameTick}
            width={208}
          />
          <Tooltip content={<MeanTip />} cursor={{ fill: "rgb(32 42 53 / 0.04)" }} />
          <Bar dataKey="value" fill={color} maxBarSize={16} />
        </BarChart>
      </ResponsiveContainer>
      </div>
    </div>
  )
}

export { MeanChart, ScoreChart }
