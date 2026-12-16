import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth.jsx'
import { useT } from '../lib/i18n.js'
import Header from '../components/Header.jsx'

function Section({ title, text, t }) {
  return (
    <div>
      <h4 className="text-xs font-semibold uppercase tracking-wide text-krishi-700">{title}</h4>
      {text ? <p className="whitespace-pre-line text-sm leading-relaxed">{text}</p> : <p className="text-sm italic text-slate-500">{t.sMissing}</p>}
    </div>
  )
}

export default function Schemes() {
  const { lang } = useAuth()
  const t = useT(lang)
  const [rows, setRows] = useState([])
  const [level, setLevel] = useState('')
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(null)
  const [err, setErr] = useState('')
  const [voiceId, setVoiceId] = useState(null)
  const [manualAudio, setManualAudio] = useState(null)
  const [voiceError, setVoiceError] = useState(null)
  const audioRef = useRef(null)
  const voiceRequest = useRef(0)

  useEffect(() => { api.schemes(level).then(setRows).catch((e) => setErr(e.message)) }, [level])

  async function listenToScheme(scheme) {
    if (voiceId === scheme.id) {
      voiceRequest.current += 1
      audioRef.current?.pause()
      setVoiceId(null)
      return
    }

    if (manualAudio?.id === scheme.id && audioRef.current) {
      setVoiceError(null)
      setVoiceId(scheme.id)
      try {
        await audioRef.current.play()
      } catch {
        setVoiceId(null)
        setVoiceError({ id: scheme.id, text: t.voiceFailed })
      }
      return
    }

    const requestId = ++voiceRequest.current
    audioRef.current?.pause()
    setManualAudio(null)
    setVoiceError(null)
    setVoiceId(scheme.id)
    try {
      const { audio_base64: audioBase64 } = await api.schemeAudio(scheme.id, lang)
      if (requestId !== voiceRequest.current) return
      const src = `data:audio/mpeg;base64,${audioBase64}`
      const player = new Audio(src)
      audioRef.current = player
      player.onended = () => {
        setVoiceId(null)
        setManualAudio(null)
      }
      player.onerror = () => {
        setVoiceId(null)
        setVoiceError({ id: scheme.id, text: t.voiceFailed })
      }
      try {
        await player.play()
      } catch {
        setVoiceId(null)
        setManualAudio({ id: scheme.id, src })
      }
    } catch {
      if (requestId === voiceRequest.current) {
        setVoiceId(null)
        setVoiceError({ id: scheme.id, text: t.voiceFailed })
      }
    }
  }

  const shown = useMemo(() => {
    const s = q.trim().toLowerCase()
    return rows.filter((r) => {
      const localized = lang === 'kn' ? r.translations_kn || {} : {}
      return !s || [
        r.name_en, r.name_kn, r.summary, r.category, r.benefits, r.eligibility,
        r.how_to_apply, r.documents, localized.name, localized.summary, localized.category,
        localized.benefits, localized.eligibility, localized.how_to_apply, localized.documents,
      ].some((x) => x?.toLowerCase().includes(s))
    })
  }, [rows, q, lang])

  return (
    <div className="min-h-screen">
      <Header />
      <main className="mx-auto grid max-w-3xl gap-3 px-4 py-4">
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex overflow-hidden rounded-lg border border-krishi-200 bg-white text-sm" role="group">
            {[['', t.all], ['central', t.sCentral], ['state', t.sState]].map(([k, label]) => (
              <button key={k} aria-pressed={level === k} onClick={() => setLevel(k)}
                className={`px-3 py-1.5 ${level === k ? 'bg-krishi-600 text-white' : 'text-krishi-700 hover:bg-krishi-50'}`}>{label}</button>
            ))}
          </div>
          <input className="input !w-auto min-w-0 flex-1" placeholder={t.sSearch} value={q} onChange={(e) => setQ(e.target.value)} aria-label={t.sSearch} />
        </div>
        {err && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err}</p>}
        {shown.map((s) => {
          const isOpen = open === s.id
          const kn = lang === 'kn' ? s.translations_kn || {} : {}
          return (
            <article key={s.id} className="card">
              <div className="flex items-start gap-2">
                <button className="flex min-w-0 flex-1 items-start justify-between gap-3 text-left" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : s.id)}>
                  <span>
                    <span className={`mb-1 inline-block rounded-full px-2 py-0.5 text-xs font-medium ${s.level === 'central' ? 'bg-krishi-100 text-krishi-700' : 'bg-amber-50 text-amber-700'}`}>
                      {s.level === 'central' ? t.sCentral : t.sState}
                    </span>
                    <span className="block font-semibold text-krishi-900">{kn.name || s.name_en}</span>
                    <span className="block text-sm text-slate-600">{kn.summary || s.summary}</span>
                  </span>
                  <span aria-hidden className="text-krishi-700">{isOpen ? '−' : '+'}</span>
                </button>
                <button type="button" className="btn btn-ghost shrink-0 !px-2 !py-1.5 text-sm"
                  aria-label={voiceId === s.id ? t.voiceStop : t.voiceSpeak}
                  onClick={() => listenToScheme(s)}>
                  {voiceId === s.id ? '⏹' : '🔊'}
                  <span className="hidden sm:inline">{voiceId === s.id ? t.voiceStop : t.voiceSpeak}</span>
                </button>
              </div>
              {voiceId === s.id && <p className="mt-2 text-xs text-krishi-700" aria-live="polite">{t.voiceSpeaking}</p>}
              {manualAudio?.id === s.id && (
                <audio controls autoPlay src={manualAudio.src} className="mt-2 h-9 w-full" aria-label={t.voiceSpeak} />
              )}
              {voiceError?.id === s.id && <p role="alert" className="mt-2 text-xs text-red-700">{voiceError.text}</p>}
              {isOpen && (
                <div className="mt-3 grid gap-3 border-t border-krishi-100 pt-3">
                  <Section title={t.sBenefits} text={kn.benefits || s.benefits} t={t} />
                  <Section title={t.sEligible} text={kn.eligibility || s.eligibility} t={t} />
                  <Section title={t.sApply} text={kn.how_to_apply || s.how_to_apply} t={t} />
                  <Section title={t.sDocs} text={kn.documents || s.documents} t={t} />
                  {(kn.department || s.department) && <Section title={t.sDepartment} text={kn.department || s.department} t={t} />}
                  {(kn.helpline || s.helpline) && <p className="text-sm"><b>{t.sHelpline}:</b> {kn.helpline || s.helpline}</p>}
                  <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                    {s.official_url && <a className="text-krishi-700 underline" href={s.official_url} target="_blank" rel="noreferrer">{t.sOfficial}</a>}
                    <span>{kn.source_name || s.source_name} · {t.sChecked} {s.last_checked}</span>
                    <Link className="text-krishi-700 underline" to="/">{t.sAsk}</Link>
                  </p>
                </div>
              )}
            </article>
          )
        })}
      </main>
    </div>
  )
}
