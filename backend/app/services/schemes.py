"""Government scheme knowledge base: load, store, find and answer.

Schemes (central + Karnataka) live in the `schemes` table with an embedding of
their text. A question that names a scheme ("PM-KISAN eligibility", "ಬೆಳೆ ವಿಮೆ")
is matched by alias; otherwise the question is matched semantically. Answers are
built only from the stored fields; a field that is not stored (None) is reported
as "not in our verified data" and the farmer is pointed to the official website.
"""

import json
import re
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Optional

from ..db import get_supabase
from ..models import Lang
from .embeddings import embed_documents, embed_query

SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "schemes_seed.json"
KANNADA_PATH = Path(__file__).resolve().parents[2] / "data" / "schemes_kn.json"

FIELDS = ["benefits", "eligibility", "how_to_apply", "documents"]
ASPECT_FIELDS = {
    "benefits": ["benefits"],
    "eligibility": ["eligibility"],
    "apply": ["how_to_apply", "documents"],
    "documents": ["documents", "how_to_apply"],
    "general": ["benefits", "eligibility", "how_to_apply", "documents"],
}
LABEL = {
    "en": {"benefits": "Benefits", "eligibility": "Who can apply", "how_to_apply": "How to apply",
           "documents": "Documents needed", "dept": "Department", "official": "Official website",
           "helpline": "Helpline", "missing": "This detail is not in our verified data.", "other": "Related schemes"},
    "kn": {"benefits": "ಪ್ರಯೋಜನಗಳು", "eligibility": "ಯಾರು ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು", "how_to_apply": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ",
           "documents": "ಬೇಕಾದ ದಾಖಲೆಗಳು", "dept": "ಇಲಾಖೆ", "official": "ಅಧಿಕೃತ ಜಾಲತಾಣ",
           "helpline": "ಸಹಾಯವಾಣಿ", "missing": "ಈ ವಿವರ ನಮ್ಮ ಪರಿಶೀಲಿತ ಮಾಹಿತಿಯಲ್ಲಿ ಇಲ್ಲ.", "other": "ಸಂಬಂಧಿತ ಯೋಜನೆಗಳು"},
}


# ------------------------------------------------------------------ seed + aliases
@lru_cache
def load_seed() -> list[dict]:
    return json.loads(SEED_PATH.read_text(encoding="utf-8"))


@lru_cache
def load_kannada() -> dict[str, dict[str, str]]:
    return json.loads(KANNADA_PATH.read_text(encoding="utf-8"))


def localize_scheme(row: dict) -> dict:
    """Attach the curated Kannada fields without changing the database schema."""
    return {**row, "translations_kn": load_kannada().get(row.get("id"), {})}


def _dict_rows(data: object) -> list[dict]:
    return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []


@lru_cache
def _alias_index() -> list[tuple[str, str, bool]]:
    """(alias, scheme_id, ascii_only) sorted longest first so specific names win."""
    out = []
    for s in load_seed():
        for a in s.get("aliases", []):
            a = a.strip().lower()
            if a:
                out.append((a, s["id"], a.isascii()))
    return sorted(out, key=lambda t: -len(t[0]))


def find_scheme(text_low: str) -> Optional[str]:
    """Scheme id named in the question, or None. ASCII aliases match on word boundaries."""
    for alias, sid, is_ascii in _alias_index():
        if is_ascii:
            if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", text_low):
                return sid
        elif alias in text_low:
            return sid
    return None


# ---------------------------------------------------------------------- storing
def build_content(s: dict) -> str:
    parts = [
        f"{s['name_en']} ({s.get('name_kn') or ''}). "
        f"{'Central government' if s['level'] == 'central' else 'Karnataka state government'} scheme. "
        f"Category: {s.get('category') or ''}. {s.get('summary') or ''}"
    ]
    for f in FIELDS:
        if s.get(f):
            parts.append(f"{LABEL['en'][f]}: {s[f]}")
    parts.append("Also known as: " + ", ".join(s.get("aliases", [])))
    return " ".join(parts)


def _row(s: dict) -> dict:
    row = {k: s.get(k) for k in (
        "id", "level", "state", "category", "name_en", "name_kn", "department", "summary", "benefits",
        "eligibility", "how_to_apply", "documents", "helpline", "official_url", "source_name",
        "source_url", "last_checked", "verified")}
    row["aliases"] = s.get("aliases", [])
    row["review_notes"] = s.get("review_notes", [])
    row["content"] = build_content(s)
    row["embedding"] = None
    row["updated_at"] = datetime.now(timezone.utc).isoformat()
    return row


