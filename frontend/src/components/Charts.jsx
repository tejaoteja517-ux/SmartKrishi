// Small dependency-free SVG charts. Gaps (days without data) break the line instead of being interpolated.

const W = 640, H = 220, M = { l: 52, r: 12, t: 12, b: 28 }

function scale(vals, pad = 0.08) {
  const lo = Math.min(...vals), hi = Math.max(...vals)
  const span = hi - lo || Math.max(1, hi * 0.1)
  return [lo - span * pad, hi + span * pad]
}
const fmt = (n, locale) => (n == null ? '–' : Number(n).toLocaleString(locale, { maximumFractionDigits: 0 }))
const short = (d, locale) => {
  const numbers = new Intl.NumberFormat(locale, { useGrouping: false })
  return `${numbers.format(Number(d.slice(8)))}/${numbers.format(Number(d.slice(5, 7)))}`
}

export function LineChart({ series, label, locale = 'en-IN' }) {
  const pts = series.filter((s) => s.modal != null)
  if (pts.length === 0) return null
  const all = series.flatMap((s) => [s.min, s.max, s.modal]).filter((v) => v != null)
  const [lo, hi] = scale(all)
  const x = (i) => M.l + (series.length === 1 ? (W - M.l - M.r) / 2 : (i * (W - M.l - M.r)) / (series.length - 1))
  const y = (v) => M.t + (1 - (v - lo) / (hi - lo)) * (H - M.t - M.b)
  const ticks = [0, 1, 2, 3].map((k) => lo + ((hi - lo) * k) / 3)

  // contiguous runs of days that have data
  const runs = []
  series.forEach((s, i) => {
    if (s.modal == null) return
    const last = runs[runs.length - 1]
    if (last && last[last.length - 1].i === i - 1) last.push({ ...s, i })
    else runs.push([{ ...s, i }])
  })
  const line = (run, key) => run.map((p, j) => `${j ? 'L' : 'M'}${x(p.i).toFixed(1)},${y(p[key]).toFixed(1)}`).join(' ')
  const band = (run) => run.filter((p) => p.min != null && p.max != null).length === run.length && run.length > 1
    ? `${line(run, 'max')} ${[...run].reverse().map((p) => `L${x(p.i).toFixed(1)},${y(p.min).toFixed(1)}`).join(' ')} Z` : null
  const lastPt = pts[pts.length - 1], lastI = series.findIndex((s) => s.date === lastPt.date)

  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} className="w-full">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} stroke="#d9e3da" strokeWidth="1" />
          <text x={M.l - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#5d6e63">{fmt(t, locale)}</text>
        </g>
      ))}
      {runs.map((r, i) => band(r) && <path key={'b' + i} d={band(r)} fill="#1f7a4a" fillOpacity="0.12" />)}
      {runs.map((r, i) => (r.length === 1
        ? <circle key={'d' + i} cx={x(r[0].i)} cy={y(r[0].modal)} r="3.5" fill="#1f7a4a" />
        : <path key={'l' + i} d={line(r, 'modal')} fill="none" stroke="#1f7a4a" strokeWidth="2.5" strokeLinejoin="round" />))}
      {series.map((s, i) => s.modal != null && <circle key={s.date} cx={x(i)} cy={y(s.modal)} r="3" fill="#1f7a4a"><title>{`${s.date}: ${fmt(s.modal, locale)}`}</title></circle>)}
      <circle cx={x(lastI)} cy={y(lastPt.modal)} r="5.5" fill="#1f7a4a" stroke="#fff" strokeWidth="2" />
      {series.map((s, i) => (i % Math.ceil(series.length / 8) === 0 || i === series.length - 1) && (
        <text key={s.date} x={x(i)} y={H - 8} textAnchor="middle" fontSize="11" fill="#5d6e63">{short(s.date, locale)}</text>
      ))}
    </svg>
  )
}

export function BarChart({ series, label, locale = 'en-IN' }) {
  const vals = series.map((s) => s.arrival).filter((v) => v != null)
  if (vals.length === 0) return null
  const hi = Math.max(...vals) * 1.1
  const bw = (W - M.l - M.r) / series.length
  const y = (v) => M.t + (1 - v / hi) * (H - M.t - M.b)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} className="w-full">
      {[0, 1, 2].map((k) => (hi * k) / 2).map((t) => (
        <g key={t}>
          <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} stroke="#d9e3da" />
          <text x={M.l - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#5d6e63">{fmt(t, locale)}</text>
        </g>
      ))}
      {series.map((s, i) => s.arrival != null && (
        <rect key={s.date} x={M.l + i * bw + bw * 0.18} width={bw * 0.64} y={y(s.arrival)} height={H - M.b - y(s.arrival)} rx="2" fill="#2f8f5b">
          <title>{`${s.date}: ${fmt(s.arrival, locale)}`}</title>
        </rect>
      ))}
      {series.map((s, i) => (i % Math.ceil(series.length / 8) === 0 || i === series.length - 1) && (
        <text key={s.date} x={M.l + i * bw + bw / 2} y={H - 8} textAnchor="middle" fontSize="11" fill="#5d6e63">{short(s.date, locale)}</text>
      ))}
    </svg>
  )
}

export function HBars({ rows, valueKey = 'modal', labelKey = 'market', locale = 'en-IN' }) {
  const hi = Math.max(...rows.map((r) => r[valueKey]), 1)
  return (
    <ul className="grid gap-2">
      {rows.map((r) => (
        <li key={r[labelKey]} className="grid grid-cols-[minmax(0,8rem)_1fr_auto] items-center gap-3 text-sm">
          <span className="truncate" title={r[labelKey]}>{r[labelKey]}</span>
          <span className="h-3 rounded bg-krishi-100"><span className="block h-3 rounded bg-krishi-600" style={{ width: `${(r[valueKey] / hi) * 100}%` }} /></span>
          <span className="tabular-nums">{fmt(r[valueKey], locale)}</span>
        </li>
      ))}
    </ul>
  )
}
