"""Farmer dashboard: filter options and a last-few-days summary for a crop.

`build_options` and `aggregate` are pure functions over plain dicts, so they are
tested without a database. `fetch_*` helpers read from Supabase.
"""

from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import mean
from typing import Optional

from ..db import get_supabase

PAGE = 1000
MAX_PAGES = 20


def _d(v) -> date:
    return v if isinstance(v, date) else datetime.fromisoformat(str(v)).date()


# ---------------------------------------------------------------- options
def build_options(rows: list[dict]) -> dict:
    """Nest rows as district -> market -> [crops], plus per-crop date ranges."""
    tree: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    ranges: dict[str, dict] = {}
    for r in rows:
        district = r.get("district") or "Unknown"
        tree[district][r["market"]].append(r["commodity"])
        lo, hi = _d(r["min_date"]), _d(r["max_date"])
        cur = ranges.get(r["commodity"])
        ranges[r["commodity"]] = {
            "min": min(lo, cur["min"]) if cur else lo,
            "max": max(hi, cur["max"]) if cur else hi,
        }
    districts = [
        {"name": dn, "markets": [{"name": mn, "crops": sorted(set(cs))} for mn, cs in sorted(ms.items())]}
        for dn, ms in sorted(tree.items())
    ]
    crops = sorted(ranges)
    all_max = max((v["max"] for v in ranges.values()), default=None)
    return {
        "districts": districts,
        "crops": crops,
        "latest_date": all_max.isoformat() if all_max else None,
        "crop_dates": {c: {"min": v["min"].isoformat(), "max": v["max"].isoformat()} for c, v in ranges.items()},
    }


def fetch_options(district: Optional[str] = None) -> dict:
    try:
        rows = get_supabase().rpc(
            "dashboard_options", {"filter_district": district}
        ).execute().data or []
        return build_options(rows)
    except Exception:
        try:
            query = (get_supabase().table("market_records")
                     .select("district,market,commodity,record_date")
                     .eq("verified", True)
                     .in_("record_type", ["price", "arrival"]))
            if district:
                query = query.eq("district", district)
            rows = query.execute().data or []
            grouped = {}
            for row in rows:
                key = (row.get("district") or "Unknown", row.get("market") or "", row.get("commodity") or "")
                lohi = grouped.setdefault(key, [row["record_date"], row["record_date"]])
                lohi[0] = min(lohi[0], row["record_date"])
                lohi[1] = max(lohi[1], row["record_date"])
            fallback_rows = [
                {
                    "district": district,
                    "market": market,
                    "commodity": commodity,
                    "min_date": lohi[0],
                    "max_date": lohi[1],
                }
                for (district, market, commodity), lohi in grouped.items()
            ]
            return build_options(fallback_rows)
        except Exception:
            return {"districts": [], "crops": [], "latest_date": None, "crop_dates": {}}


