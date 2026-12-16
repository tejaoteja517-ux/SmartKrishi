from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models import AdminRegisterIn, LoginIn, Profile
from app.routers import auth


class FakeAuth:
    def sign_up(self, _data):
        return SimpleNamespace(
            user=SimpleNamespace(id="admin-user-id"),
            session=SimpleNamespace(access_token="access", refresh_token="refresh"),
        )


class FakeProfileQuery:
    def __init__(self, calls):
        self.calls = calls

    def upsert(self, payload, on_conflict):
        self.calls.append((payload, on_conflict))
        return self

    def execute(self):
        return SimpleNamespace(data=[{"id": "admin-user-id"}])


class FakeServiceClient:
    def __init__(self, calls):
        self.calls = calls
        self.auth = FakeAuth()

    def table(self, name):
        assert name == "profiles"
        return FakeProfileQuery(self.calls)


def test_admin_registration_uses_fresh_service_client(monkeypatch):
    calls = []

    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(admin_registration_secret="private-code"),
    )
    monkeypatch.setattr(auth, "get_service_supabase", lambda: FakeServiceClient(calls))

    result = auth.register_admin(
        AdminRegisterIn(
            email="admin@example.test",
            password="password123",
            full_name="Admin",
            registration_secret="private-code",
        )
    )

    assert result.profile.role == "admin"
    assert calls[0][0]["role"] == "admin"
    assert calls[0][1] == "id"


def test_admin_registration_rejects_wrong_code(monkeypatch):
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: SimpleNamespace(admin_registration_secret="private-code"),
    )
    with pytest.raises(HTTPException) as exc:
        auth.register_admin(
            AdminRegisterIn(
                email="admin@example.test",
                password="password123",
                full_name="Admin",
                registration_secret="wrong-code",
            )
        )
    assert exc.value.status_code == 403


def test_login_uses_fresh_service_client(monkeypatch):
    calls = []

    class FakeAuth:
        def sign_in_with_password(self, payload):
            calls.append(payload)
            return SimpleNamespace(
                session=SimpleNamespace(access_token="access", refresh_token="refresh"),
                user=SimpleNamespace(id="admin-user-id"),
            )

    class FakeClient:
        auth = FakeAuth()

    monkeypatch.setattr(auth, "get_service_supabase", lambda: FakeClient())
    monkeypatch.setattr(auth, "_profile", lambda user_id: Profile(id=user_id, role="admin"))

    result = auth.login(LoginIn(email="admin@example.test", password="password123"))
    assert result.access_token == "access"
    assert calls == [{"email": "admin@example.test", "password": "password123"}]
