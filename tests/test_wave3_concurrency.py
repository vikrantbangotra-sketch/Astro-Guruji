import argparse
import asyncio
import datetime as dt
import os
import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import acharya_service as acs  # noqa: E402
import app as app_mod  # noqa: E402
import db  # noqa: E402
import llm_proxy  # noqa: E402
import rate_limiter  # noqa: E402
from scripts import cast_chart as cc  # noqa: E402
from scripts import promote_admin  # noqa: E402


@pytest.fixture
def isolated_client(tmp_path, monkeypatch):
    rate_limiter.reset()
    db_file = tmp_path / "test_wave3.db"
    monkeypatch.setenv("GAJKESARI_DB_PATH", str(db_file))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    db._initialized_target = None
    db.init_db(force=True)
    return TestClient(app_mod.api)


def test_p1_1_llm_proxy_total_wall_clock_deadline(monkeypatch):
    llm_proxy.reset_circuits()
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaFakeKey123456")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_FakeKey123456")
    for k in ("OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)

    main_tid = threading.get_ident()
    calls = {"n": 0}

    def slow_post(url, payload, headers, timeout=20):
        if threading.get_ident() != main_tid:
            return {
                "candidates": [{"content": {"parts": [{"text": "ignored"}]}}],
                "choices": [{"message": {"content": "ignored"}}],
            }
        calls["n"] += 1
        time.sleep(1.3)
        raise TimeoutError("simulated slow upstream")

    monkeypatch.setattr(llm_proxy, "_post_json", slow_post)
    llm_proxy.reset_circuits()
    t0 = time.monotonic()
    res = llm_proxy.run_tool_loop(
        system_prompt="Guru Ji",
        question="Hello",
        context_str="{}",
        tools=[],
        history=[],
        tool_executor=lambda n, a: {},
        timeout=1.5,
        total_deadline_sec=2.0,
    )
    elapsed = time.monotonic() - t0
    assert res is None
    assert elapsed < 3.0
    assert calls["n"] == 1  # Second provider skipped cleanly once deadline hit


def test_p1_2_rate_limiter_and_login_backoff(isolated_client):
    # Register an account
    r = isolated_client.post(
        "/api/auth/register",
        json={"email": "backoff@example.com", "password": "ValidPassword123", "display_name": "Backoff User"},
    )
    assert r.status_code == 200

    # 5 wrong passwords trigger per-email backoff (429 with Retry-After)
    for _ in range(5):
        rb = isolated_client.post(
            "/api/auth/login",
            json={"email": "backoff@example.com", "password": "WrongPassword999"},
        )
        assert rb.status_code == 401

    r_locked = isolated_client.post(
        "/api/auth/login",
        json={"email": "backoff@example.com", "password": "ValidPassword123"},
    )
    assert r_locked.status_code == 429
    assert "retry-after" in {k.lower() for k in r_locked.headers.keys()}

    # /api/ask rate limit returns 429 after exceeding anonymous window (20/min)
    isolated_client.cookies.clear()
    rate_limiter.reset()
    for i in range(20):
        ra = isolated_client.post("/api/ask", json={"question": "Hello"})
        assert ra.status_code == 200, f"Call {i} unexpectedly failed: {ra.status_code}"
    ra_over = isolated_client.post("/api/ask", json={"question": "One too many"})
    assert ra_over.status_code == 429


def test_p1_3_p1_4_queue_preview_oldest_first_and_ttl_sweeper(isolated_client):
    # Setup admin + approved Acharya + seeker
    adm = isolated_client.post("/api/auth/register", json={"email": "adm3@example.com", "password": "Password123!"}).json()["user"]
    promote_admin.promote_by_user_id(adm["id"], verify_email=True)
    adm_tok = isolated_client.post("/api/auth/login", json={"email": "adm3@example.com", "password": "Password123!"}).json()["access_token"]

    ach = isolated_client.post("/api/auth/register", json={"email": "ach3@example.com", "password": "Password123!"}).json()
    ach_tok, ach_id = ach["access_token"], ach["user"]["id"]
    isolated_client.post("/api/acharya/apply", headers={"Authorization": f"Bearer {ach_tok}"}, json={"display_name": "Acharya 3", "bio": "Jyotisha"})
    isolated_client.post(f"/api/admin/acharyas/{ach_id}/status", headers={"Authorization": f"Bearer {adm_tok}"}, json={"status": "approved"})

    sk_tok = isolated_client.post("/api/auth/register", json={"email": "sk3@example.com", "password": "Password123!"}).json()["access_token"]
    chart = {"lagna": {"sign": "Mesha", "sign_idx": 0}, "planets": [{"body": "Sun", "house": 1, "sign": "Mesha", "deg": 10.0}]}
    c1 = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {sk_tok}"},
        json={"question": "First oldest question", "consent": {"kundali": True, "palm": False, "vastu": False}, "shared_snapshot": {"chart": chart}},
    ).json()["consultation"]
    time.sleep(1.05)
    c2 = isolated_client.post(
        "/api/consultations",
        headers={"Authorization": f"Bearer {sk_tok}"},
        json={"question": "Second newer question", "consent": {"kundali": True, "palm": False, "vastu": False}, "shared_snapshot": {"chart": chart}},
    ).json()["consultation"]

    # Unclaimed queue must be oldest-first and preview-only (no full snapshot or AI draft)
    q_list = isolated_client.get("/api/acharya/queue", headers={"Authorization": f"Bearer {ach_tok}"}).json()["consultations"]
    assert len(q_list) == 2
    assert q_list[0]["id"] == c1["id"]
    assert q_list[0]["is_preview"] is True
    assert q_list[0]["shared_snapshot"] == {}
    assert q_list[0]["ai_draft"] is None

    # Claiming c1 unlocks its consented snapshot for the claiming Acharya
    claimed = isolated_client.post(f"/api/acharya/consultations/{c1['id']}/claim", headers={"Authorization": f"Bearer {ach_tok}"}).json()["consultation"]
    assert "chart" in claimed["shared_snapshot"]

    # TTL sweeper closes & wipes stale unclaimed c2 when ttl_hours=0
    wiped_count = db.expire_stale_consultations(ttl_hours=0)
    assert wiped_count >= 1
    c2_after = db.get_consultation_by_id(c2["id"], include_ai_draft=True)
    assert c2_after["status"] == "closed"
    assert c2_after["shared_snapshot"] == {}
    assert c2_after["ai_draft"] is None


