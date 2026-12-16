import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth.jsx'
import { useT } from '../lib/i18n.js'
import { LangToggle } from '../components/Header.jsx'
import { FARMER_RURAL } from '../lib/cropImages.js'

export default function Login() {
  const { user, lang, login, register } = useAuth()
  const t = useT(lang)
  const nav = useNavigate()
  const [mode, setMode] = useState('login')
  const [f, setF] = useState({ email: '', password: '', full_name: '', district: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/" replace />
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  async function submit(e) {
    e.preventDefault()
    setErr(''); setBusy(true)
    try {
      if (mode === 'login') await login(f.email, f.password)
      else await register({ ...f, preferred_language: lang })
      nav('/')
    } catch (ex) { setErr(ex.message) } finally { setBusy(false) }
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
        {mode === 'register' && (
          <>
            <label className="grid gap-1 text-sm">{t.name}<input className="input" required value={f.full_name} onChange={set('full_name')} /></label>
            <label className="grid gap-1 text-sm">{t.district}<input className="input" value={f.district} onChange={set('district')} /></label>
          </>
        )}
        <label className="grid gap-1 text-sm">{t.email}<input className="input" type="email" required autoComplete="email" value={f.email} onChange={set('email')} /></label>
        <label className="grid gap-1 text-sm">{t.password}<input className="input" type="password" required minLength={6} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={f.password} onChange={set('password')} /></label>
        {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
        <button className="btn btn-primary" disabled={busy}>{mode === 'login' ? t.login : t.register}</button>
        <button type="button" className="text-sm text-krishi-700 underline" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setErr('') }}>
          {mode === 'login' ? `${t.noAccount} ${t.register}` : `${t.haveAccount} ${t.login}`}
        </button>
        {mode === 'login' && <a href="/admin/login" className="text-center text-sm text-slate-500 underline">Administrator login</a>}
        </form>
      </div>
    </main>
  )
}
