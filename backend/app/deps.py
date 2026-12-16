from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import get_service_supabase, get_supabase
from .farmer_sessions import TOKEN_PREFIX, verify_token
from .models import Profile

bearer = HTTPBearer(auto_error=False)


def get_current_user(cred: HTTPAuthorizationCredentials = Depends(bearer)) -> Profile:
    """Validate the Supabase JWT and load the user's profile / role."""
    if cred is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    sb = get_service_supabase()
    if cred.credentials.startswith(TOKEN_PREFIX):
        farmer_id = verify_token(cred.credentials)
        if farmer_id is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired farmer session")
        try:
            rows = (
                sb.table("farmers")
                .select("id,full_name,district,preferred_language")
                .eq("id", farmer_id)
                .limit(1)
                .execute()
                .data
            )
        except Exception as e:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                f"Farmer session lookup failed: {e}",
            )
        if not rows:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Farmer session no longer exists")
        return Profile(**rows[0])
    try:
        user = sb.auth.get_user(cred.credentials).user
    except Exception:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    try:
        rows = sb.table("profiles").select("*").eq("id", user.id).limit(1).execute().data
    except Exception:
        return Profile(id=user.id)
    if not rows:
        return Profile(id=user.id)
    return Profile(**rows[0])


def require_admin(user: Profile = Depends(get_current_user)) -> Profile:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin access required")
    return user
