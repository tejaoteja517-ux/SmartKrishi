import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth.jsx'
import { useT } from '../lib/i18n.js'
import Header from '../components/Header.jsx'
import Message from '../components/Message.jsx'
import VoiceButton from '../components/VoiceButton.jsx'
import { AGRI_HERO, findCropFromText } from '../lib/cropImages.js'

export default function Chat() {
  const { lang } = useAuth()
  const t = useT(lang)
  const [msgs, setMsgs] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef(null)

  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs, busy])

  const addBot = (r, crop) => setMsgs((m) => [...m, { role: 'bot', text: r.answer, answered: r.answered, sources: r.sources, audio: r.audio_base64, crop }])
  const addErr = (e) => setMsgs((m) => [...m, { role: 'bot', text: e.message }])

  async function ask(q) {
    const question = (q ?? text).trim()
    if (!question || busy) return
    const crop = findCropFromText(question)
    setText(''); setBusy(true)
    setMsgs((m) => [...m, { role: 'user', text: question, crop }])
    try { addBot(await api.ask(question, lang), crop) } catch (e) { addErr(e) } finally { setBusy(false) }
  }

  async function transcribeVoice(blob) {
    setBusy(true)
    try {
      const r = await api.transcribe(blob, lang)
      setText(r.transcript || '')
    } catch (e) {
      addErr({ message: e.status === 422 || e.status === 502 ? t.speechFailed : e.message })
    } finally { setBusy(false) }
  }

  return (
    <div
      className="farmer-app-page flex h-screen flex-col"
      style={{ backgroundImage: `linear-gradient(rgba(240,253,244,.84), rgba(240,253,244,.84)), url("${AGRI_HERO}")` }}
    >
      <Header />
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-3 overflow-y-auto px-4 py-4">
        <div
          className="agri-hero card text-white"
          style={{ backgroundImage: `linear-gradient(90deg, rgba(20,83,45,.92), rgba(20,83,45,.55)), url("${AGRI_HERO}")` }}
        >
          <div className="max-w-xl">
            <p className="text-lg font-semibold">{t.welcome}</p>
            <p className="mt-1 text-sm text-white/90">{t.tagline}</p>
          </div>
        </div>
        {msgs.length === 0 && (
          <div className="flex flex-wrap gap-2">
            {t.examples.map((ex) => (
              <button key={ex} onClick={() => ask(ex)} className="rounded-full border border-krishi-200 bg-white px-3 py-1.5 text-sm text-krishi-700 hover:bg-krishi-100">{ex}</button>
            ))}
          </div>
        )}
        {msgs.map((m, i) => <Message key={i} m={m} t={t} />)}
        {busy && <div className="text-sm text-krishi-700" aria-live="polite">{t.thinking}</div>}
        <div ref={end} />
      </main>
      <form onSubmit={(e) => { e.preventDefault(); ask() }} className="border-t border-krishi-200 bg-white">
        <div className="mx-auto flex max-w-3xl items-center gap-2 px-4 py-3">
          <VoiceButton
            onRecorded={transcribeVoice}
            disabled={busy}
            labels={t}
          />
          <input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder={t.askPlaceholder} maxLength={500} aria-label={t.askPlaceholder} />
          <button className="btn btn-primary" disabled={busy || !text.trim()}>{t.send}</button>
        </div>
      </form>
    </div>
  )
}
