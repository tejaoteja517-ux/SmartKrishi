"""Short-lived signed session tokens for explicitly unverified demo farmer access."""

import base64
import hashlib
import hmac
import json
import time

from .config import get_settings

TOKEN_PREFIX = "farmer."
SESSION_SECONDS = 7 * 24 * 60 * 60


def _secret() -> bytes:
    secret = get_settings().farmer_session_secret
    if len(secret) < 32:
        raise RuntimeError("FARMER_SESSION_SECRET must contain at least 32 characters")
    return secret.encode("utf-8")


def validate_configuration() -> None:
    _secret()


def issue_token(farmer_id: str) -> str:
    payload = json.dumps(
        {"sub": farmer_id, "exp": int(time.time()) + SESSION_SECONDS},
        separators=(",", ":"),
    ).encode("utf-8")
    encoded = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    signature = hmac.new(_secret(), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{TOKEN_PREFIX}{encoded}.{signature}"


def verify_token(token: str) -> str | None:
    if not token.startswith(TOKEN_PREFIX):
        return None
    try:
        encoded, signature = token[len(TOKEN_PREFIX):].split(".", 1)
        expected = hmac.new(_secret(), encoded.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        claims = json.loads(payload)
        if not isinstance(claims.get("sub"), str) or claims.get("exp", 0) <= int(time.time()):
            return None
        return claims["sub"]
    except (ValueError, TypeError, json.JSONDecodeError, RuntimeError):
        return None
