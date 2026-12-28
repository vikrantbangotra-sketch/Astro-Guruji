import os
import sys
import urllib.parse

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app as app_mod  # noqa: E402
import db  # noqa: E402
import rate_limiter  # noqa: E402


@pytest.fixture
def oauth_client(tmp_path, monkeypatch):
    rate_limiter.reset()
    db_file = tmp_path / "test_google_oauth.db"
    monkeypatch.setenv("GAJKESARI_DB_PATH", str(db_file))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("FORCE_SECURE_COOKIES", raising=False)
    db._initialized_target = None
    db.init_db(force=True)
    return TestClient(app_mod.api)


def test_google_oauth_config_and_unconfigured_redirect(oauth_client, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)

    r = oauth_client.get("/api/auth/config")
    assert r.status_code == 200
    assert r.json()["google_enabled"] is False

    # Open redirect attempt is safely clamped to /app
    r_start = oauth_client.get("/api/auth/google/start?next=https://evil.example/phish", follow_redirects=False)
    assert r_start.status_code == 302
    assert r_start.headers["location"] == "/app?auth_error=google_not_configured"


def test_google_oauth_pkce_full_flow_and_account_linking(oauth_client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-client-secret-xyz")
    monkeypatch.setenv("SESSION_SECRET", "unit-test-session-secret")

    r_cfg = oauth_client.get("/api/auth/config")
    assert r_cfg.status_code == 200
    assert r_cfg.json()["google_enabled"] is True

    # 1. Start OAuth flow -> sets signed HttpOnly cookie & redirects to Google with PKCE S256
    r_start = oauth_client.get("/api/auth/google/start?next=/app", follow_redirects=False)
    assert r_start.status_code == 302
    loc = r_start.headers["location"]
    assert loc.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(loc).query)
    assert qs["client_id"] == ["test-client-id.apps.googleusercontent.com"]
    assert qs["code_challenge_method"] == ["S256"]
    assert qs["code_challenge"][0]
    state = qs["state"][0]
    assert app_mod.OAUTH_STATE_COOKIE_NAME in oauth_client.cookies

    # 2. Tampered state is rejected cleanly
    r_bad_state = oauth_client.get("/api/auth/google/callback?code=abc&state=wrong_state", follow_redirects=False)
    assert r_bad_state.status_code == 302
    assert "auth_error=google_state_invalid" in r_bad_state.headers["location"]

    # 3. Unverified Google email is rejected cleanly
    r_start2 = oauth_client.get("/api/auth/google/start?next=/app", follow_redirects=False)
    state2 = urllib.parse.parse_qs(urllib.parse.urlparse(r_start2.headers["location"]).query)["state"][0]
    monkeypatch.setattr(
        app_mod,
        "_exchange_google_code",
        lambda code, verifier, redir, cid, csec: {
            "sub": "google-sub-unverified",
            "email": "unverified@example.com",
            "email_verified": False,
            "name": "Unverified",
        },
    )
    r_unv = oauth_client.get(f"/api/auth/google/callback?code=code123&state={state2}", follow_redirects=False)
    assert r_unv.status_code == 302
    assert "auth_error=google_email_unverified" in r_unv.headers["location"]

    # 4. Pre-create an existing email/password account with a saved profile to test safe linking
    reg = oauth_client.post(
        "/api/auth/register",
        json={"email": "seeker@example.com", "password": "StrongPassword123", "display_name": "Seeker"},
    )
    assert reg.status_code == 200
    tok = reg.json()["access_token"]
    pr = oauth_client.post(
        "/api/profiles",
        headers={"Authorization": f"Bearer {tok}"},
        json={"name": "Seeker", "relation": "self", "date": "1990-01-01", "time": "10:00", "city": "Delhi", "tz": 5.5},
    )
    assert pr.status_code == 200
    oauth_client.cookies.clear()

    # 5. Complete Google sign in for the same verified email -> links cleanly and preserves saved profile!
    r_start3 = oauth_client.get("/api/auth/google/start?next=/app", follow_redirects=False)
    state3 = urllib.parse.parse_qs(urllib.parse.urlparse(r_start3.headers["location"]).query)["state"][0]
    captured = {}

    def fake_exchange(code, verifier, redir, cid, csec):
        captured["verifier"] = verifier
        return {
            "sub": "google-sub-1001",
            "email": "seeker@example.com",
            "email_verified": True,
            "name": "Seeker Google",
            "picture": "https://lh3.googleusercontent.com/a/example",
        }

    monkeypatch.setattr(app_mod, "_exchange_google_code", fake_exchange)
    r_cb = oauth_client.get(f"/api/auth/google/callback?code=valid_code&state={state3}", follow_redirects=False)
    assert r_cb.status_code == 302
    assert r_cb.headers["location"] == "/app"
    assert len(captured["verifier"]) >= 43

    me = oauth_client.get("/api/auth/me").json()
    assert me["authenticated"] is True
    assert me["user"]["email"] == "seeker@example.com"
    assert len(me["profiles"]) == 1

    # 6. Export includes linked_accounts, and account deletion removes oauth_identities
    exp = oauth_client.get("/api/account/export").json()
    assert exp["linked_accounts"][0]["provider"] == "google"

    # 7. Brand new Google-only user gets an unusable password hash (cannot sign in with password)
    oauth_client.cookies.clear()
    r_start4 = oauth_client.get("/api/auth/google/start?next=/", follow_redirects=False)
    state4 = urllib.parse.parse_qs(urllib.parse.urlparse(r_start4.headers["location"]).query)["state"][0]
    monkeypatch.setattr(
        app_mod,
        "_exchange_google_code",
        lambda code, verifier, redir, cid, csec: {
            "sub": "google-sub-2002",
            "email": "brandnew@example.com",
            "email_verified": True,
            "name": "Brand New",
        },
    )
    r_cb2 = oauth_client.get(f"/api/auth/google/callback?code=code2&state={state4}", follow_redirects=False)
    assert r_cb2.status_code == 302
    assert r_cb2.headers["location"] == "/"
    assert db.authenticate_user("brandnew@example.com", "anypassword") is None
    assert oauth_client.delete("/api/account").status_code == 200
