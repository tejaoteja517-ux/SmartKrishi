import { useRef, useState } from 'react'
import { KN_PLACE, KN_SOURCE } from '../lib/i18n.js'
import CropImage from './CropImage.jsx'

const answerBody = (text) => text.split(/\n\n(?=(?:ಮೂಲ|Source):)/)[0]

const speechText = (text, lang) => answerBody(text)
  .replace(/https?:\/\/\S+/g, '')
  .replace(/Rs\.?/gi, lang === 'kn' ? 'ರೂಪಾಯಿ' : 'rupees')
  .replace(/₹/g, lang === 'kn' ? 'ರೂಪಾಯಿ' : 'rupees')
  .replace(/[•*_#]/g, '')
  .replace(/\s+/g, ' ')
  .trim()

export default function Message({ m, t }) {
  const audio = useRef(null)
  const [playError, setPlayError] = useState('')
  const [speaking, setSpeaking] = useState(false)

  async function playAnswer() {
    setPlayError('')
    if (audio.current) {
      try {
        audio.current.currentTime = 0
        await audio.current.play()
      } catch {
        setPlayError(t.playbackFailed)
      }
      return
    }

    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) {
      setPlayError(t.audioUnavailable)
      return
    }
    if (window.speechSynthesis.speaking) {
      if (window.speechSynthesis.paused) {
        window.speechSynthesis.resume()
        setSpeaking(true)
      } else {
        window.speechSynthesis.pause()
        setSpeaking(false)
      }
      return
    }
    window.speechSynthesis.cancel()
    const utterance = new window.SpeechSynthesisUtterance(speechText(m.text, t.language))
    utterance.lang = t.language === 'kn' ? 'kn-IN' : 'en-IN'
    utterance.onstart = () => setSpeaking(true)
    utterance.onend = () => setSpeaking(false)
    utterance.onerror = () => setPlayError(t.playbackFailed)
    window.speechSynthesis.speak(utterance)
  }

  function stopAnswer() {
    if (audio.current) {
      audio.current.pause()
      audio.current.currentTime = 0
    }
    window.speechSynthesis?.cancel()
    setSpeaking(false)
  }

  if (m.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-krishi-600 px-4 py-2 text-white">
          {m.text}
          {m.crop && <CropImage crop={m.crop} alt={m.crop} className="mt-2 h-28 w-full rounded-lg" />}
        </div>
      </div>
    )
  }

  const [body, footer] = m.text.split(/\n\n(?=(?:ಮೂಲ|Source):)/)
  return (
    <div className="flex justify-start">
      <div className={`max-w-[90%] rounded-2xl rounded-bl-sm border bg-white px-4 py-3 shadow-sm ${m.answered === false ? 'border-amber-500/60' : 'border-krishi-200'}`}>
        {m.answered !== undefined && (
          <span className={`mb-2 inline-block rounded-full px-2 py-0.5 text-xs font-medium ${m.answered ? 'bg-krishi-100 text-krishi-700' : 'bg-amber-50 text-amber-500'}`}>
            {m.answered ? `✓ ${t.verified}` : t.notVerified}
          </span>
        )}
        <p className="whitespace-pre-wrap leading-relaxed">{body}</p>
        {(m.sources?.[0]?.commodity || m.crop) && (
          <CropImage crop={m.sources?.[0]?.commodity || m.crop} alt={m.sources?.[0]?.commodity || m.crop} className="mt-3 h-36 w-full rounded-lg" />
        )}
        {m.answered && m.sources?.length > 0 && (
          <ul className="mt-2 space-y-0.5 border-t border-krishi-100 pt-2 text-xs text-slate-500">
            {m.sources.map((s, i) => (
              <li key={i}>
                {t.source}: {s.source_url ? <a className="text-krishi-700 underline" href={s.source_url} target="_blank" rel="noreferrer">{t.language === 'kn' ? KN_SOURCE[s.source_name] || s.source_name : s.source_name}</a> : (t.language === 'kn' ? KN_SOURCE[s.source_name] || s.source_name : s.source_name)}
                {' · '}{t.updated}: {t.language === 'kn' && s.record_date ? new Intl.DateTimeFormat('kn-IN', { dateStyle: 'medium' }).format(new Date(`${s.record_date}T00:00:00`)) : s.record_date}
                {s.market ? ` · ${t.language === 'kn' ? KN_PLACE[s.market] || s.market : s.market}` : ''}
              </li>
            ))}
          </ul>
        )}
        {!m.sources?.length && footer && <p className="mt-2 border-t border-krishi-100 pt-2 text-xs text-slate-500">{footer}</p>}
        {m.answered !== undefined && (
          <div className="mt-2">
            <button type="button" className="btn btn-ghost !py-1.5 text-sm" onClick={playAnswer}>🔊 {speaking ? t.pause : t.play}</button>
            <button type="button" className="btn btn-ghost !py-1.5 text-sm" onClick={stopAnswer}>{t.stop}</button>
            {m.audio && (
              <audio ref={audio} controls preload="none" src={`data:audio/mpeg;base64,${m.audio}`} className="mt-1 h-9 w-full" aria-label={t.play}
                onError={() => setPlayError(t.playbackFailed)} />
            )}
            {playError && <p role="alert" className="mt-1 text-xs text-amber-700">{playError}</p>}
          </div>
        )}
      </div>
    </div>
  )
}
