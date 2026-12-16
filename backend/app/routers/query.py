"""Query Processing: text and voice questions."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from ..db import get_supabase
from ..deps import get_current_user
from ..models import Lang, Profile, QueryIn, QueryOut
from ..services import pipeline, speech

router = APIRouter(prefix="/api/query", tags=["query"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024


def _log(user: Profile, question: str, out: QueryOut) -> None:
    try:
        get_supabase().table("query_logs").insert(
            {
                "user_id": user.id,
                "question": question,
                "language": out.language,
                "intent": out.intent,
                "answered": out.answered,
                "reason": out.reason,
            }
        ).execute()
    except Exception:  # logging must never break an answer
        pass


@router.post("", response_model=QueryOut)
async def ask_text(body: QueryIn, user: Profile = Depends(get_current_user)):
    out = await run_in_threadpool(
        pipeline.answer_question,
        body.question,
        body.language or user.preferred_language,
        body.want_audio,
        None,
        user.district,
    )
    _log(user, body.question, out)
    return out


@router.post("/voice", response_model=QueryOut)
async def ask_voice(
    audio: UploadFile = File(...),
    language: Lang = Form("kn"),
    want_audio: bool = Form(True),
    user: Profile = Depends(get_current_user),
):
    data = await audio.read()
    if not data:
        raise HTTPException(400, "Empty audio")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio too large (max 10 MB)")

    # 3. Speech to text
    try:
        text = await run_in_threadpool(speech.transcribe, data, audio.filename or "voice.webm", language)
    except Exception:
        raise HTTPException(502, "Speech recognition failed. Please try again or type your question.")
    if len(text) < 2:
        raise HTTPException(422, "Could not understand the audio. Please try again.")

    out = await run_in_threadpool(
        pipeline.answer_question, text, language, want_audio, text, user.district
    )
    _log(user, text, out)
    return out


@router.post("/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    language: Lang = Form("kn"),
    user: Profile = Depends(get_current_user),
):
    """Transcribe audio to editable text; the farmer sends it through the normal assistant endpoint."""
    data = await audio.read()
    if not data:
        raise HTTPException(400, "Empty audio")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio too large (max 10 MB)")
    try:
        text = await run_in_threadpool(speech.transcribe, data, audio.filename or "voice.webm", language)
    except Exception:
        raise HTTPException(502, "Speech recognition failed. Please try again or type your question.")
    if len(text) < 2:
        raise HTTPException(422, "Could not understand the audio. Please try again.")
    return {"transcript": text}