def test_p1_5_asyncio_sse_hub_delivers_without_blocking():
    async def _run():
        hub = acs.SSEEventHub()
        q1 = hub.subscribe("ach_a", loop=asyncio.get_running_loop())
        q2 = hub.subscribe("ach_b", loop=asyncio.get_running_loop())
        hub.publish("new_ticket", {"id": "cns_123"}, target_ids=None)
        m1 = await asyncio.wait_for(q1.get(), timeout=1.0)
        m2 = await asyncio.wait_for(q2.get(), timeout=1.0)
        assert m1["event"] == "new_ticket" and m1["data"]["id"] == "cns_123"
        assert m2["event"] == "new_ticket" and m2["data"]["id"] == "cns_123"
        hub.unsubscribe("ach_a", q1)
        hub.unsubscribe("ach_b", q2)

    asyncio.run(_run())


def test_p1_25_true_sunrise_vara_special_lagnas_and_120y_yogini():
    # Winter Delhi birth at 06:15 IST is BEFORE Delhi winter sunrise (~07:11 IST),
    # so Vedic Vara must be the PREVIOUS civil weekday (1990-01-01 Monday -> Sunday Ravi)!
    args_pre = argparse.Namespace(
        date="1990-01-01", time="06:15", tz=5.5, lat=None, lon=None, city="Delhi",
        name="PreSunrise", ayanamsa="lahiri", node="mean", query_date="2026-12-28",
        prashna=False, pdf=None, style="north",
    )
    c_pre = cc.compute(args_pre)
    assert c_pre["panchanga"]["vara"]["day_en"] == "Sunday"
    assert c_pre["special_lagnas"]["sunrise_local_hours"] > 6.8  # ~7.18h in Delhi winter

    # Same day at 09:00 IST is AFTER sunrise -> civil Monday (Chandra)
    args_post = argparse.Namespace(**{**vars(args_pre), "time": "09:00"})
    c_post = cc.compute(args_post)
    assert c_post["panchanga"]["vara"]["day_en"] == "Monday"

    # 120-year Yogini Dasa must cover age 36+ (query_date 2026 for 1980 birth = 46 years old)
    args_y = argparse.Namespace(**{**vars(args_post), "date": "1980-05-15", "query_date": "2026-12-28"})
    c_y = cc.compute(args_y)
    assert len(c_y["yogini_dasa"]) >= 24
    assert c_y["active_yogini"] is not None
    assert c_y["active_yogini"]["start"] <= "2026-12-28" <= c_y["active_yogini"]["end"]