def upsert_schemes(schemes: list[dict]) -> int:
    if not schemes:
        return 0
    rows = [_row(s) for s in schemes]
    try:
        for row, vec in zip(rows, embed_documents([r["content"] for r in rows])):
            row["embedding"] = vec
    except Exception:
        pass
    get_supabase().table("schemes").upsert(rows, on_conflict="id").execute()
    return len(rows)


def load_seed_into_db() -> int:
    return upsert_schemes(load_seed())


# --------------------------------------------------------------------- reading
_COLS = ("id,level,state,category,name_en,name_kn,department,summary,benefits,eligibility,how_to_apply,"
         "documents,helpline,official_url,source_name,source_url,last_checked,verified")


def get_scheme(scheme_id: str) -> Optional[dict]:
    try:
        data = get_supabase().table("schemes").select(_COLS).eq("id", scheme_id).limit(1).execute().data
        rows = _dict_rows(data)
        return localize_scheme(rows[0]) if rows else None
    except Exception:
        return None


def search_schemes(text: str, k: int = 3) -> list[dict]:
    try:
        res = get_supabase().rpc("match_schemes", {"query_embedding": embed_query(text), "match_count": k}).execute()
        return [localize_scheme(row) for row in _dict_rows(res.data)]
    except Exception:
        try:
            rows = (
                get_supabase()
                .table("schemes")
                .select(_COLS)
                .eq("verified", True)
                .limit(100)
                .execute()
            )
            rows = _dict_rows(rows.data)
            stop_words = {
                "any", "the", "for", "are", "is", "there", "what", "which", "government",
                "scheme", "schemes", "farmer", "farmers", "about", "tell", "me", "ಯೋಜನೆ",
                "ಸರ್ಕಾರಿ", "ಸರ್ಕಾರದ", "ರೈತ", "ರೈತರು", "ರೈತರಿಗೆ", "ಯಾವುದಾದರೂ", "ಏನು", "ಇದೆ",
            }
            words = [
                word.lower()
                for word in re.findall(r"[a-zA-Z]+|[\u0C80-\u0CFF]+", text)
                if len(word) > 2 and word.lower() not in stop_words
            ]
            if not words:
                return []

            def score(row: dict) -> int:
                haystack = " ".join(str(row.get(field) or "") for field in (
                    "name_en", "name_kn", "aliases", "summary", "benefits", "eligibility",
                    "how_to_apply", "documents", "department", "category",
                )).lower()
                return sum(word in haystack for word in words)

            rows = sorted(rows, key=score, reverse=True)
            return [localize_scheme({**row, "similarity": 1.0}) for row in rows if score(row) > 0][:k]
        except Exception:
            return []


def retrieve_schemes(scheme_id: Optional[str], text: str, k: int = 3) -> list[dict]:
    """Named scheme -> that record (similarity 1.0). Otherwise semantic top-k."""
    if scheme_id:
        s = get_scheme(scheme_id)
        if s:
            return [{**s, "similarity": 1.0}]
    return search_schemes(text, k)


# ------------------------------------------------------------ answer building
def _name(s: dict, lang: Lang) -> str:
    return (s.get("name_kn") or s["name_en"]) if lang == "kn" else s["name_en"]


def context_text(s: dict, aspect: str, lang: Lang = "en") -> str:
    """Evidence given to the LLM. Missing fields are stated explicitly so it cannot invent them."""
    localized = (s.get("translations_kn") or load_kannada().get(s.get("id"), {})) if lang == "kn" else {}
    value = lambda field: localized.get(field) or s.get(field)
    lines = [f"SCHEME: {s['name_en']} ({s.get('name_kn') or ''})",
             f"LEVEL: {'ಕೇಂದ್ರ ಸರ್ಕಾರ' if s['level'] == 'central' else 'ಕರ್ನಾಟಕ ರಾಜ್ಯ ಸರ್ಕಾರ'}" if lang == "kn" else
             f"LEVEL: {'Central government' if s['level'] == 'central' else 'Karnataka state government'}",
             f"DEPARTMENT: {value('department') or 'ನಿರ್ದಿಷ್ಟಪಡಿಸಿಲ್ಲ' if lang == 'kn' else value('department') or 'not stated'}",
             f"SUMMARY: {value('summary') or 'ನಿರ್ದಿಷ್ಟಪಡಿಸಿಲ್ಲ' if lang == 'kn' else value('summary') or 'not stated'}"]
    for f in ASPECT_FIELDS.get(aspect, ASPECT_FIELDS["general"]):
        label = LABEL[lang][f]
        missing = "ಪರಿಶೀಲಿತ ಮಾಹಿತಿಯಲ್ಲಿ ಲಭ್ಯವಿಲ್ಲ" if lang == "kn" else "NOT AVAILABLE in verified data"
        lines.append(f"{label}: {value(f) or missing}")
    if value("helpline"):
        lines.append(f"{LABEL[lang]['helpline']}: {value('helpline')}")
    lines.append(f"{LABEL[lang]['official']}: {s.get('official_url') or ('ನಿರ್ದಿಷ್ಟಪಡಿಸಿಲ್ಲ' if lang == 'kn' else 'not stated')}")
    return "\n".join(lines)


