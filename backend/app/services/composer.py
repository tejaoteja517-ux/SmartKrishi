"""Response Composer: citations, deterministic fallback text, number grounding.

Also provides a templated answer used (a) when the Groq call fails and (b) when
the LLM output contains figures that are not in the retrieved records.
"""

import re
from ..models import Lang, SourceCitation
from .gazetteer import commodity_kn, market_kn

FALLBACK = {
    "kn": "ಕ್ಷಮಿಸಿ, ಈ ಪ್ರಶ್ನೆಗೆ ಪರಿಶೀಲಿಸಿದ ಮಾಹಿತಿ ಈಗ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಸ್ಥಳೀಯ ಎಪಿಎಂಸಿ ಕಚೇರಿಯನ್ನು ಸಂಪರ್ಕಿಸಿ.",
    "en": "Sorry, verified information for this question is not available right now. Please contact your local APMC office.",
}
SOURCE_LABEL = {"kn": "ಮೂಲ", "en": "Source"}
UPDATED_LABEL = {"kn": "ನವೀಕರಿಸಿದ ದಿನಾಂಕ", "en": "Updated"}
PER_UNIT = {
    "Quintal": {"kn": "ಪ್ರತಿ ಕ್ವಿಂಟಾಲ್‌ಗೆ", "en": "per quintal"},
    "Kg": {"kn": "ಪ್ರತಿ ಕೆಜಿ‌ಗೆ", "en": "per kg"},
}
SOURCE_KN = {
    "Agmarknet": "ಅಗ್ಮಾರ್ಕ್‌ನೆಟ್",
    "Karnataka APMC": "ಕರ್ನಾಟಕ ಎಪಿಎಂಸಿ",
    "Government Notices": "ಸರ್ಕಾರಿ ಪ್ರಕಟಣೆಗಳು",
    "e-NAM": "ಇ-ನಾಮ್",
}


SCHEME_FALLBACK = {
    "kn": "ಕ್ಷಮಿಸಿ, ಈ ಯೋಜನೆಯ ಪರಿಶೀಲಿತ ಮಾಹಿತಿ ಈಗ ನಮ್ಮಲ್ಲಿ ಇಲ್ಲ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಹತ್ತಿರದ ರೈತ ಸಂಪರ್ಕ ಕೇಂದ್ರ ಅಥವಾ ಕೃಷಿ ಇಲಾಖೆ ಕಚೇರಿಯನ್ನು ಸಂಪರ್ಕಿಸಿ.",
    "en": "Sorry, we do not have verified information on this scheme yet. Please contact your nearest Raitha Samparka Kendra or Agriculture Department office.",
}


def fallback_text(lang: Lang, intent: str = "price") -> str:
    return (SCHEME_FALLBACK if intent == "scheme" else FALLBACK)[lang]


def today_unavailable_text(lang: Lang) -> str:
    return {
        "kn": "ಇಂದು ದರದ ನವೀಕರಣ ಲಭ್ಯವಿಲ್ಲ. ಲಭ್ಯವಿರುವ ಇತ್ತೀಚಿನ ದರ:",
        "en": "Today's price update is not available. Latest available price:",
    }[lang]


def citations(records: list[dict]) -> list[SourceCitation]:
    out, seen = [], set()
    for r in records:
        key = (r["source_name"], str(r["record_date"]), r.get("market"), r.get("commodity"))
        if key in seen:
            continue
        seen.add(key)
        out.append(
            SourceCitation(
                source_name=r["source_name"],
                source_url=r.get("source_url"),
                record_date=r["record_date"],
                market=r.get("market") or None,
                commodity=r.get("commodity") or None,
            )
        )
    return out


def source_footer(records: list[dict], lang: Lang) -> str:
    c = citations(records)[0]
    source_name = SOURCE_KN.get(c.source_name, c.source_name) if lang == "kn" else c.source_name
    return f"{SOURCE_LABEL[lang]}: {source_name} · {UPDATED_LABEL[lang]}: {c.record_date.isoformat()}"


def _n(x) -> str:
    f = float(x)
    return str(int(f)) if f == int(f) else str(f)


def _names(r: dict, lang: Lang) -> tuple[str, str]:
    crop, yard = r.get("commodity") or "", r.get("market") or ""
    if lang == "kn":
        crop, yard = commodity_kn(crop) or crop, market_kn(yard) or yard
    return crop, yard


