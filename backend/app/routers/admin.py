"""Admin Dashboard API: data source, record and user management."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from ..db import get_supabase
from ..deps import require_admin
from ..models import Profile, RecordIn, RoleIn, SchemeIn, SourceIn
from datetime import date, timedelta

from ..services import csv_import, ingestion, schemes
from ..services.records import record_exists, update_record, upsert_records

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

LIST_COLS = (
    "id,record_type,commodity,market,district,variety,min_price,max_price,modal_price,"
    "price_unit,arrival_qty,auction_time,title,record_date,source_name,verified,updated_at"
)


@router.get("/stats")
def stats():
    sb = get_supabase()

    def count(table: str, **eq) -> int:
        q = sb.table(table).select("id", count="exact", head=True)
        for k, v in eq.items():
            q = q.eq(k, v)
        return q.execute().count or 0

    recent = sb.table("query_logs").select("*").order("created_at", desc=True).limit(10).execute().data
    return {
        "records": count("market_records"),
        "verified_records": count("market_records", verified=True),
        "users": count("profiles") + count("farmers"),
        "queries": count("query_logs"),
        "unanswered_queries": count("query_logs", answered=False),
        "recent_queries": recent,
    }


# --- records -----------------------------------------------------------
@router.get("/records")
def list_records(
    record_type: Optional[str] = None,
    commodity: Optional[str] = None,
    market: Optional[str] = None,
    record_date: Optional[date] = None,
    limit: int = 100,
):
    q = get_supabase().table("market_records").select(LIST_COLS)
    if record_type:
        q = q.eq("record_type", record_type)
    if commodity:
        q = q.eq("commodity", commodity)
    if market:
        q = q.eq("market", market)
    if record_date:
        q = q.eq("record_date", record_date.isoformat())
    return q.order("record_date", desc=True).limit(min(limit, 500)).execute().data


@router.post("/records")
async def create_record(body: RecordIn):
    if record_exists(body):
        raise HTTPException(409, "A record already exists for this crop, market, date and variety")
    n = await run_in_threadpool(upsert_records, [body])
    return {"stored": n}


@router.patch("/records/{record_id}")
async def edit_record(record_id: int, body: RecordIn):
    if record_exists(body, exclude_id=record_id):
        raise HTTPException(409, "A record already exists for this crop, market, date and variety")
    await run_in_threadpool(update_record, record_id, body)
    return {"id": record_id, "updated": True}


@router.patch("/records/{record_id}/verify")
def set_verified(record_id: int, verified: bool = True):
    get_supabase().table("market_records").update({"verified": verified}).eq("id", record_id).execute()
    return {"id": record_id, "verified": verified}


@router.delete("/records/{record_id}")
def delete_record(record_id: int):
    get_supabase().table("market_records").delete().eq("id", record_id).execute()
    return {"deleted": record_id}


# --- data sources ------------------------------------------------------
@router.get("/sources")
def list_sources():
    return get_supabase().table("data_sources").select("*").order("name").execute().data


@router.post("/sources")
def create_source(body: SourceIn):
    return get_supabase().table("data_sources").insert(body.model_dump()).execute().data


@router.patch("/sources/{source_id}")
def update_source(source_id: int, body: SourceIn):
    return get_supabase().table("data_sources").update(body.model_dump()).eq("id", source_id).execute().data


@router.delete("/sources/{source_id}")
def delete_source(source_id: int):
    get_supabase().table("data_sources").delete().eq("id", source_id).execute()
    return {"deleted": source_id}


# --- ingestion ---------------------------------------------------------
@router.post("/ingest/agmarknet")
async def ingest_agmarknet():
    try:
        return await run_in_threadpool(ingestion.run_agmarknet_lastweek_ingestion)
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, f"Ingestion failed: {e}")


# --- users -------------------------------------------------------------
@router.get("/users")
def list_users():
    return (
        get_supabase()
        .table("profiles")
        .select("id,full_name,district,preferred_language,role,created_at")
        .order("created_at", desc=True)
        .limit(200)
        .execute()
        .data
    )


@router.patch("/users/{user_id}/role")
def set_role(user_id: str, body: RoleIn, admin: Profile = Depends(require_admin)):
    if user_id == admin.id and body.role != "admin":
        raise HTTPException(400, "You cannot remove your own admin role")
    get_supabase().table("profiles").update({"role": body.role}).eq("id", user_id).execute()
    return {"id": user_id, "role": body.role}


# --- CSV import --------------------------------------------------------
MAX_CSV_BYTES = 25 * 1024 * 1024


@router.post("/import/csv")
async def import_csv(
    file: UploadFile = File(...),
    source_name: str = Form("CSV import"),
    verified: bool = Form(True),
    dry_run: bool = Form(False),
    only_karnataka: bool = Form(True),
):
    """Upload a mandi price CSV. dry_run=true validates and reports without storing."""
    data = await file.read()
    if len(data) > MAX_CSV_BYTES:
        raise HTTPException(413, "CSV too large (max 25 MB)")
    records, report = await run_in_threadpool(
        csv_import.parse_csv, data, source_name, verified, "Karnataka" if only_karnataka else None
    )
    report["stored"] = 0
    if records and not dry_run:
        newest = max(r.record_date for r in records)
        # Embed only the last 14 days for the chatbot; older rows still feed the dashboard.
        report["stored"] = await run_in_threadpool(upsert_records, records, newest - timedelta(days=14))
    report["dry_run"] = dry_run
    return report


# --- schemes -----------------------------------------------------------
@router.get("/schemes")
def admin_list_schemes():
    cols = ("id,level,state,category,name_en,name_kn,department,summary,benefits,eligibility,how_to_apply,"
            "documents,helpline,official_url,source_name,source_url,last_checked,verified,review_notes,aliases")
    return get_supabase().table("schemes").select(cols).order("level").order("name_en").execute().data


@router.put("/schemes/{scheme_id}")
async def admin_save_scheme(scheme_id: str, body: SchemeIn):
    if body.id != scheme_id:
        raise HTTPException(400, "id in body must match the URL")
    data = body.model_dump(mode="json")
    n = await run_in_threadpool(schemes.upsert_schemes, [data])
    return {"stored": n}


@router.post("/schemes/load-seed")
async def admin_load_seed():
    """(Re)load the researched starter set from data/schemes_seed.json."""
    return {"stored": await run_in_threadpool(schemes.load_seed_into_db)}


@router.patch("/schemes/{scheme_id}/verify")
def admin_verify_scheme(scheme_id: str, verified: bool = True):
    get_supabase().table("schemes").update({"verified": verified}).eq("id", scheme_id).execute()
    return {"id": scheme_id, "verified": verified}
