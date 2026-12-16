from app.models import LoginIn
from app.routers import auth


def test_profile_lookup_failure_falls_back(monkeypatch):
    class BrokenTable:
        def select(self, *_args, **_kwargs):
            return self

        def eq(self, *_args, **_kwargs):
            return self

        def limit(self, *_args, **_kwargs):
            return self

        def execute(self):
            raise RuntimeError("permission denied")

    class BrokenClient:
        def table(self, _name):
            return BrokenTable()

    monkeypatch.setattr(auth, "get_supabase", lambda: BrokenClient())
    profile = auth._profile("user-123")

    assert profile.id == "user-123"
    assert profile.role == "farmer"


def test_login_rejects_missing_session(monkeypatch):
    class EmptyAuth:
        def sign_in_with_password(self, _credentials):
            return type("Response", (), {"session": None, "user": None})()

    class Client:
        auth = EmptyAuth()

    monkeypatch.setattr(auth, "get_supabase", lambda: Client())

    from fastapi import HTTPException

    try:
        auth.login(LoginIn(email="test@example.com", password="badpass"))
        raise AssertionError("login should reject a missing session")
    except HTTPException as exc:
        assert exc.status_code == 401
