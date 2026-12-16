import asyncio
import time
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app import deps
from app.farmer_sessions import SESSION_SECONDS, issue_token, verify_token
from app.models import FarmerAccessIn, Profile
from app.routers import auth, dashboard as dashboard_router


def test_farmer_access_saves_normalized_phone_without_exposing_it(monkeypatch):
    saved = {}

    class Query:
        def upsert(self, values, on_conflict):
            saved.update(values)
            assert on_conflict == "phone"
            return self

        def execute(self):
            return SimpleNamespace(data=[{"id": "farmer-id"}])

    class Client:
        def table(self, name):
            assert name == "farmers"
            return Query()

    monkeypatch.setattr(auth, "validate_configuration", lambda: None)
    monkeypatch.setattr(auth, "issue_token", lambda farmer_id: f"farmer-token:{farmer_id}")
    monkeypatch.setattr(auth, "get_service_supabase", lambda: Client())
    body = FarmerAccessIn(
        full_name=" Ramesh ",
        district=" Mandya ",
        phone="+91 98765-43210",
        preferred_language="kn",
    )

    result = auth.farmer_access(body)

    assert saved["phone"] == "+919876543210"
    assert result.access_token == "farmer-token:farmer-id"
    assert result.profile.full_name == "Ramesh"
    assert result.profile.district == "Mandya"
    assert "phone" not in result.profile.model_dump()


@pytest.mark.parametrize("phone", ["1234567890", "5123456789", "abc9876543210"])
def test_farmer_access_rejects_invalid_phone(phone):
    with pytest.raises(ValueError):
        FarmerAccessIn(full_name="Ramesh", district="Mandya", phone=phone)


def test_farmer_session_token_rejects_tampering_and_expiration(monkeypatch):
    monkeypatch.setattr(
        "app.farmer_sessions.get_settings",
        lambda: SimpleNamespace(farmer_session_secret="s" * 40),
    )
    issued_at = time.time()
    token = issue_token("farmer-id")
    assert verify_token(token) == "farmer-id"
    assert verify_token(token + "bad") is None

    monkeypatch.setattr(
        "app.farmer_sessions.time.time",
        lambda: issued_at + SESSION_SECONDS + 1,
    )
    assert verify_token(token) is None


def test_farmer_session_authentication_reads_current_database_profile(monkeypatch):
    monkeypatch.setattr(
        "app.farmer_sessions.get_settings",
        lambda: SimpleNamespace(farmer_session_secret="s" * 40),
    )
    token = issue_token("farmer-id")

    class Query:
        def select(self, *_args):
            return self

        def eq(self, *_args):
            return self

        def limit(self, _count):
            return self

        def execute(self):
            return SimpleNamespace(data=[{
                "id": "farmer-id",
                "full_name": "Ramesh",
                "district": "Mandya",
                "preferred_language": "kn",
            }])

    class Client:
        def table(self, name):
            assert name == "farmers"
            return Query()

    monkeypatch.setattr(deps, "get_service_supabase", lambda: Client())
    user = deps.get_current_user(
        HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    )

    assert user == Profile(id="farmer-id", full_name="Ramesh", district="Mandya")


def test_farmer_cannot_override_dashboard_district():
    with pytest.raises(HTTPException) as exc:
        asyncio.run(dashboard_router.summary(
            "Tomato",
            district="Mysuru",
            user=Profile(id="farmer-id", district="Mandya"),
        ))

    assert exc.value.status_code == 403


def test_farmer_dashboard_options_are_requested_for_profile_district(monkeypatch):
    seen = []
    monkeypatch.setattr(
        dashboard_router.dashboard,
        "fetch_options",
        lambda district: seen.append(district) or {"districts": []},
    )
    result = asyncio.run(dashboard_router.options(
        Profile(id="farmer-id", district="Mandya")
    ))

    assert result == {"districts": []}
    assert seen == ["Mandya"]
