"""Farmer dashboard: filter options and recent-days market summary."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from ..deps import get_current_user
from ..models import Profile
from ..services import dashboard

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(get_current_user)])


@router.get("/options")
async def options(user: Profile = Depends(get_current_user)):
    district = user.district if user.role == "farmer" else None
    if user.role == "farmer" and not district:
        raise HTTPException(403, "Set a district on your farmer profile to view local data")
    return await run_in_threadpool(dashboard.fetch_options, district)


@router.get("/summary")
async def summary(crop: str, district: Optional[str] = None, market: Optional[str] = None,
                  end: Optional[date] = None, days: int = 7,
                  user: Profile = Depends(get_current_user)):
    if not crop:
        raise HTTPException(400, "crop is required")
    if user.role == "farmer":
        if not user.district:
            raise HTTPException(403, "Set a district on your farmer profile to view local data")
        if district and district.casefold() != user.district.casefold():
            raise HTTPException(403, "Farmers can only view dashboard data for their registered district")
        district = user.district
    return await run_in_threadpool(dashboard.summary, crop, district or None, market or None, end, days)
