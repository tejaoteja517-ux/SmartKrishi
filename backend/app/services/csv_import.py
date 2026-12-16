"""Import mandi price CSVs (Agmarknet-style or similar) into market_records.

Header names are matched flexibly (case, spaces, underscores, common synonyms), so
exports from Agmarknet, data.gov.in and state portals work without editing.
Prices are expected in Rs per quintal. An arrivals column is read as quintals
unless its header says tonnes.
"""

import csv
import io
import re
from datetime import date, datetime
from typing import Optional

from ..models import RecordIn
from .gazetteer import MARKETS, canonical_commodity, canonical_market

SYNONYMS: dict[str, list[str]] = {
    "state": ["state", "state_name"],
    "district": ["district", "district_name"],
    "market": ["market", "market_name", "apmc", "mandi", "mandi_name", "market_center", "yard"],
    "commodity": ["commodity", "commodity_name", "crop", "crop_name", "item"],
    "variety": ["variety", "variety_name"],
    "date": ["arrival_date", "date", "price_date", "reported_date", "report_date", "record_date"],
    "min_price": ["min_price", "minimum_price", "min", "min_price_rs_quintal", "min_price_rs/quintal"],
    "max_price": ["max_price", "maximum_price", "max", "max_price_rs_quintal", "max_price_rs/quintal"],
    "modal_price": ["modal_price", "modal", "model_price", "modal_price_rs_quintal", "modal_price_rs/quintal", "avg_price"],
    "arrival": ["arrivals", "arrival", "arrival_qty", "arrivals_in_qtl", "arrivals_in_quintals", "arrivals_tonnes", "arrival_quantity"],
}
DATE_FORMATS = ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d-%b-%Y", "%d %b %Y", "%d/%m/%y", "%m/%d/%Y"]


def _norm(h: str) -> str:
    return re.sub(r"[^a-z0-9/]+", "_", h.strip().lower().replace("﻿", "")).strip("_")


def map_columns(headers: list[str]) -> dict[str, str]:
    """field -> original header name."""
    normed = {_norm(h): h for h in headers}
    out = {}
    for field, names in SYNONYMS.items():
        for n in names:
            if n in normed:
                out[field] = normed[n]
                break
    return out


def parse_date(v: str) -> Optional[date]:
    v = (v or "").strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    return None


def _num(v) -> Optional[float]:
    try:
        f = float(str(v).replace(",", "").strip())
        return f if f > 0 else None
    except (TypeError, ValueError):
        return None


def parse_csv(data: bytes, source_name: str = "CSV import", verified: bool = True, only_state: Optional[str] = "Karnataka"):
    """Return (records, report). Bad rows are rejected with a reason, never stored."""
    text = data.decode("utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    headers = reader.fieldnames or []
    cols = map_columns(headers)

    report = {"rows": 0, "price_records": 0, "arrival_records": 0, "rejected": 0, "skipped_other_state": 0,
              "columns_used": cols, "columns_ignored": [h for h in headers if h not in cols.values()],
              "problems": [], "date_min": None, "date_max": None}
    missing = [f for f in ("market", "commodity", "date", "modal_price") if f not in cols]
    if missing:
        report["problems"].append(f"Missing required column(s): {', '.join(missing)}. Found: {', '.join(headers)}")
        return [], report

    tonnes = "tonne" in _norm(cols.get("arrival", ""))
    records: list[RecordIn] = []
    seen_price: dict[tuple, int] = {}

    def reject(n: int, why: str):
        report["rejected"] += 1
        if len(report["problems"]) < 15:
            report["problems"].append(f"Row {n}: {why}")

    for n, row in enumerate(reader, start=2):
        report["rows"] += 1
        g = lambda f: (row.get(cols[f]) or "").strip() if f in cols else ""
        if only_state and "state" in cols and g("state") and g("state").lower() != only_state.lower():
            report["skipped_other_state"] += 1
            continue
        d = parse_date(g("date"))
        if not d:
            reject(n, f"unreadable date '{g('date')}'")
            continue
        modal = _num(g("modal_price"))
        lo, hi = _num(g("min_price")), _num(g("max_price"))
        if not g("market") or not g("commodity"):
            reject(n, "missing market or commodity")
            continue
        if not modal:
            reject(n, "missing or zero modal price")
            continue
        lo, hi = lo or modal, hi or modal
        if not (lo <= modal <= hi):
            reject(n, f"modal price {modal:g} outside min {lo:g} and max {hi:g}")
            continue
        market = canonical_market(g("market"))
        crop = canonical_commodity(g("commodity"))
        district = g("district") or (MARKETS[market][1] if market in MARKETS else None)
        variety = g("variety") or None
        key = (market, crop, variety or "", d)
        if key in seen_price:  # duplicate line in the same file: keep the first
            reject(n, "duplicate of an earlier row (same market, crop, variety, date)")
            continue
        seen_price[key] = n
        records.append(RecordIn(record_type="price", commodity=crop, market=market, district=district,
                                variety=variety, min_price=lo, max_price=hi, modal_price=modal, record_date=d,
                                source_name=source_name, verified=verified))
        report["price_records"] += 1
        arr = _num(g("arrival"))
        if arr:
            qty = arr * 10 if tonnes else arr
            records.append(RecordIn(record_type="arrival", commodity=crop, market=market, district=district,
                                    arrival_qty=qty, record_date=d, source_name=source_name, verified=verified))
            report["arrival_records"] += 1
        for k in ("date_min", "date_max"):
            cur = report[k]
            if cur is None or (d < cur if k == "date_min" else d > cur):
                report[k] = d
    # JSON-friendly dates
    for k in ("date_min", "date_max"):
        report[k] = report[k].isoformat() if report[k] else None
    return records, report
