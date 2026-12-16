import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth.jsx'
import { KN_PLACE, useT } from '../lib/i18n.js'
import { LangToggle } from '../components/Header.jsx'
import { FARMER_RURAL } from '../lib/cropImages.js'

const FARMER_DISTRICTS = [
  'Ballari', 'Belagavi', 'Bengaluru Urban', 'Chikkamagaluru', 'Chitradurga',
  'Dakshina Kannada', 'Davangere', 'Dharwad', 'Hassan', 'Haveri', 'Kalaburagi',
  'Kolar', 'Mandya', 'Mysuru', 'Raichur', 'Shivamogga', 'Tumakuru', 'Vijayapura',
]

export default function Login() {
  const { user, lang, farmerAccess } = useAuth()
  const t = useT(lang)
  const nav = useNavigate()
  const [form, setForm] = useState({ full_name: '', district: '', phone: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/" replace />
  const set = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }))

  async function submit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      await farmerAccess({ ...form, preferred_language: lang })
      nav('/', { replace: true })
    } catch (ex) {
      setError(ex.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main
      className="farmer-auth-page grid min-h-screen content-center px-4 py-8"
      style={{ backgroundImage: `linear-gradient(90deg, rgba(5,46,22,.82), rgba(5,46,22,.46)), url("${FARMER_RURAL}")` }}
    >
      <div className="mx-auto grid w-full max-w-md gap-4">
        <div className="flex justify-end"><LangToggle /></div>
        <div className="text-center text-white">
          <div className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-2xl bg-white/20 text-3xl" aria-hidden>🌾</div>
          <h1 className="text-2xl font-bold">{t.appName}</h1>
          <p className="mt-1 text-white/90">{t.tagline}</p>
        </div>
        <form onSubmit={submit} className="card grid gap-3">
          <label className="grid gap-1 text-sm">{t.name}
            <input className="input" required minLength={2} maxLength={100} autoComplete="name" value={form.full_name} onChange={set('full_name')} />
          </label>
          <label className="grid gap-1 text-sm">{t.district}
            <select className="input" required value={form.district} onChange={set('district')}>
              <option value="">{t.selectDistrict}</option>
              {FARMER_DISTRICTS.map((district) => (
                <option key={district} value={district}>{lang === 'kn' ? KN_PLACE[district] : district}</option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-sm">{t.phone}
            <input className="input" type="tel" inputMode="tel" autoComplete="tel" required
              maxLength={14} placeholder="9876543210" value={form.phone} onChange={set('phone')} />
          </label>
          <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">{t.demoWarning}</p>
          {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <button className="btn btn-primary" disabled={busy}>{busy ? t.pleaseWait : t.continue}</button>
          <a href="/admin/login" className="text-center text-sm text-slate-500 underline">Administrator login</a>
        </form>
      </div>
    </main>
  )
}
