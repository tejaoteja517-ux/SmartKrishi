import { useRef, useState } from 'react'

/** Records microphone audio with MediaRecorder and hands the Blob to onRecorded. */
export default function VoiceButton({ onRecorded, onTranscript, disabled, labels }) {
  const [recording, setRecording] = useState(false)
  const [error, setError] = useState('')
  const rec = useRef(null)
  const streamRef = useRef(null)
  const chunks = useRef([])
  const recognitionRef = useRef(null)

  async function start() {
    setError('')
    if (!window.isSecureContext) {
      setError(labels.secureContextRequired)
      return
    }
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (Recognition) {
      try {
        const recognition = new Recognition()
        let finalText = ''
        recognition.lang = 'kn-IN'
        recognition.interimResults = true
        recognition.continuous = false
        recognition.onresult = (event) => {
          finalText = Array.from(event.results)
            .map((result) => result[0]?.transcript || '')
            .join('')
        }
        recognition.onerror = (event) => {
          if (event.error !== 'aborted') setError(event.error === 'not-allowed' ? labels.micDenied : labels.speechFailed)
          setRecording(false)
        }
        recognition.onend = () => {
          setRecording(false)
          recognitionRef.current = null
          if (finalText.trim()) onTranscript?.(finalText.trim())
          else if (!error) setError(labels.speechFailed)
        }
        recognitionRef.current = recognition
        recognition.start()
        setRecording(true)
        return
      } catch {
        recognitionRef.current = null
      }
    }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError(labels.recordingUnsupported)
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const mimeType = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']
        .find((type) => MediaRecorder.isTypeSupported(type))
      const mr = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
      chunks.current = []
      mr.ondataavailable = (event) => {
        if (event.data.size) chunks.current.push(event.data)
      }
      mr.onerror = () => {
        stream.getTracks().forEach((track) => track.stop())
        streamRef.current = null
        rec.current = null
        setRecording(false)
        setError(labels.recordingFailed)
      }
      mr.onstop = async () => {
        const blob = new Blob(chunks.current, { type: mr.mimeType || 'audio/webm' })
        stream.getTracks().forEach((track) => track.stop())
        streamRef.current = null
        rec.current = null
        if (!blob.size) {
          setError(labels.recordingFailed)
          return
        }
        try {
          await onRecorded(blob)
        } catch {
          setError(labels.speechFailed)
        }
      }
      mr.start(250)
      rec.current = mr
      setRecording(true)
    } catch {
      streamRef.current?.getTracks().forEach((track) => track.stop())
      streamRef.current = null
      setError(labels.micDenied)
    }
  }

  function stop() {
    if (recognitionRef.current) recognitionRef.current.stop()
    else if (rec.current?.state === 'recording') rec.current.stop()
    setRecording(false)
  }

  return (
    <div className="flex flex-col items-center">
      <button type="button" onClick={recording ? stop : start} disabled={disabled}
        aria-label={recording ? labels.stop : labels.speak}
        className={`btn ${recording ? 'bg-red-600 text-white hover:bg-red-700' : 'btn-ghost'}`}>
        <span aria-hidden>{recording ? '⏹' : '🎤'}</span>
        <span className="hidden sm:inline">{recording ? labels.listening : labels.speak}</span>
      </button>
      {error && <span role="alert" className="mt-1 text-xs text-red-600">{error}</span>}
    </div>
  )
}
