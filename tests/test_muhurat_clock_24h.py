import os
import sys

from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import app as app_mod  # noqa: E402
import cast_chart as cc  # noqa: E402
import llm_proxy  # noqa: E402
import rate_limiter  # noqa: E402


def test_timeline_24h_civil_day_structure_and_sandhi_smoothing():
    res = cc.compute_muhurta("2026-12-30", "16:15", 5.5, city="Delhi", activity="general")
    assert res["status"] == "ok"
    tl = res["timeline_24h"]
    assert tl["step_min"] == 10
    assert tl["activity_mode"] == "daytime"
    assert tl["now_min"] == 16 * 60 + 15

    slots = tl["slots"]
    assert len(slots) == 144
    assert slots[0]["min"] == 0 and slots[0]["time"] == "00:00"
    assert slots[-1]["min"] == 1430 and slots[-1]["time"] == "23:50"

    # Pre-sunrise slots must be night (is_day=False) and mid-day slots must be daytime (is_day=True)
    lm = tl["landmarks"]
    assert 300 <= lm["sunrise_min"] <= 500
    assert 960 <= lm["sunset_min"] <= 1200
    assert slots[6]["is_day"] is False  # 01:00 AM
    assert slots[72]["is_day"] is True  # 12:00 Noon

    # Rahu Kaal slots have low raw_pct (<25) and adjacent Sandhi transition slots show smoothing
    rahu_slots = [s for s in slots if s["flags"]["rahu"]]
    assert len(rahu_slots) >= 6
    assert all(s["raw_pct"] <= 20 for s in rahu_slots)
    assert any(s["is_transition"] for s in slots)

    # LLM compact_result strips timeline_24h so agent context stays compact
    comp = llm_proxy._compact_result(res)
    assert "timeline_24h" not in comp


def test_timeline_24h_activity_modes_brahma_and_personalization():
    # Travel stays 24h always_active
    r_travel = cc.compute_muhurta("2026-12-30", "10:00", 5.5, city="Delhi", activity="travel")
    assert r_travel["timeline_24h"]["activity_mode"] == "always_active"

    # Study activates brahma_focus and boosts Brahma Muhurta pre-sunrise window
    r_study = cc.compute_muhurta("2026-12-30", "10:00", 5.5, city="Delhi", activity="study")
    assert r_study["timeline_24h"]["activity_mode"] == "brahma_focus"
    brahma_slots = [s for s in r_study["timeline_24h"]["slots"] if s["flags"]["brahma"]]
    assert len(brahma_slots) >= 4
    assert any("Brahma Muhurta" in r for s in brahma_slots for r in s["reasons"])

    # Personalization via natal_moon_lon populates tarabala & chandra_good on slots
    r_pers = cc.compute_muhurta("2026-12-30", "10:00", 5.5, city="Delhi", activity="general", natal_moon_lon=42.5)
    assert r_pers["personalized"] is True
    assert r_pers["timeline_24h"]["slots"][72]["tarabala"] is not None
    assert isinstance(r_pers["timeline_24h"]["slots"][72]["chandra_good"], bool)


def test_muhurat_clock_vendor_js_served_and_api_returns_timeline():
    rate_limiter.reset()
    client = TestClient(app_mod.api)
    r_js = client.get("/static/vendor/muhurat_clock.js")
    assert r_js.status_code == 200
    assert "GajkesariMuhuratClock" in r_js.text

    r_api = client.post("/api/muhurta", json={"date": "2026-12-30", "time": "15:30", "city": "Delhi", "activity": "meeting"})
    assert r_api.status_code == 200
    body = r_api.json()
    assert len(body["timeline_24h"]["slots"]) == 144

    # Medical and financial remain hard-declined (Zero Fear Charter)
    r_med = client.post("/api/muhurta", json={"date": "2026-12-30", "time": "15:30", "city": "Delhi", "activity": "medical"})
    assert r_med.status_code == 200
    assert r_med.json()["status"] == "declined"
