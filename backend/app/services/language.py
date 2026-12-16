"""Language identification for the two supported languages (Kannada, English).

Kannada has its own Unicode block (U+0C80-U+0CFF) so script ratio is a reliable,
dependency-free detector for typed text and for Whisper transcripts.
"""

from ..models import Lang


def _is_kannada(ch: str) -> bool:
    return "ಀ" <= ch <= "೿"


def detect_language(text: str, default: Lang = "en") -> Lang:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return default
    kn = sum(1 for c in letters if _is_kannada(c))
    return "kn" if kn / len(letters) >= 0.3 else default
