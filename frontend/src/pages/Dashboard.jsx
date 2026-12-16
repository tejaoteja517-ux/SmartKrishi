import { useEffect, useMemo, useState } from 'react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth.jsx'
import { KN_CROP, KN_PLACE, useT } from '../lib/i18n.js'
import Header from '../components/Header.jsx'
import CropImage from '../components/CropImage.jsx'
import { BarChart, HBars, LineChart } from '../components/Charts.jsx'
import { AGRI_HERO } from '../lib/cropImages.js'


function Field({ label, children }) {
  return <label className="grid min-w-0 gap-1 text-sm text-slate-600">{label}{children}</label>
}

export default function Dashboard() {
  const { lang, user } = useAuth()
  const t = useT(lang)
  const nm = (map, k) => (lang === 'kn' && map[k]) || k
  const locale = lang === 'kn' ? 'kn-IN' : 'en-IN'
  const fmt = (n) => (n == null ? '–' : Number(n).toLocaleString(lang === 'kn' ? 'kn-IN' : 'en-IN', { maximumFractionDigits: 0 }))
  const fmtDate = (value) => {
    if (lang !== 'kn' || !value) return value
    const parsed = new Date(`${value}T00:00:00`)
    return Number.isNaN(parsed.getTime()) ? value : new Intl.DateTimeFormat('kn-IN', { dateStyle: 'medium' }).format(parsed)
  }

  const [opts, setOpts] = useState(null)
  const [err, setErr] = useState('')
  const [f, setF] = useState({ district: user?.role === 'farmer' ? user.district || '' : '', market: '', crop: '', end: '', days: 7 })
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.dashboard.options().then((o) => {
      setOpts(o)
      // start with the crop that has the most recent data
      const crop = o.crops.find((c) => o.crop_dates[c].max === o.latest_date) || o.crops[0] || ''
      setF((p) => ({ ...p, crop }))
    }).catch((e) => setErr(e.message))
  }, [])

  const markets = useMemo(() => {
    if (!opts) return []
    const ds = f.district ? opts.districts.filter((d) => d.name === f.district) : opts.districts
    return ds.flatMap((d) => d.markets).filter((m) => !f.crop || m.crops.includes(f.crop))
  }, [opts, f.district, f.crop])

  const crops = useMemo(() => {
    if (!opts) return []
    const ds = f.district ? opts.districts.filter((d) => d.name === f.district) : opts.districts
    const ms = ds.flatMap((d) => d.markets).filter((m) => !f.market || m.name === f.market)
    return [...new Set(ms.flatMap((m) => m.crops))].sort()
  }, [opts, f.district, f.market])

  useEffect(() => {
    if (!f.crop) return
    let active = true
    setBusy(true); setErr('')
    api.dashboard.summary({ crop: f.crop, district: f.district, market: f.market, end: f.end, days: f.days })
      .then((result) => { if (active) setData(result) })
      .catch((e) => { if (active) setErr(e.message) })
      .finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [f.crop, f.district, f.market, f.end, f.days])

  const set = (patch) => setF((p) => ({ ...p, ...patch }))
  const lt = data?.latest
  const unitLabel = lt?.unit === 'Kg'
    ? (lang === 'kn' ? '₹ ಪ್ರತಿ ಕೆಜಿ' : 'Rs per kg')
    : (lang === 'kn' ? '₹ ಪ್ರತಿ ಕ್ವಿಂಟಾಲ್' : 'Rs per quintal')
  const dateRange = opts && f.crop ? opts.crop_dates[f.crop] : null
  const dateValue = f.end || dateRange?.max || ''

  return (
    <div
      className="farmer-app-page min-h-screen"
      style={{ backgroundImage: `linear-gradient(rgba(240,253,244,.88), rgba(240,253,244,.88)), url("${AGRI_HERO}")` }}
    >
      <Header />
      <main className="mx-auto grid max-w-5xl gap-4 px-4 py-4">
        <section className="card grid grid-cols-2 gap-3 md:grid-cols-5" aria-label="Filters">
          <Field label={t.dDistrict}>
            {user?.role === 'farmer'
              ? <div className="input bg-slate-50">{nm(KN_PLACE, user.district || '')}</div>
              : <select className="input" value={f.district} onChange={(e) => set({ district: e.target.value, market: '' })}>
                  <option value="">{t.all}</option>
                  {opts?.districts.map((d) => <option key={d.name} value={d.name}>{nm(KN_PLACE, d.name)}</option>)}
                </select>}
          </Field>
          <Field label={t.dMarket}>
            <select className="input" value={f.market} onChange={(e) => set({ market: e.target.value })}>
              <option value="">{t.all}</option>
              {markets.map((m) => <option key={m.name} value={m.name}>{nm(KN_PLACE, m.name)}</option>)}
            </select>
          </Field>
          <Field label={t.dCrop}>
            <select className="input" value={f.crop} onChange={(e) => set({ crop: e.target.value, end: '' })}>
              {crops.map((c) => <option key={c} value={c}>{nm(KN_CROP, c)}</option>)}
            </select>
          </Field>
          <Field label={t.dDate}>
            <input className="input" type="date" value={dateValue} min={dateRange?.min} max={dateRange?.max}
              onChange={(e) => set({ end: e.target.value })} />
          </Field>
          <Field label={t.dDays}>
            <select className="input" value={f.days} onChange={(e) => set({ days: Number(e.target.value) })}>
              {[3, 7, 14, 30].map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
          </Field>
        </section>

        {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
        {opts && opts.crops.length === 0 && <div className="card text-slate-600">{t.dNoData}</div>}

        {data && !data.has_data && <div className="card text-slate-600">{t.dNoData}</div>}

        {data?.has_data && (
          <>
            <section className={`grid grid-cols-2 gap-3 md:grid-cols-4 ${busy ? 'opacity-60' : ''}`} aria-label="Summary">
              <div className="card md:col-span-1">
                <CropImage crop={f.crop} alt={nm(KN_CROP, f.crop)} className="mb-3 h-28 w-full rounded-lg" />
                <div className="text-sm text-slate-500">{t.dModal} · {fmtDate(lt.date)}</div>
                <div className="text-3xl font-bold tabular-nums text-krishi-900">₹{fmt(lt.modal)}</div>
                <div className="text-xs text-slate-500">{unitLabel}</div>
                {lt.change != null && (
                  <div className={`mt-1 text-sm font-medium ${lt.change > 0 ? 'text-krishi-600' : lt.change < 0 ? 'text-red-700' : 'text-slate-500'}`}>
                    {lt.change > 0 ? '▲' : lt.change < 0 ? '▼' : '='} ₹{fmt(Math.abs(lt.change))} ({lt.change_pct > 0 ? '+' : ''}{lt.change_pct}%) {t.dChange}
                  </div>
                )}
                {lt.days_old > 0 && <div className="mt-1 text-xs text-amber-700">{lt.days_old} {t.dDaysOld}</div>}
              </div>
              <div className="card"><div className="text-sm text-slate-500">{t.dMin}</div><div className="text-2xl font-semibold tabular-nums">₹{fmt(lt.min)}</div></div>
              <div className="card"><div className="text-sm text-slate-500">{t.dMax}</div><div className="text-2xl font-semibold tabular-nums">₹{fmt(lt.max)}</div></div>
              <div className="card"><div className="text-sm text-slate-500">{t.dArrival}</div><div className="text-2xl font-semibold tabular-nums">{fmt(lt.arrival)}</div></div>
            </section>

            <section className="card" aria-label={t.dTrend}>
              <h2 className="mb-2 font-semibold">{t.dTrend} <span className="font-normal text-slate-500">· {nm(KN_CROP, f.crop)} · {unitLabel} · {fmtDate(data.start_date)} → {fmtDate(data.end_date)}</span></h2>
              <LineChart series={data.series} label={t.dTrend} locale={locale} />
              <p className="mt-1 text-xs text-slate-500"><span className="font-medium text-krishi-700">━</span> {t.dModal} &nbsp;<span className="inline-block h-2 w-4 bg-krishi-600/20 align-middle" /> {t.dMin}–{t.dMax}</p>
            </section>

            <div className="grid gap-4 md:grid-cols-2">
              {data.series.some((s) => s.arrival != null) && (
                <section className="card"><h2 className="mb-2 font-semibold">{t.dArrivals}</h2><BarChart series={data.series} label={t.dArrivals} locale={locale} /></section>
              )}
              {data.markets.length > 1 && (
                <section className="card"><h2 className="mb-3 font-semibold">{t.dCompare}</h2>
                  <HBars rows={data.markets.slice(0, 8).map((m) => ({ ...m, market: nm(KN_PLACE, m.market) }))} locale={locale} />
                </section>
              )}
            </div>

            <section className="card overflow-x-auto" aria-label={t.dTable}>
              <h2 className="mb-2 font-semibold">{t.dTable}</h2>
              <table className="w-full text-left text-sm tabular-nums">
                <thead className="text-slate-500"><tr><th className="py-1">{t.dDate}</th><th>{t.dMarket}</th><th>{t.variety}</th><th>{t.dMin}</th><th>{t.dModal}</th><th>{t.dMax}</th></tr></thead>
                <tbody>
                  {data.table.slice(0, 60).map((r, i) => (
                    <tr key={i} className="border-t border-krishi-100">
                      <td className="py-1.5">{fmtDate(r.date)}</td><td>{nm(KN_PLACE, r.market)}</td><td>{r.variety}</td><td>{fmt(r.min)}</td><td className="font-medium">{fmt(r.modal)}</td><td>{fmt(r.max)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </>
        )}

      </main>
    </div>
  )
}
