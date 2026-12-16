import { Link, NavLink } from 'react-router-dom'
import { useAuth } from '../lib/auth.jsx'
import { useT } from '../lib/i18n.js'

export function LangToggle() {
  const { lang, setLang } = useAuth()
  return (
    <div className="inline-flex overflow-hidden rounded-lg border border-krishi-200 bg-white text-sm" role="group" aria-label="Language">
      {[['kn', 'ಕನ್ನಡ'], ['en', 'EN']].map(([k, label]) => (
        <button key={k} onClick={() => setLang(k)} aria-pressed={lang === k}
          className={`px-3 py-1.5 ${lang === k ? 'bg-krishi-600 text-white' : 'text-krishi-700 hover:bg-krishi-50'}`}>
          {label}
        </button>
      ))}
    </div>
  )
}

export default function Header() {
  const { user, lang, logout } = useAuth()
  const t = useT(lang)
  return (
    <header className="border-b border-krishi-200 bg-white">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Link to="/" className="flex items-center gap-2 font-semibold text-krishi-900">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-krishi-600 text-white" aria-hidden>🌾</span>
          <span>{t.appName}</span>
        </Link>
        {user && (
          <nav className="order-last flex w-full gap-1 text-sm sm:order-none sm:w-auto" aria-label="Main">
            {[['/', t.navChat], ['/dashboard', t.navDash], ['/schemes', t.navSchemes]].map(([to, label]) => (
              <NavLink key={to} to={to} end={to === '/'}
                className={({ isActive }) => `rounded-lg px-3 py-1.5 ${isActive ? 'bg-krishi-100 font-medium text-krishi-900' : 'text-slate-600 hover:bg-krishi-50'}`}>{label}</NavLink>
            ))}
          </nav>
        )}
        <div className="flex items-center gap-2">
          <LangToggle />
          {user?.role === 'admin' && <Link to="/admin" className="btn btn-ghost !py-1.5 text-sm">{t.admin}</Link>}
          {user && <button onClick={logout} className="btn btn-ghost !py-1.5 text-sm">{t.logout}</button>}
        </div>
      </div>
    </header>
  )
}
