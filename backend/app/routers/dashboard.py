"""Farmer dashboard: filter options and recent-days market summary."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from ..deps import get_current_user
from ..services import dashboard

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(get_current_user)])


@router.get("/options")
async def options():
    return await run_in_threadpool(dashboard.fetch_options)


@router.get("/summary")
async def summary(crop: str, district: Optional[str] = None, market: Optional[str] = None,
                  end: Optional[date] = None, days: int = 7):
    if not crop:
        raise HTTPException(400, "crop is required")
    return await run_in_threadpool(dashboard.summary, crop, district or None, market or None, end, days)
