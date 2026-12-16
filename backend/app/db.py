from functools import lru_cache
import base64
import json

from supabase import Client, create_client

from .config import get_settings


def _is_service_role_key(key: str) -> bool:
    if key.startswith("sb_secret_"):
        return True
    try:
        payload_part = key.split(".")[1]
        payload_part += "=" * (-len(payload_part) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_part))
        return payload.get("role") == "service_role"
    except Exception:
        return False


@lru_cache
def get_supabase() -> Client:
    """Service-role client. Used only on the server (Data Layer access)."""
    s = get_settings()
    if not s.supabase_url:
        raise RuntimeError("SUPABASE_URL must be set")
    key = s.supabase_service_key
    if not _is_service_role_key(key):
        key = s.supabase_anon_key or key
    if not key:
        raise RuntimeError("SUPABASE_SERVICE_KEY or SUPABASE_ANON_KEY must be set")
    return create_client(s.supabase_url, key)


def get_service_supabase() -> Client:
    """Return a fresh service-role client without a user auth session."""
    s = get_settings()
    if not s.supabase_url:
        raise RuntimeError("SUPABASE_URL must be set")
    if not s.supabase_service_key or not _is_service_role_key(s.supabase_service_key):
        raise RuntimeError("SUPABASE_SERVICE_KEY must be a service-role key")
    return create_client(s.supabase_url, s.supabase_service_key)
