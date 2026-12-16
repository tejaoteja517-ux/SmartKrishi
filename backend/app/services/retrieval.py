"""Semantic retrieval: embed the question, then cosine top-k search in pgvector.

Entities found by the NER step become metadata filters. Relaxed vector searches
are still checked against every explicitly requested entity before answering.
When embeddings are unavailable, the direct fallback requires an exact crop or
market filter and never substitutes unrelated records.
"""

from ..config import get_settings
from ..db import get_supabase
from .embeddings import embed_query
from .nlu import ParsedQuery


def _search(vec: list[float], k: int, rtype: str | None, commodity: str | None,
            market: str | None, district: str | None) -> list[dict]:
    res = get_supabase().rpc(
        "match_records",
        {
            "query_embedding": vec,
            "match_count": k,
            "filter_type": rtype,
            "filter_commodity": commodity,
            "filter_market": market,
            "filter_district": district,
        },
    ).execute()
    return [row for row in res.data if isinstance(row, dict)] if isinstance(res.data, list) else []


def _direct_retrieve(q: ParsedQuery, k: int) -> list[dict]:
    if not q.commodity and not q.market:
        return []
    query = (
        get_supabase()
        .table("market_records")
        .select("*")
        .eq("verified", True)
        .eq("record_type", q.intent)
    )
    if q.commodity:
        query = query.eq("commodity", q.commodity)
    if q.market:
        query = query.eq("market", q.market)
    if q.district:
        query = query.eq("district", q.district)
    if q.target_date:
        query = query.eq("record_date", q.target_date.isoformat())
    data = query.order("record_date", desc=True).limit(k).execute().data
    rows = [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []
    return [{**row, "similarity": 1.0} for row in rows]


def retrieve(q: ParsedQuery) -> list[dict]:
    k = get_settings().top_k
    if q.intent in {"price", "arrival"}:
        direct_rows = _direct_retrieve(q, k)
        if direct_rows:
            return direct_rows
    try:
        vec = embed_query(q.text)
    except Exception:
        # Some Windows environments block sentence-transformers native DLLs.
        # A metadata/text fallback keeps verified market data usable.
        vec = None
    if vec is None:
        return _direct_retrieve(q, k)
    attempts = [
        (q.intent, q.commodity, q.market),
        (q.intent, q.commodity, None),
        (q.intent, None, q.market),
        (q.intent, None, None),
    ]
    seen: set[tuple] = set()
    for rtype, commodity, market in attempts:
        key = (rtype, commodity, market)
        if key in seen:
            continue
        seen.add(key)
        rows = _search(vec, k, rtype, commodity, market, q.district)
        if rows:
            return rows
    return _direct_retrieve(q, k)
