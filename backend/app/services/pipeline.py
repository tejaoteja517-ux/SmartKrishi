"""The RAG pipeline: Query Processing -> Semantic Retrieval -> Verification Check
-> (Fallback | Answer Generation) -> Response Composer.

Mirrors the system architecture diagram and the 8-step methodology.
"""

import logging
from dataclasses import replace
from datetime import date
from typing import Optional

from ..config import get_settings
from ..models import Lang, QueryOut, SourceCitation
from . import composer, knowledge, llm, retrieval, schemes, speech, verification
from .gazetteer import MARKETS, canonical_market
from .nlu import parse_query

log = logging.getLogger("krishi.pipeline")

NO_ANSWER = "NO_ANSWER"


def answer_question(
    question: str,
    ui_language: Optional[Lang] = None,
    want_audio: bool = True,
    transcript: Optional[str] = None,
    district: Optional[str] = None,
) -> QueryOut:
    s = get_settings()

    # 4. Understand query: language, intent, crop / market / date
    q = parse_query(question, ui_language)
    if q.market:
        q.district = q.district or MARKETS[q.market][1]
    q.district = q.district or district
    if not q.market and district and any(
        phrase in question.lower() for phrase in ("my apmc", "my market", "ನನ್ನ ಎಪಿಎಂಸಿ", "ನನ್ನ ಮಾರುಕಟ್ಟೆ")
    ):
        q.market = next(
            (market for market, (_, market_district, _) in MARKETS.items()
             if market_district.casefold() == district.casefold()),
            canonical_market(district),
        )
        q.district = q.district or district

    if q.intent == "scheme":
        return _answer_scheme(q, transcript, want_audio)

    if q.intent in {"cultivation", "fertilizer", "pest"}:
        return _answer_knowledge(q, transcript, want_audio)

    if q.intent in {"price", "arrival"} and not q.commodity:
        return _fallback(q.language, q.intent, "no_records", transcript, want_audio)

    # 5. RAG retrieval (embeddings + cosine top-k with metadata filters)
    try:
        candidates = retrieval.retrieve(q)
    except Exception:
        log.exception("retrieval failed")
        candidates = []

    # 6. Verify source: no verified record means no answer
    v = verification.verify(candidates, q, s.min_similarity, s.max_price_age_days)
    if not v.ok and q.intent == "price" and q.target_date == date.today():
        latest_q = replace(q, target_date=None)
        try:
            latest_candidates = retrieval.retrieve(latest_q)
        except Exception:
            log.exception("latest-price retrieval failed")
            latest_candidates = []
        latest_v = verification.verify(latest_candidates, latest_q, s.min_similarity, 36500)
        if latest_v.ok:
            text = composer.today_unavailable_text(q.language) + " " + composer.template_answer(
                latest_v.records, q.intent, q.language
            )
            final = composer.compose(text, latest_v.records, q.language)
            return QueryOut(
                answered=True,
                answer=final,
                language=q.language,
                intent=q.intent,
                transcript=transcript,
                reason="today_not_updated",
                sources=composer.citations(latest_v.records[:3]),
                audio_base64=speech.synthesize(final, q.language) if want_audio else None,
            )
    if not v.ok:
        return _fallback(q.language, q.intent, v.reason or "no_records", transcript, want_audio)

    # 7. Generate answer, only from retrieved records
    if q.language == "kn" or any(
        r.get("min_price") is None and r.get("max_price") is None for r in v.records
    ):
        text = composer.template_answer(v.records, q.intent, q.language)
    else:
        try:
            text = llm.generate_answer(q.text, v.records, q.language)
        except Exception:
            log.exception("LLM call failed; using templated answer")
            text = composer.template_answer(v.records, q.intent, q.language)

    if text.strip() == NO_ANSWER:
        return _fallback(q.language, q.intent, "llm_no_answer", transcript, want_audio)
    if not composer.numbers_grounded(text, v.records):
        log.warning("ungrounded numbers in LLM output; using templated answer")
        text = composer.template_answer(v.records, q.intent, q.language)

    # 8. Deliver: add source + update date, then Text-to-Speech
    final = composer.compose(text, v.records, q.language)
    return QueryOut(
        answered=True,
        answer=final,
        language=q.language,
        intent=q.intent,
        transcript=transcript,
        sources=composer.citations(v.records[:3]),
        audio_base64=speech.synthesize(final, q.language) if want_audio else None,
    )


