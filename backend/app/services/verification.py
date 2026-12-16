"""Verification Check: "Verified records found?"

Gate between retrieval and generation. Nothing reaches the LLM unless it is a
verified record, carries a source and an update date, is similar enough to the
question, and (for prices/arrivals) is fresh. Pure function: easy to unit test.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

from .nlu import ParsedQuery

PERISHABLE_INTENTS = {"price", "arrival"}


@dataclass
class Verification:
    ok: bool
    records: list[dict] = field(default_factory=list)
    reason: Optional[str] = None  # no_records | unverified | low_similarity | stale | wrong_entity | wrong_date


def _as_date(v) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return datetime.fromisoformat(str(v)).date()
    except ValueError:
        return None


def verify(
    records: list[dict],
    q: ParsedQuery,
    min_similarity: float,
    max_age_days: int,
    today: Optional[date] = None,
) -> Verification:
    today = today or date.today()
    if not records:
        return Verification(False, reason="no_records")

    good, reason = [], "unverified"
    for r in records:
        record_date = _as_date(r.get("record_date"))
        if not r.get("verified"):
            reason = "unverified"
            continue
        if not r.get("source_name") or record_date is None:
            reason = "unverified"
            continue
        if float(r.get("similarity", 0)) < min_similarity:
            reason = "low_similarity"
            continue
        if r.get("record_type") != q.intent:
            reason = "wrong_entity"
            continue
        # an explicitly requested crop must match, never a different crop
        if q.commodity and (r.get("commodity") or "").lower() != q.commodity.lower():
            reason = "wrong_entity"
            continue
        if q.market and (r.get("market") or "").lower() != q.market.lower():
            reason = "wrong_entity"
            continue
        if q.district and (r.get("district") or "").lower() != q.district.lower():
            reason = "wrong_entity"
            continue
        if q.target_date and record_date != q.target_date:
            reason = "wrong_date"
            continue
        if q.intent in PERISHABLE_INTENTS:
            age = (today - record_date).days
            if age > max_age_days:
                reason = "stale"
                continue
        good.append(r)

    if not good:
        return Verification(False, reason=reason)

    # newest first so the answer leads with the latest figure
    good.sort(key=lambda r: (_as_date(r["record_date"]) or date.min, r.get("similarity", 0)), reverse=True)
    return Verification(True, records=good)


def verify_schemes(rows: list[dict], min_similarity: float) -> Verification:
    """Schemes must be verified by an admin and similar enough; they do not go stale by days."""
    if not rows:
        return Verification(False, reason="no_records")
    good, reason = [], "unverified"
    for r in rows:
        if not r.get("verified") or not r.get("source_name") or _as_date(r.get("last_checked")) is None:
            reason = "unverified"
        elif float(r.get("similarity", 0)) < min_similarity:
            reason = "low_similarity"
        else:
            good.append(r)
    if not good:
        return Verification(False, reason=reason)
    good.sort(key=lambda r: r.get("similarity", 0), reverse=True)
    return Verification(True, records=good)
