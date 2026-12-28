import base64
import datetime as dt
import io
import json
import os
import sys
import urllib.error

import pytest
from fastapi.testclient import TestClient
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app as app_mod  # noqa: E402
import db  # noqa: E402
import llm_proxy  # noqa: E402
import rate_limiter  # noqa: E402
from scripts import palm_vision as pv  # noqa: E402
from scripts import promote_admin  # noqa: E402


@pytest.fixture
def isolated_client(tmp_path, monkeypatch):
    rate_limiter.reset()
    db_file = tmp_path / "test_gajkesari.db"
    monkeypatch.setenv("GAJKESARI_DB_PATH", str(db_file))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    db._initialized_target = None
    db.init_db(force=True)
    return TestClient(app_mod.api)


def _register_and_login(client, email, password="StrongPassword123", name="Test User"):
    r = client.post("/api/auth/register", json={"email": email, "password": password, "display_name": name})
    assert r.status_code == 200, r.text
    data = r.json()
    return data["user"], data["access_token"]


def test_p0_3_admin_email_auto_elevation_removed(isolated_client, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAILS", "attacker@example.com")
    user, tok = _register_and_login(isolated_client, "attacker@example.com")
    assert user["role"] == "seeker"
    assert user["is_admin"] is False
    # Verify admin route denies access
    r = isolated_client.get("/api/admin/acharyas", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403

    # Unverified account is refused by default; verify_email=True promotes by immutable user_id and revokes old token
    with pytest.raises(ValueError, match="unverified"):
        promote_admin.promote_by_user_id(user["id"])
    promote_admin.promote_by_user_id(user["id"], verify_email=True)
    r_revoked = isolated_client.get("/api/admin/acharyas", headers={"Authorization": f"Bearer {tok}"})
    assert r_revoked.status_code == 401

    # Fresh login now has admin access
    r_login = isolated_client.post("/api/auth/login", json={"email": "attacker@example.com", "password": "StrongPassword123"})
    assert r_login.status_code == 200
    assert r_login.json()["user"]["is_admin"] is True
    new_tok = r_login.json()["access_token"]
    r_ok = isolated_client.get("/api/admin/acharyas", headers={"Authorization": f"Bearer {new_tok}"})
    assert r_ok.status_code == 200


def test_p0_9_refuse_sqlite_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    db._initialized_target = None
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        db.init_db(force=True)


def test_p0_1_chart_snapshot_xss_sanitized_server_side(isolated_client):
    _, seeker_tok = _register_and_login(isolated_client, "seeker1@example.com")
    xss_chart = {
        "lagna": {"sign": "Mesha", "sign_idx": 0, "lord": "Mars"},
        "planets": [
            {"body": ["<img src=x onerror=alert(1)>", "Sun"], "house": 1, "sign": "Mesha", "deg": 10.0},
            {"body": "Sun", "house": 1, "sign": "Mesha", "deg": 12.5},
        ],
    }
    r = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {seeker_tok}"},
        json={
            "question": "Please review my chart",
            "consent": {"kundali": True, "palm": False, "vastu": False},
            "shared_snapshot": {"chart": xss_chart},
        },
    )
    assert r.status_code == 200, r.text
    snap = r.json()["consultation"]["shared_snapshot"]["chart"]
    assert len(snap["planets"]) == 1
    assert snap["planets"][0]["body"] == "Sun"
    assert "onerror" not in json.dumps(snap)


def test_p0_2_slot_normalization_and_overlap_lock(isolated_client):
    # Create and approve an Acharya
    admin_u, _ = _register_and_login(isolated_client, "boss@example.com")
    promote_admin.promote_by_user_id(admin_u["id"], verify_email=True)
    admin_tok = isolated_client.post(
        "/api/auth/login", json={"email": "boss@example.com", "password": "StrongPassword123"}
    ).json()["access_token"]

    ach_u, ach_tok = _register_and_login(isolated_client, "acharya1@example.com", name="Acharya One")
    r_app = isolated_client.post(
        "/api/acharya/apply",
        headers={"Authorization": f"Bearer {ach_tok}"},
        json={"display_name": "Acharya One", "bio": "Jyotisha scholar", "experience_yrs": 10},
    )
    assert r_app.status_code == 200
    r_apv = isolated_client.post(
        f"/api/admin/acharyas/{ach_u['id']}/status",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"status": "approved"},
    )
    assert r_apv.status_code == 200

    # Save valid schedule (all 7 days 09:00-18:00 IST, 30 min slots)
    rules = [{"day_of_week": d, "start_time": "09:00", "end_time": "18:00", "enabled": True} for d in range(7)]
    r_sch = isolated_client.post(
        "/api/acharya/schedule",
        headers={"Authorization": f"Bearer {ach_tok}"},
        json={"slot_duration_min": 30, "rules": rules},
    )
    assert r_sch.status_code == 200

    # Invalid schedule time "99:10" rejected
    r_bad_sch = isolated_client.post(
        "/api/acharya/schedule",
        headers={"Authorization": f"Bearer {ach_tok}"},
        json={"slot_duration_min": 30, "rules": [{"day_of_week": 1, "start_time": "99:10", "end_time": "99:50", "enabled": True}]},
    )
    assert r_bad_sch.status_code == 400

    _, s1_tok = _register_and_login(isolated_client, "s1@example.com")
    _, s2_tok = _register_and_login(isolated_client, "s2@example.com")

    # Pick tomorrow 10:00 IST (= 04:30 UTC)
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    tmrw = (dt.datetime.now(ist) + dt.timedelta(days=1)).date()
    slot_ist = dt.datetime(tmrw.year, tmrw.month, tmrw.day, 10, 0, tzinfo=ist)
    slot_z = slot_ist.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    slot_ist_str = slot_ist.isoformat()

    # Junk timestamp rejected
    r_junk = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {s1_tok}"},
        json={"question": "Test", "acharya_user_id": ach_u["id"], "slot_start_utc": "1999-01-01 banana"},
    )
    assert r_junk.status_code == 400

    # Unassigned scheduled booking rejected
    r_unassigned = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {s1_tok}"},
        json={"question": "Test", "slot_start_utc": slot_z},
    )
    assert r_unassigned.status_code == 400

    # First booking with Z succeeds
    r_ok = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {s1_tok}"},
        json={"question": "Booking 1", "acharya_user_id": ach_u["id"], "slot_start_utc": slot_z, "channel": "voice"},
    )
    assert r_ok.status_code == 200, r_ok.text

    # Equivalent booking with +05:30 offset rejected as 409 Conflict
    r_dup = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {s2_tok}"},
        json={"question": "Booking 2", "acharya_user_id": ach_u["id"], "slot_start_utc": slot_ist_str, "channel": "voice"},
    )
    assert r_dup.status_code == 409

    # Off-grid overlapping slot (10:15 IST) rejected
    slot_overlap = (slot_ist + dt.timedelta(minutes=15)).isoformat()
    r_ov = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {s2_tok}"},
        json={"question": "Overlap", "acharya_user_id": ach_u["id"], "slot_start_utc": slot_overlap, "channel": "voice"},
    )
    assert r_ov.status_code in (400, 409)