def template_answer(s: dict, aspect: str, lang: Lang) -> str:
    """Deterministic answer using only stored fields (no LLM)."""
    L = LABEL[lang]
    localized = (s.get("translations_kn") or load_kannada().get(s.get("id"), {})) if lang == "kn" else {}
    value = lambda field: localized.get(field) or s.get(field)
    out = [f"{_name(s, lang)}"]
    if value("summary") and aspect == "general":
        out.append(value("summary"))
    for f in ASPECT_FIELDS.get(aspect, ASPECT_FIELDS["general"]):
        out.append(f"{L[f]}: {value(f)}" if value(f) else f"{L[f]}: {L['missing']}")
    if value("helpline"):
        out.append(f"{L['helpline']}: {value('helpline')}")
    if s.get("official_url"):
        out.append(f"{L['official']}: {s['official_url']}")
    return "\n".join(out)


def speech_text(s: dict, lang: Lang) -> str:
    """Build a spoken version of all verified scheme details in the chosen language."""
    localized = (s.get("translations_kn") or load_kannada().get(s.get("id"), {})) if lang == "kn" else {}
    value = lambda field: localized.get(field) or s.get(field)
    if lang == "kn":
        missing = LABEL["kn"]["missing"]
        level = "ಕೇಂದ್ರ ಸರ್ಕಾರದ ಯೋಜನೆ" if s["level"] == "central" else "ಕರ್ನಾಟಕ ರಾಜ್ಯ ಸರ್ಕಾರದ ಯೋಜನೆ"
        lines = [
            _name(s, lang),
            level,
            f"ಸಾರಾಂಶ: {value('summary') or missing}",
            f"ಇಲಾಖೆ: {value('department') or missing}",
            f"{LABEL['kn']['benefits']}: {value('benefits') or missing}",
            f"{LABEL['kn']['eligibility']}: {value('eligibility') or missing}",
            f"{LABEL['kn']['how_to_apply']}: {value('how_to_apply') or missing}",
            f"{LABEL['kn']['documents']}: {value('documents') or missing}",
            f"{LABEL['kn']['helpline']}: {value('helpline') or missing}",
            f"{LABEL['kn']['official']}: {s.get('official_url') or missing}",
            f"ಮೂಲ: {value('source_name') or s.get('source_name')}",
            f"ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ: {s.get('last_checked')}",
        ]
    else:
        missing = "This detail is not in our verified data."
        level = "Central government scheme" if s["level"] == "central" else "Karnataka state government scheme"
        lines = [
            s["name_en"],
            level,
            f"Summary: {s.get('summary') or missing}",
            f"Department: {s.get('department') or missing}",
            f"Benefits: {s.get('benefits') or missing}",
            f"Who can apply: {s.get('eligibility') or missing}",
            f"How to apply: {s.get('how_to_apply') or missing}",
            f"Documents needed: {s.get('documents') or missing}",
            f"Helpline: {s.get('helpline') or missing}",
            f"Official website: {s.get('official_url') or missing}",
            f"Source: {s.get('source_name')}",
            f"Checked on: {s.get('last_checked')}",
        ]
    return ". ".join(lines)


def list_answer(rows: list[dict], lang: Lang) -> str:
    head = "ಈ ಯೋಜನೆಗಳು ನಿಮ್ಮ ಪ್ರಶ್ನೆಗೆ ಸಂಬಂಧಿಸಿವೆ. ಹೆಸರನ್ನು ಹೇಳಿ ಮತ್ತಷ್ಟು ವಿವರ ಕೇಳಿ:" if lang == "kn" else \
        "These schemes match your question. Ask about any one by name for full details:"
    lines = [
        f"• {_name(s, lang)}: "
        f"{((s.get('translations_kn') or load_kannada().get(s.get('id'), {})).get('summary') if lang == 'kn' else None) or s.get('summary') or ''}".rstrip(": ")
        for s in rows[:3]
    ]
    return head + "\n" + "\n".join(lines)


def citation_date(s: dict) -> date:
    v = s.get("last_checked")
    return v if isinstance(v, date) else datetime.fromisoformat(str(v)).date()
