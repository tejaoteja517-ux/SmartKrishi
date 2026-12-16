"""Government schemes for farmers (verified records only)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from ..db import get_supabase
from ..deps import get_current_user
from ..models import Lang
from ..services import schemes, speech
from ..services.schemes import localize_scheme

router = APIRouter(prefix="/api/schemes", tags=["schemes"], dependencies=[Depends(get_current_user)])

COLS = ("id,level,state,category,name_en,name_kn,department,summary,benefits,eligibility,how_to_apply,"
        "documents,helpline,official_url,source_name,source_url,last_checked")


@router.get("")
def list_schemes(level: Optional[str] = None):
    try:
        q = get_supabase().table("schemes").select(COLS).eq("verified", True)
        if level in ("central", "state"):
            q = q.eq("level", level)
        rows = q.order("level").order("name_en").execute().data or []
        return [localize_scheme(row) for row in rows]
    except Exception:
        return []


@router.get("/{scheme_id}")
def get_scheme(scheme_id: str):
    try:
        rows = get_supabase().table("schemes").select(COLS).eq("id", scheme_id).eq("verified", True).limit(1).execute().data
    except Exception:
        rows = []
    if not rows:
        raise HTTPException(404, "Scheme not found")
    return localize_scheme(rows[0])


@router.post("/{scheme_id}/audio")
async def scheme_audio(scheme_id: str, language: Lang = "kn"):
    scheme = schemes.get_scheme(scheme_id)
    if not scheme or not scheme.get("verified"):
        raise HTTPException(404, "Verified scheme not found")
    text = schemes.speech_text(scheme, language)
    audio = await run_in_threadpool(speech.synthesize, text, language)
    if not audio:
        raise HTTPException(502, "Speech audio could not be generated. Please try again.")
    return {"audio_base64": audio}
