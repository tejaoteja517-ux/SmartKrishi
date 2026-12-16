"""Authentication Service: farmer registration and login (Supabase Auth, JWT)."""

from datetime import datetime, timezone
from secrets import compare_digest

from fastapi import APIRouter, Depends, HTTPException

from ..config import get_settings
from ..db import get_service_supabase, get_supabase
from ..deps import get_current_user
from ..farmer_sessions import issue_token, validate_configuration
from ..models import AdminRegisterIn, FarmerAccessIn, LoginIn, Profile, RegisterIn, TokenOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/farmer/access", response_model=TokenOut)
def farmer_access(body: FarmerAccessIn):
    try:
        validate_configuration()
    except RuntimeError as e:
        raise HTTPException(503, str(e))

    try:
        rows = (
            get_service_supabase()
            .table("farmers")
            .upsert(
                {
                    "full_name": body.full_name,
                    "district": body.district,
                    "phone": body.phone,
                    "preferred_language": body.preferred_language,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
                on_conflict="phone",
            )
            .execute()
            .data
        )
    except Exception as e:
        raise HTTPException(503, f"Farmer access is unavailable: {e}")
    if not rows or not isinstance(rows[0], dict) or not rows[0].get("id"):
        raise HTTPException(502, "Farmer profile was not saved")

    farmer_id = str(rows[0]["id"])
    return TokenOut(
        access_token=issue_token(farmer_id),
        profile=Profile(
            id=farmer_id,
            full_name=body.full_name,
            district=body.district,
            preferred_language=body.preferred_language,
        ),
    )


def _profile(user_id: str) -> Profile:
    try:
        rows = get_supabase().table("profiles").select("*").eq("id", user_id).limit(1).execute().data
        return Profile(**rows[0]) if rows else Profile(id=user_id)
    except Exception:
        # Authentication succeeded even if the profile row or table permissions
        # are temporarily unavailable. Never turn a valid login into HTTP 500.
        return Profile(id=user_id)


@router.post("/register", response_model=TokenOut)
def register(body: RegisterIn):
    sb = get_service_supabase()
    try:
        res = sb.auth.sign_up(
            {
                "email": body.email,
                "password": body.password,
                "options": {
                    "data": {
                        "full_name": body.full_name,
                        "district": body.district,
                        "preferred_language": body.preferred_language,
                    }
                },
            }
        )
    except Exception as e:
        raise HTTPException(400, f"Registration failed: {e}")
    if res.session is None:  # email confirmation is enabled in the Supabase project
        raise HTTPException(202, "Registered. Please confirm your email, then log in.")
    return TokenOut(
        access_token=res.session.access_token,
        refresh_token=res.session.refresh_token,
        profile=_profile(res.user.id),
    )


@router.post("/admin/register", response_model=TokenOut)
def register_admin(body: AdminRegisterIn):
    settings = get_settings()
    if not settings.admin_registration_secret:
        raise HTTPException(503, "Administrator registration is not configured")
    if not compare_digest(body.registration_secret, settings.admin_registration_secret):
        raise HTTPException(403, "Invalid administrator registration code")

    sb = get_service_supabase()
    try:
        res = sb.auth.sign_up(
            {
                "email": body.email,
                "password": body.password,
                "options": {
                    "data": {
                        "full_name": body.full_name,
                        "district": body.district,
                        "preferred_language": body.preferred_language,
                    }
                },
            }
        )
    except Exception as e:
        raise HTTPException(400, f"Administrator registration failed: {e}")

    if res.user is None:
        raise HTTPException(400, "Administrator registration did not return a user")

    try:
        get_service_supabase().table("profiles").upsert(
            {
                "id": res.user.id,
                "full_name": body.full_name,
                "district": body.district,
                "preferred_language": body.preferred_language,
                "role": "admin",
            },
            on_conflict="id",
        ).execute()
    except Exception as e:
        raise HTTPException(502, f"Administrator account created but role setup failed: {e}")

    if res.session is None:
        raise HTTPException(202, "Administrator registered. Please confirm your email, then log in.")
    return TokenOut(
        access_token=res.session.access_token,
        refresh_token=res.session.refresh_token,
        profile=Profile(
            id=res.user.id,
            full_name=body.full_name,
            district=body.district,
            preferred_language=body.preferred_language,
            role="admin",
        ),
    )


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn):
    try:
        res = get_service_supabase().auth.sign_in_with_password(
            {"email": body.email, "password": body.password}
        )
    except Exception:
        raise HTTPException(401, "Incorrect email or password")
    if res.session is None or res.user is None:
        raise HTTPException(401, "Incorrect email or password")
    return TokenOut(
        access_token=res.session.access_token,
        refresh_token=res.session.refresh_token,
        profile=_profile(res.user.id),
    )


@router.get("/me", response_model=Profile)
def me(user: Profile = Depends(get_current_user)):
    return user
