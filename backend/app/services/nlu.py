"""Query understanding: language, intent, and entities (crop, market, date).

This is the lightweight NER step from the methodology ("Understand Query"):
a gazetteer-based extractor tuned to Karnataka crops and APMC yards. It is
deterministic, fast and testable; the extracted entities drive the metadata
filters used by semantic retrieval.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from ..models import Lang
from .gazetteer import ASPECT_KEYWORDS, COMMODITIES, DATE_KEYWORDS, INTENT_KEYWORDS, MARKETS
from .language import detect_language


@dataclass
class ParsedQuery:
    text: str
    language: Lang
    intent: str  # price | arrival | auction | notice | cultivation | fertilizer | pest | scheme
    commodity: Optional[str] = None
    market: Optional[str] = None
    district: Optional[str] = None
    target_date: Optional[date] = None
    scheme_id: Optional[str] = None  # set when a known scheme is named
    aspect: str = "general"  # benefits | eligibility | apply | documents | general (scheme questions)


def _find_entity(text_low: str, table: dict, kn_idx: int = 0):
    best, best_len = None, 0
    for canon, entry in table.items():
        kn = entry[0]
        aliases = entry[-1]
        names = [canon.lower(), kn] + [a.lower() for a in aliases]
        for n in names:
            if n and n in text_low and len(n) > best_len:
                best, best_len = canon, len(n)
    return best


def detect_intent(text_low: str) -> str:
    scores = {i: 0 for i in INTENT_KEYWORDS}
    for intent, words in INTENT_KEYWORDS.items():
        for w in words:
            if w in text_low:
                scores[intent] += 1
    # Price is the default because it is by far the most common farmer question;
    # more specific intents win only when they actually matched.
    specific = {k: v for k, v in scores.items() if k != "price" and v > 0}
    if specific:
        return max(specific, key=specific.get)
    return "price"


def detect_aspect(text_low: str) -> str:
    best, top = "general", 0
    for aspect, words in ASPECT_KEYWORDS.items():
        c = sum(1 for w in words if w in text_low)
        if c > top:
            best, top = aspect, c
    return best


def detect_date(text_low: str, today: date) -> Optional[date]:
    for offset, words in DATE_KEYWORDS.items():
        if any(w in text_low for w in words):
            return today + timedelta(days=offset)
    return None


def parse_query(text: str, ui_language: Optional[Lang] = None, today: Optional[date] = None) -> ParsedQuery:
    today = today or date.today()
    low = text.strip().lower()
    language = detect_language(text, default=ui_language or "en")
    from .schemes import find_scheme  # local import: schemes loads the seed file

    scheme_id = find_scheme(low)
    intent = "scheme" if scheme_id else detect_intent(low)
    market = _find_entity(low, MARKETS)
    district = next(
        (
            market_district
            for market_name, (market_kn, market_district, aliases) in MARKETS.items()
            if market_name == market
            or market_district.lower() in low
            or market_kn in low
            or any(alias.lower() in low for alias in aliases if alias)
        ),
        None,
    )
    return ParsedQuery(
        text=text.strip(),
        language=language,
        intent=intent,
        scheme_id=scheme_id,
        aspect=detect_aspect(low) if intent == "scheme" else "general",
        commodity=_find_entity(low, COMMODITIES),
        market=market,
        district=district,
        target_date=detect_date(low, today),
    )