def template_answer(records: list[dict], intent: str, lang: Lang) -> str:
    """Deterministic answer built only from the top records (no LLM)."""
    lines = []
    for r in records[:3]:
        crop, yard = _names(r, lang)
        d = str(r["record_date"])
        if intent == "price" and r.get("modal_price") is not None:
            unit = PER_UNIT.get(r.get("price_unit") or "Quintal", PER_UNIT["Quintal"])[lang]
            has_range = r.get("min_price") is not None or r.get("max_price") is not None
            if lang == "kn" and has_range:
                range_parts = []
                if r.get("min_price") is not None:
                    range_parts.append(f"ಕನಿಷ್ಠ ₹{_n(r['min_price'])}")
                if r.get("max_price") is not None:
                    range_parts.append(f"ಗರಿಷ್ಠ ₹{_n(r['max_price'])}")
                lines.append(
                    f"{yard} ಎಪಿಎಂಸಿಯಲ್ಲಿ {crop} ಸರಾಸರಿ ದರ ₹{_n(r['modal_price'])} "
                    f"({unit}); {', '.join(range_parts)} ({d})."
                )
            elif lang == "kn":
                lines.append(
                    f"{yard} ಎಪಿಎಂಸಿಯಲ್ಲಿ {crop} ವರದಿಯಾದ ದರ ₹{_n(r['modal_price'])} "
                    f"({unit}) ({d})."
                )
            elif has_range:
                range_parts = []
                if r.get("min_price") is not None:
                    range_parts.append(f"min Rs {_n(r['min_price'])}")
                if r.get("max_price") is not None:
                    range_parts.append(f"max Rs {_n(r['max_price'])}")
                lines.append(
                    f"{crop} at {yard} APMC: modal price Rs {_n(r['modal_price'])} "
                    f"{unit} ({', '.join(range_parts)}) on {d}."
                )
            else:
                lines.append(
                    f"{crop} at {yard} APMC: reported price Rs {_n(r['modal_price'])} "
                    f"{unit} on {d}."
                )
        elif intent == "arrival" and r.get("arrival_qty") is not None:
            lines.append(
                f"{yard} ಎಪಿಎಂಸಿಯಲ್ಲಿ {crop} ಆವಕ {_n(r['arrival_qty'])} ಕ್ವಿಂಟಾಲ್ ({d})."
                if lang == "kn"
                else f"{crop} arrival at {yard} APMC: {_n(r['arrival_qty'])} quintals on {d}."
            )
        elif intent == "auction" and r.get("auction_time"):
            lines.append(
                f"{yard} ಎಪಿಎಂಸಿ ಹರಾಜು ಸಮಯ: {r['auction_time']}."
                if lang == "kn"
                else f"Auction timing at {yard} APMC: {r['auction_time']}."
            )
        else:
            lines.append(r.get("content", ""))
    return " ".join(l for l in lines if l)


_NUM = re.compile(r"\d[\d,]*\.?\d*")


def _numbers(text: str) -> set[str]:
    out = set()
    for m in _NUM.findall(text):
        m = m.replace(",", "").rstrip(".")
        if not m:
            continue
        try:
            f = float(m)
            out.add(_n(f))
        except ValueError:
            pass
    return out


def numbers_grounded_text(answer: str, context: str) -> bool:
    """Same guard for scheme answers: every number must appear in the evidence text."""
    return _numbers(answer) <= _numbers(context)


def numbers_grounded(answer: str, records: list[dict]) -> bool:
    """True only if every number in the LLM answer occurs in the retrieved records.

    Hallucination guard (Ji et al., survey cited on slide 8): a generated figure
    that is not in the evidence invalidates the answer.
    """
    context = " ".join(
        f"{r.get('content', '')} {r.get('min_price', '')} {r.get('max_price', '')} {r.get('modal_price', '')} "
        f"{r.get('arrival_qty', '')} {r.get('auction_time', '')} {r.get('record_date', '')}"
        for r in records
    )
    allowed = _numbers(context)
    # date parts such as 2026-12-10 appear as 2026, 12, 10 in the answer
    for r in records:
        allowed |= {_n(p) for p in re.findall(r"\d+", str(r.get("record_date", "")))}
    return _numbers(answer) <= allowed


def compose(answer: str, records: list[dict], lang: Lang) -> str:
    return f"{answer.strip()}\n\n{source_footer(records, lang)}"