def test_p0_7_palm_decompression_bomb_and_stream_cap(isolated_client):
    # 1. Oversized request body returns 413 cleanly
    big_payload = '{"question":"' + ("a" * 600000) + '"}'
    r_big = isolated_client.post("/api/ask", content=big_payload, headers={"Content-Type": "application/json"})
    assert r_big.status_code == 413

    # 2. High-dimension PNG decompression bomb rejected before cv2.imdecode
    img = Image.new("RGB", (5000, 5000), color=(210, 170, 140))
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=9)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    with pytest.raises(ValueError, match="safety"):
        pv._decode_image_bytes(b64)


def test_p1_16_literal_consent_and_raw_image_value_blocked(isolated_client):
    _, tok = _register_and_login(isolated_client, "dpdp@example.com")
    # String "false" must NOT evaluate truthy
    r_false = isolated_client.post(
        "/api/palms/sync",
        headers={"Authorization": f"Bearer {tok}"},
        json={"palm_id": "GK-TEST1", "consent_granted": "false", "descriptor": [0.1] * 8},
    )
    assert r_false.status_code == 400

    # Omitted consent_granted defaults to reject
    r_omit = isolated_client.post(
        "/api/palms/sync",
        headers={"Authorization": f"Bearer {tok}"},
        json={"palm_id": "GK-TEST2", "descriptor": [0.1] * 8},
    )
    assert r_omit.status_code == 400

    # Raw image hidden under arbitrary key "thumb" rejected
    r_thumb = isolated_client.post(
        "/api/palms/sync",
        headers={"Authorization": f"Bearer {tok}"},
        json={
            "palm_id": "GK-TEST3",
            "consent_granted": True,
            "features": {"thumb": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB"},
        },
    )
    assert r_thumb.status_code == 400

    # Explicit boolean True with clean descriptors succeeds
    r_ok = isolated_client.post(
        "/api/palms/sync",
        headers={"Authorization": f"Bearer {tok}"},
        json={"palm_id": "GK-TEST4", "consent_granted": True, "descriptor": [0.1] * 8, "features": {"lines": ["life"]}},
    )
    assert r_ok.status_code == 200


def test_p1_18_export_includes_consultations_and_post_pdf(isolated_client):
    _, tok = _register_and_login(isolated_client, "export@example.com")
    isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {tok}"},
        json={"question": "What does my 10th house signify?"},
    )
    r_exp = isolated_client.get("/api/account/export", headers={"Authorization": f"Bearer {tok}"})
    assert r_exp.status_code == 200
    exp = r_exp.json()
    assert "consultations" in exp
    assert len(exp["consultations"]) == 1

    # GET /api/pdf deprecated (405); POST /api/pdf works
    r_get = isolated_client.get("/api/pdf?date=1990-01-01&time=12:00&city=Delhi")
    assert r_get.status_code == 405
    r_post = isolated_client.post(
        "/api/pdf",
        json={"date": "1990-01-01", "time": "12:00", "city": "Delhi", "tz": 5.5, "name": "Seeker", "style": "north"},
    )
    assert r_post.status_code == 200
    assert r_post.content.startswith(b"%PDF")


