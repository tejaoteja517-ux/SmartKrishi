import { useEffect, useRef, useState } from 'react'

/** Records microphone audio and sends it to the backend Kannada/English transcription endpoint. */
export default function VoiceButton({ onRecorded, disabled, labels }) {
  const [recording, setRecording] = useState(false)
  const [starting, setStarting] = useState(false)
  const [processing, setProcessing] = useState(false)
  const [error, setError] = useState('')
  const rec = useRef(null)
  const streamRef = useRef(null)
  const chunks = useRef([])

  useEffect(() => () => {
    if (rec.current?.state === 'recording') {
      rec.current.onstop = null
      rec.current.stop()
    }
    streamRef.current?.getTracks().forEach((track) => track.stop())
  }, [])

  async function start() {
    setError('')
    if (!window.isSecureContext) {
      setError(labels.secureContextRequired)
      return
    }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError(labels.recordingUnsupported)
      return
    }

    setStarting(true)
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const mimeType = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']
        .find((type) => MediaRecorder.isTypeSupported(type))
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
      chunks.current = []
      rec.current = recorder
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunks.current.push(event.data)
      }
      recorder.onerror = () => {
        stream.getTracks().forEach((track) => track.stop())
        streamRef.current = null
        rec.current = null
        setRecording(false)
        setError(labels.recordingFailed)
      }
      recorder.onstop = async () => {
        const blob = new Blob(chunks.current, { type: recorder.mimeType || 'audio/webm' })
        stream.getTracks().forEach((track) => track.stop())
        streamRef.current = null
        rec.current = null
        setRecording(false)
        if (!blob.size) {
          setError(labels.recordingFailed)
          return
        }
        setProcessing(true)
        try {
          await onRecorded(blob)
        } catch {
          setError(labels.speechFailed)
        } finally {
          setProcessing(false)
        }
      }
      recorder.start(250)
      setRecording(true)
    } catch (exception) {
      stream?.getTracks().forEach((track) => track.stop())
      streamRef.current = null
      setError(exception?.name === 'NotAllowedError' ? labels.micDenied : labels.recordingFailed)
    } finally {
      setStarting(false)
    }
  }

  function stop() {
    if (rec.current?.state === 'recording') rec.current.stop()
  }

  const status = recording ? labels.listening : starting || processing ? labels.processing : labels.speak
  return (
    <div className="flex flex-col items-center">
      <button type="button" onClick={recording ? stop : start} disabled={disabled || starting || processing}
        aria-label={status}
        className={`btn ${recording ? 'bg-red-600 text-white hover:bg-red-700' : 'btn-ghost'}`}>
        <span aria-hidden>{recording ? '⏹' : starting || processing ? '…' : '🎤'}</span>
        <span className="hidden sm:inline">{status}</span>
      </button>
      {error && <span role="alert" className="mt-1 text-xs text-red-600">{error}</span>}
      {recording && <span className="sr-only" aria-live="polite">{labels.listening}</span>}
      {processing && <span className="sr-only" aria-live="polite">{labels.processing}</span>}
    </div>
  )
}