# ---------------------------------------------------------------- summary
def _r(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(x, 1)


def aggregate(rows: list[dict], end: date, days: int) -> dict:
    """Summarise price and arrival rows for the `days` ending on `end` (inclusive)."""
    start = end - timedelta(days=days - 1)
    window = [d for d in (start + timedelta(days=i) for i in range(days))]
    by_date: dict[date, list[dict]] = defaultdict(list)
    arrivals: dict[tuple, float] = {}
    for r in rows:
        d = _d(r["record_date"])
        if not (start <= d <= end):
            continue
        if r["record_type"] == "price" and r.get("modal_price") is not None:
            by_date[d].append(r)
        if r.get("arrival_qty") is not None:
            # one figure per market, crop and day, even if several rows repeat it
            arrivals[(r["market"], r["commodity"], d)] = float(r["arrival_qty"])

    arrival_by_date: dict[date, float] = defaultdict(float)
    for (_, _, d), q in arrivals.items():
        arrival_by_date[d] += q

    series = []
    for d in window:
        rs = by_date.get(d, [])
        series.append({
            "date": d.isoformat(),
            "modal": _r(mean(float(r["modal_price"]) for r in rs)) if rs else None,
            "min": _r(mean(float(r["min_price"]) for r in rs if r.get("min_price") is not None)) if any(r.get("min_price") is not None for r in rs) else None,
            "max": _r(mean(float(r["max_price"]) for r in rs if r.get("max_price") is not None)) if any(r.get("max_price") is not None for r in rs) else None,
            "arrival": _r(arrival_by_date[d]) if d in arrival_by_date else None,
            "markets": len({r["market"] for r in rs}),
            "unit": (rs[0].get("price_unit") or "Quintal") if rs else None,
        })

    priced = [s for s in series if s["modal"] is not None]
    latest = None
    if priced:
        cur = priced[-1]
        prev = priced[-2] if len(priced) > 1 else None
        change = None if not prev else round(cur["modal"] - prev["modal"], 1)
        latest = {
            "date": cur["date"], "modal": cur["modal"], "min": cur["min"], "max": cur["max"],
            "arrival": cur["arrival"], "prev_date": prev["date"] if prev else None,
            "unit": cur["unit"],
            "change": change,
            "change_pct": round(change / prev["modal"] * 100, 1) if prev and prev["modal"] else None,
            "days_old": (end - _d(cur["date"])).days,
        }

    # latest price per market (in the filter) for comparison between APMCs
    latest_by_market: dict[str, dict] = {}
    for d in sorted(by_date):
        for r in by_date[d]:
            latest_by_market[r["market"]] = r
    markets = sorted(
        ({"market": m, "district": r.get("district"), "date": _d(r["record_date"]).isoformat(),
          "modal": float(r["modal_price"]), "min": r.get("min_price"), "max": r.get("max_price"),
          "unit": r.get("price_unit") or "Quintal"}
         for m, r in latest_by_market.items()),
        key=lambda x: -x["modal"],
    )

    table = sorted(
        ({"date": _d(r["record_date"]).isoformat(), "market": r["market"], "variety": r.get("variety") or "",
          "min": r.get("min_price"), "max": r.get("max_price"), "modal": r.get("modal_price"),
          "unit": r.get("price_unit") or "Quintal"}
         for d in by_date for r in by_date[d]),
        key=lambda x: (x["date"], x["market"]), reverse=True,
    )[:200]

    return {
        "start_date": start.isoformat(), "end_date": end.isoformat(), "days": days,
        "series": series, "latest": latest, "markets": markets, "table": table,
        "has_data": bool(priced),
    }


def fetch_rows(crop: str, start: date, end: date, district: Optional[str], market: Optional[str]) -> list[dict]:
    cols = "record_type,commodity,market,district,variety,min_price,max_price,modal_price,price_unit,arrival_qty,record_date"
    out: list[dict] = []
    try:
        for page in range(MAX_PAGES):
            q = (get_supabase().table("market_records").select(cols)
                 .in_("record_type", ["price", "arrival"]).eq("verified", True).eq("commodity", crop)
                 .gte("record_date", start.isoformat()).lte("record_date", end.isoformat()))
            if district:
                q = q.eq("district", district)
            if market:
                q = q.eq("market", market)
            chunk = q.order("record_date").range(page * PAGE, page * PAGE + PAGE - 1).execute().data or []
            out += chunk
            if len(chunk) < PAGE:
                break
    except Exception:
        return []
    return out


def latest_date(crop: str, district: Optional[str], market: Optional[str]) -> Optional[date]:
    try:
        q = (get_supabase().table("market_records").select("record_date")
             .in_("record_type", ["price"]).eq("verified", True).eq("commodity", crop))
        if district:
            q = q.eq("district", district)
        if market:
            q = q.eq("market", market)
        rows = q.order("record_date", desc=True).limit(1).execute().data
        return _d(rows[0]["record_date"]) if rows else None
    except Exception:
        return None


def summary(crop: str, district: Optional[str], market: Optional[str], end: Optional[date], days: int) -> dict:
    days = max(1, min(days, 31))
    end = end or latest_date(crop, district, market)
    if end is None:
        return aggregate([], date.today(), days)
    rows = fetch_rows(crop, end - timedelta(days=days - 1), end, district, market)
    return aggregate(rows, end, days)