def test_p1_11_gemini_header_key_and_tool_error_no_circuit_trip(monkeypatch):
    llm_proxy.reset_circuits()
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyTESTSECRETKEY12345")
    for k in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)

    captured = {}
    call_count = {"n": 0}

    def fake_post_json(url, payload, headers, timeout=25):
        captured["url"] = url
        captured["headers"] = dict(headers)
        call_count["n"] += 1
        if call_count["n"] == 1:
            return {
                "candidates": [{
                    "content": {
                        "role": "model",
                        "parts": [{"functionCall": {"name": "boom_tool", "args": {}}}],
                    }
                }]
            }
        return {
            "candidates": [{
                "content": {
                    "role": "model",
                    "parts": [{"text": "Recovered cleanly after tool error."}],
                }
            }]
        }

    monkeypatch.setattr(llm_proxy, "_post_json", fake_post_json)

    def broken_tool(name, args):
        raise RuntimeError("Tool exploded")

    res = llm_proxy.run_tool_loop(
        system_prompt="You are Guru Ji.",
        question="Test",
        context_str="{}",
        tools=[{"name": "boom_tool", "description": "test", "inputSchema": {"type": "object", "properties": {}}}],
        history=[],
        tool_executor=broken_tool,
    )
    assert res is not None
    assert "AIzaSyTESTSECRETKEY12345" not in captured["url"]
    assert captured["headers"].get("x-goog-api-key") == "AIzaSyTESTSECRETKEY12345"
    assert llm_proxy.is_circuit_open("gemini") is False
    assert "AIzaSyTESTSECRETKEY12345" not in llm_proxy._redact_secrets("err?key=AIzaSyTESTSECRETKEY12345")


def test_legal_pages_and_security_headers(isolated_client):
    for path in ("/privacy", "/terms", "/refund", "/contact"):
        r = isolated_client.get(path)
        assert r.status_code == 200
        assert "DPDP" in r.text or "Gajkesari" in r.text
        assert r.headers.get("x-content-type-options") == "nosniff"
        assert r.headers.get("x-frame-options") == "DENY"
        assert "content-security-policy-report-only" in r.headers


def test_codex_draft_cannot_resurrect_closed_consultation(isolated_client):
    _, s_tok = _register_and_login(isolated_client, "closed@example.com")
    r = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {s_tok}"},
        json={"question": "Career guidance"},
    )
    cid = r.json()["consultation"]["id"]
    assert db.close_consultation(cid) is True
    # Late background Copilot draft must NOT write back into closed consultation
    assert db.set_consultation_ai_draft(cid, {"key_factors": "Should never persist"}) is False
    row = db.get_consultation_by_id(cid, include_ai_draft=True)
    assert row["status"] == "closed"
    assert row["ai_draft"] is None
    assert row["shared_snapshot"] == {}
