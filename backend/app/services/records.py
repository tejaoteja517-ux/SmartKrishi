"""Build, normalise and store market records (used by admin UI and ingestion)."""

from datetime import date, datetime, timezone

from ..db import get_supabase
from ..models import RecordIn
from .embeddings import embed_documents
from .gazetteer import MARKETS, canonical_commodity, canonical_market, commodity_kn, market_kn


CONFLICT = "record_type,market,commodity,variety,record_date,title"


def build_content(r: RecordIn) -> str:
    """Grounded text, in English with Kannada names, that is embedded and shown to the LLM."""
    ckn, mkn = commodity_kn(r.commodity), market_kn(r.market)
    crop = f"{r.commodity} ({ckn})" if ckn else (r.commodity or "")
    yard = f"{r.market} ({mkn})" if mkn else (r.market or "")
    d = r.record_date.isoformat()

    if r.record_type == "price":
        price_details = []
        if r.min_price is not None:
            price_details.append(f"minimum Rs {r.min_price}")
        if r.max_price is not None:
            price_details.append(f"maximum Rs {r.max_price}")
        if r.modal_price is not None:
            label = "modal" if r.min_price is not None or r.max_price is not None else "reported"
            price_details.append(f"{label} price Rs {r.modal_price}")
        unit = "kg" if r.price_unit == "Kg" else "quintal"
        return (
            f"Price of {crop}{' ' + r.variety if r.variety else ''} at {yard} APMC on {d}: "
            f"{', '.join(price_details)} per {unit}. Source: {r.source_name}."
        )
    if r.record_type == "arrival":
        return f"Arrival of {crop} at {yard} APMC on {d}: {r.arrival_qty} quintals. Source: {r.source_name}."
    if r.record_type == "auction":
        return f"Auction timing at {yard} APMC for {crop or 'all commodities'}: {r.auction_time} (as of {d}). Source: {r.source_name}."
    return f"Notice ({d}): {r.title or ''}. {r.body or ''} Source: {r.source_name}."


def to_row(r: RecordIn) -> dict:
    content = build_content(r)
    district = r.district or (MARKETS[r.market][1] if r.market in MARKETS else None)
    return {
        "record_type": r.record_type,
        "commodity": r.commodity,
        "market": r.market,
        "district": district,
        "variety": r.variety,
        "min_price": r.min_price,
        "max_price": r.max_price,
        "modal_price": r.modal_price,
        "price_unit": r.price_unit,
        "arrival_qty": r.arrival_qty,
        "auction_time": r.auction_time,
        "title": r.title,
        "content": content,
        "record_date": r.record_date.isoformat(),
        "source_name": r.source_name,
        "source_url": r.source_url,
        "verified": r.verified,
        "embedding": None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def upsert_records(records: list[RecordIn], embed_since: date | None = None, batch: int = 200) -> int:
    """Upsert records; the unique index makes re-ingestion idempotent.

    Rows dated on/after `embed_since` (default: all) get an embedding for the chatbot.
    Older rows are stored without one: the dashboard still uses them, and the chatbot
    never answers from data older than MAX_PRICE_AGE_DAYS anyway.
    """
    if not records:
        return 0
    sb = get_supabase()
    total = 0
    for i in range(0, len(records), batch):
        rows = [to_row(r) for r in records[i:i + batch]]
        for row in rows:
            row["variety"] = row["variety"] or ""
            row["title"] = row["title"] or ""
            row["market"] = row["market"] or ""
            row["commodity"] = row["commodity"] or ""
        emb = [row for row in rows if embed_since is None or date.fromisoformat(row["record_date"]) >= embed_since]
        plain = [row for row in rows if row not in emb]
        if emb:
            try:
                vectors = embed_documents([x["content"] for x in emb])
                for row, vec in zip(emb, vectors):
                    row["embedding"] = vec
            except Exception:
                # Native embedding packages can be blocked on managed Windows
                # hosts. Store text/filters first; retrieval has a direct fallback.
                pass
            sb.table("market_records").upsert(emb, on_conflict=CONFLICT).execute()
        if plain:
            sb.table("market_records").upsert(plain, on_conflict=CONFLICT).execute()
        total += len(rows)
    return total


def record_exists(record: RecordIn, exclude_id: int | None = None) -> bool:
    """Return true when the unique market-record key already exists."""
    q = (
        get_supabase()
        .table("market_records")
        .select("id")
        .eq("record_type", record.record_type)
        .eq("market", record.market or "")
        .eq("commodity", record.commodity or "")
        .eq("variety", record.variety or "")
        .eq("record_date", record.record_date.isoformat())
        .eq("title", record.title or "")
    )
    if exclude_id is not None:
        q = q.neq("id", exclude_id)
    return bool(q.limit(1).execute().data)


def update_record(record_id: int, record: RecordIn) -> None:
    """Update one existing record and regenerate its grounded content/embedding."""
    row = to_row(record)
    row["embedding"] = None
    try:
        row["embedding"] = embed_documents([row["content"]])[0]
    except Exception:
        # Text and metadata remain usable by the direct retrieval fallback.
        pass
    get_supabase().table("market_records").update(row).eq("id", record_id).execute()
