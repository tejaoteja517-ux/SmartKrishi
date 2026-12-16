"""Automated data ingestion: extract -> preprocess -> normalise -> validate -> embed -> store.

Pulls daily mandi prices for Karnataka from the Agmarknet dataset on data.gov.in
("Current daily price of various commodities from various markets (Mandi)").
"""

import logging
from datetime import date, datetime
from typing import Optional

import httpx

from ..config import get_settings
from ..db import get_supabase
from ..models import RecordIn
from .gazetteer import MARKETS, canonical_commodity, canonical_market
from .records import upsert_records

log = logging.getLogger("krishi.ingest")

RESOURCE_ID = "9ef84268-d588-465a-a308-a864a43d0070"
API_URL = f"https://api.data.gov.in/resource/{RESOURCE_ID}"
SOURCE_NAME = "Agmarknet"
SOURCE_URL = "https://agmarknet.gov.in"
AGMARKNET_API_BASE = "https://api.agmarknet.gov.in/v1/"
AGMARKNET_LASTWEEK_URL = f"{AGMARKNET_API_BASE}prices-and-arrivals/market-price/lastweek"
AGMARKNET_FILTERS_URL = f"{AGMARKNET_API_BASE}dashboard-filters/"
AGMARKNET_STATE_ID = 16
LASTWEEK_MARKETS = ("Bengaluru", "Chitradurga", "Davangere", "Hassan", "Shivamogga")
LASTWEEK_COMMODITIES = ("Groundnut", "Maize", "Onion", "Potato", "Ragi", "Tomato")
AGMARKNET_HEADERS = {
    "Origin": "https://agmarknet.gov.in",
    "Referer": "https://agmarknet.gov.in/home",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


def _num(v) -> Optional[float]:
    try:
        f = float(str(v).replace(",", "").strip())
        return f if f > 0 else None
    except (TypeError, ValueError):
        return None


def _date(v) -> Optional[date]:
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(str(v).strip(), fmt).date()
        except ValueError:
            continue
    return None


def normalise(row: dict) -> Optional[RecordIn]:
    """Preprocess + validate one raw API row. Returns None for unusable rows."""
    d = _date(row.get("arrival_date"))
    modal, lo, hi = _num(row.get("modal_price")), _num(row.get("min_price")), _num(row.get("max_price"))
    if not d or not modal or not row.get("commodity") or not row.get("market"):
        return None
    lo, hi = lo or modal, hi or modal
    if not (lo <= modal <= hi):  # inconsistent row: reject rather than store bad data
        return None
    return RecordIn(
        record_type="price",
        commodity=canonical_commodity(row["commodity"]),
        market=canonical_market(row["market"]),
        district=(row.get("district") or "").strip() or None,
        variety=(row.get("variety") or "").strip() or None,
        min_price=lo,
        max_price=hi,
        modal_price=modal,
        record_date=d,
        source_name=SOURCE_NAME,
        source_url=SOURCE_URL,
        verified=True,  # official government feed
    )


def fetch_agmarknet(limit: int = 500, state: str = "Karnataka") -> list[dict]:
    key = get_settings().datagov_api_key
    if not key:
        raise RuntimeError("DATAGOV_API_KEY is not configured")
    params = {"api-key": key, "format": "json", "limit": limit, "filters[state.keyword]": state}
    r = httpx.get(API_URL, params=params, timeout=60)
    r.raise_for_status()
    return r.json().get("records", [])


def normalise_agmarknet_lastweek(
    row: dict,
    market: str,
    commodity: str,
    district: str,
    source_url: str,
) -> list[RecordIn]:
    """Convert one official market/variety row into its reported daily prices."""
    raw_variety = (row.get("variety") or "").strip()
    variety = raw_variety.split(" - ", 1)[-1].strip() or None
    records = []
    for day, value in row.items():
        record_date = _date(day)
        if record_date is None:
            continue
        price = _num(value)
        if price is None:
            continue
        records.append(
            RecordIn(
                record_type="price",
                commodity=commodity,
                market=market,
                district=district,
                variety=variety,
                modal_price=price,
                record_date=record_date,
                source_name=SOURCE_NAME,
                source_url=source_url,
                verified=True,
            )
        )
    return records


def run_agmarknet_lastweek_ingestion() -> dict:
    """Import the official last-week prices for commonly asked supported entities."""
    with httpx.Client(headers=AGMARKNET_HEADERS, timeout=30) as client:
        filters_response = client.get(
            AGMARKNET_FILTERS_URL,
            params={"dashboard_name": "marketwise_price_arrival"},
        )
        filters_response.raise_for_status()
        filters = filters_response.json().get("data", {})

        market_ids = {}
        for item in filters.get("market_data", []):
            if str(item.get("state_id")) != str(AGMARKNET_STATE_ID):
                continue
            raw_name = item.get("mkt_name", "").strip()
            name = raw_name[:-5].strip() if raw_name.lower().endswith(" apmc") else raw_name
            canonical = canonical_market(name)
            if canonical in LASTWEEK_MARKETS:
                market_ids[canonical] = item["id"]

        commodity_ids = {}
        for item in filters.get("cmdt_data", []):
            canonical = canonical_commodity(item.get("cmdt_name"))
            if canonical in LASTWEEK_COMMODITIES:
                commodity_ids[canonical] = item["cmdt_id"]

        missing = [
            f"market {name}" for name in LASTWEEK_MARKETS if name not in market_ids
        ] + [
            f"commodity {name}" for name in LASTWEEK_COMMODITIES if name not in commodity_ids
        ]
        if missing:
            raise RuntimeError(
                "Agmarknet filter catalog is missing supported " + ", ".join(missing)
            )

        records = []
        fetched_rows = 0
        for market in LASTWEEK_MARKETS:
            district = MARKETS[market][1]
            for commodity in LASTWEEK_COMMODITIES:
                response = client.get(
                    AGMARKNET_LASTWEEK_URL,
                    params={
                        "marketId": market_ids[market],
                        "stateId": AGMARKNET_STATE_ID,
                        "commodityId": commodity_ids[commodity],
                        "includeExcel": "false",
                    },
                )
                response.raise_for_status()
                payload = response.json()
                if payload.get("success") is False:
                    raise RuntimeError(
                        f"Agmarknet rejected {market}/{commodity}: {payload.get('message', 'unknown error')}"
                    )
                rows = payload.get("data")
                if not isinstance(rows, list):
                    raise RuntimeError(f"Agmarknet returned invalid data for {market}/{commodity}")
                fetched_rows += len(rows)
                for row in rows:
                    records.extend(
                        normalise_agmarknet_lastweek(
                            row,
                            market,
                            commodity,
                            district,
                            str(response.url),
                        )
                    )

    stored = upsert_records(records)
    dates = [record.record_date for record in records]
    return {
        "fetched": fetched_rows,
        "valid": len(records),
        "stored": stored,
        "markets": list(LASTWEEK_MARKETS),
        "commodities": list(LASTWEEK_COMMODITIES),
        "date_range": [min(dates).isoformat(), max(dates).isoformat()] if dates else None,
    }


def run_agmarknet_ingestion(limit: int = 500) -> dict:
    raw = fetch_agmarknet(limit)
    records = [rec for rec in (normalise(x) for x in raw) if rec]
    stored = upsert_records(records)
    get_supabase().table("data_sources").update(
        {"last_synced_at": datetime.utcnow().isoformat()}
    ).eq("name", SOURCE_NAME).execute()
    return {"fetched": len(raw), "valid": len(records), "stored": stored, "rejected": len(raw) - len(records)}