def _fallback(lang: Lang, intent: str, reason: str, transcript: Optional[str], want_audio: bool) -> QueryOut:
    text = composer.fallback_text(lang, intent)
    return QueryOut(
        answered=False,
        answer=text,
        language=lang,
        intent=intent,
        transcript=transcript,
        reason=reason,
        audio_base64=speech.synthesize(text, lang) if want_audio else None,
    )


def _answer_scheme(q, transcript: Optional[str], want_audio: bool) -> QueryOut:
    """Scheme questions: retrieve the stored scheme record(s), verify, answer only from them."""
    s = get_settings()
    try:
        rows = schemes.retrieve_schemes(q.scheme_id, q.text)
        rows = [schemes.localize_scheme(row) for row in rows]
    except Exception:
        log.exception("scheme retrieval failed")
        rows = []
    v = verification.verify_schemes(rows, s.min_similarity)
    if not v.ok:
        return _fallback(q.language, q.intent, v.reason or "no_records", transcript, want_audio)

    # Several loose matches and no named scheme: list them so the farmer can pick one.
    if not q.scheme_id and len(v.records) > 1:
        text = schemes.list_answer(v.records, q.language)
        shown = v.records[:3]
    else:
        top = v.records[0]
        shown = [top]
        context = schemes.context_text(top, q.aspect, q.language)
        if q.language == "kn":
            text = schemes.template_answer(top, q.aspect, q.language)
        else:
            try:
                text = llm.generate_scheme_answer(q.text, context, q.language, q.aspect)
            except Exception:
                log.exception("LLM call failed; using templated scheme answer")
                text = schemes.template_answer(top, q.aspect, q.language)
        if text.strip() == NO_ANSWER or not composer.numbers_grounded_text(text, context):
            if text.strip() != NO_ANSWER:
                log.warning("ungrounded numbers in scheme answer; using template")
            text = schemes.template_answer(top, q.aspect, q.language)

    d = schemes.citation_date(shown[0])
    label = {"kn": ("ಮೂಲ", "ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ"), "en": ("Source", "Checked")}[q.language]
    source_name = (
        (shown[0].get("translations_kn") or schemes.load_kannada().get(shown[0].get("id"), {})).get("source_name")
        if q.language == "kn"
        else None
    ) or shown[0]["source_name"]
    final = f"{text.strip()}\n\n{label[0]}: {source_name} · {label[1]}: {d.isoformat()}"
    return QueryOut(
        answered=True,
        answer=final,
        language=q.language,
        intent="scheme",
        transcript=transcript,
        sources=[
            SourceCitation(
                source_name=((r.get("translations_kn") or schemes.load_kannada().get(r.get("id"), {})).get("source_name") if q.language == "kn" else None)
                or r["source_name"],
                source_url=r.get("official_url") or r.get("source_url"),
                           record_date=schemes.citation_date(r), commodity=None, market=None)
            for r in shown
        ],
        audio_base64=speech.synthesize(final, q.language) if want_audio else None,
    )


def _answer_knowledge(q, transcript: Optional[str], want_audio: bool) -> QueryOut:
    row = knowledge.retrieve(q.commodity, q.intent)
    if not row:
        return _fallback(q.language, q.intent, "no_records", transcript, want_audio)
    text = knowledge.template_answer(row, q.intent, q.language)
    final = f"{text}\n\n{composer.SOURCE_LABEL[q.language]}: {row['source_name']} · " \
            f"{composer.UPDATED_LABEL[q.language]}: {row['last_checked']}"
    return QueryOut(
        answered=True,
        answer=final,
        language=q.language,
        intent=q.intent,
        transcript=transcript,
        sources=[
            SourceCitation(
                source_name=row["source_name"],
                source_url=row.get("source_url"),
                record_date=date.fromisoformat(row["last_checked"]),
            )
        ],
        audio_base64=speech.synthesize(final, q.language) if want_audio else None,
    )
