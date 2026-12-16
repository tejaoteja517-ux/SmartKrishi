import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth.jsx'
import { useT } from '../lib/i18n.js'
import { AGRI_MARKET } from '../lib/cropImages.js'

export default function AdminLogin() {
  const { user, lang, login, adminRegister, logout } = useAuth()
  const t = useT(lang)
  const nav = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [district, setDistrict] = useState('')
  const [registrationSecret, setRegistrationSecret] = useState('')
  const [mode, setMode] = useState('login')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user?.role === 'admin') return <Navigate to="/admin" replace />

  async function submit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const profile = mode === 'login'
        ? await login(email, password)
        : await adminRegister({
            email,
            password,
            full_name: fullName,
            district,
            preferred_language: lang,
            registration_secret: registrationSecret,
          })
      if (profile.role !== 'admin') {
        logout()
        setError('This account is not an administrator.')
        return
      }
      nav('/admin', { replace: true })
    } catch (ex) {
      setError(ex.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main
      className="admin-auth-page min-h-screen px-4 py-8"
      style={{ backgroundImage: `linear-gradient(90deg, rgba(5,46,22,.93), rgba(5,46,22,.62)), url("${AGRI_MARKET}")` }}
    >
      <div className="mx-auto grid min-h-[calc(100vh-4rem)] max-w-md content-center gap-4">
        <div className="text-center text-white">
          <div className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-2xl bg-white/15 text-3xl" aria-hidden>🌾</div>
          <h1 className="text-2xl font-bold">Smart Krishi Access</h1>
          <p className="mt-1 text-krishi-100">Administrator login</p>
        </div>
        <form onSubmit={submit} className="card grid gap-3">
          <h2 className="text-lg font-semibold text-krishi-900">
            {mode === 'login' ? 'Admin dashboard access' : 'Register an administrator'}
          </h2>
          <p className="text-sm text-slate-600">
            {mode === 'login'
              ? 'Use an account assigned the administrator role. Farmer accounts cannot access admin operations.'
              : 'Use the administrator registration code provided by the system owner.'}
          </p>
          <label className="grid gap-1 text-sm">
            {t.email}
            <input
              className="input"
              type="email"
              required
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          {mode === 'register' && (
            <>
              <label className="grid gap-1 text-sm">
                Full name
                <input className="input" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
              </label>
              <label className="grid gap-1 text-sm">
                District
                <input className="input" value={district} onChange={(e) => setDistrict(e.target.value)} />
              </label>
              <label className="grid gap-1 text-sm">
                Administrator registration code
                <input
                  className="input"
                  type="password"
                  required
                  autoComplete="off"
                  value={registrationSecret}
                  onChange={(e) => setRegistrationSecret(e.target.value)}
                />
              </label>
            </>
          )}
          <label className="grid gap-1 text-sm">
            {t.password}
            <input
              className="input"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <button className="btn btn-primary" disabled={busy}>
            {busy ? 'Please wait…' : mode === 'login' ? 'Login as administrator' : 'Register administrator'}
          </button>
          <button
            type="button"
            className="text-center text-sm text-krishi-700 underline"
            onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}
          >
            {mode === 'login' ? 'Register as administrator' : 'Already registered? Admin login'}
          </button>
          <a href="/login" className="text-center text-sm text-krishi-700 underline">Farmer login</a>
        </form>
      </div>
    </main>
  )
}
