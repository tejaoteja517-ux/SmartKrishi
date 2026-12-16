"""Speech-to-Text (Groq-hosted Whisper) and Text-to-Speech (gTTS, Kannada)."""

import base64
import io
import re
from typing import Optional

from ..config import get_settings
from ..models import Lang


def transcribe(audio: bytes, filename: str, lang_hint: Optional[Lang] = "kn") -> str:
    """Kannada audio -> text. Whisper accuracy varies by dialect (see literature survey [7])."""
    from groq import Groq

    s = get_settings()
    client = Groq(api_key=s.groq_api_key)
    res = client.audio.transcriptions.create(
        file=(filename or "voice.webm", audio),
        model=s.groq_stt_model,
        language=lang_hint or None,
        response_format="json",
        temperature=0,
    )
    return (res.text or "").strip()


_FOOTER = re.compile(r"\n\n(ಮೂಲ|Source):.*$", re.S)


def synthesize(text: str, lang: Lang) -> Optional[str]:
    """Return base64 mp3 of the answer (footer removed). None if TTS is unavailable."""
    spoken = _FOOTER.sub("", text).strip()
    if not spoken:
        return None
    try:
        from gtts import gTTS

        buf = io.BytesIO()
        gTTS(text=spoken, lang=lang).write_to_fp(buf)
        return base64.b64encode(buf.getvalue()).decode()
    except Exception:  # offline / rate limited: the text answer is still returned
        return None
