import os
import sys

import pytest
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


# ---- City time zone and known-value checks (audit follow-up) ----

def _rahu_start(result):
    return result["dosha_kala_daytime"]["rahu_kaal"]["start"]


def test_muhurta_is_computed_in_city_time_whatever_the_viewer_offset():
    """A viewer in New York or Los Angeles asking about Delhi must get Delhi's weekday and Rahu Kaal."""
    base = cc.compute_muhurta("2026-12-30", "10:00", 5.5, city="Delhi")
    assert base["vara"]["day_en"] == "Wednesday"
    assert base["tz"] == 5.5 and base["tz_label"] == "UTC+05:30"
    for viewer_tz, viewer_time in ((-5.0, "23:30"), (-8.0, "20:30"), (0.0, "04:30"), (9.0, "13:30")):
        # Each pair is the same instant as 10:00 IST on 30 Dec 2026 (29 Dec for the two US offsets).
        viewer_date = "2026-12-29" if viewer_tz < 0 else "2026-12-30"
        res = cc.compute_muhurta(viewer_date, viewer_time, viewer_tz, city="Delhi")
        assert res["query_date"] == "2026-12-30" and res["query_time"] == "10:00", (viewer_tz, res["query_date"], res["query_time"])
        assert res["vara"]["day_en"] == "Wednesday"
        assert _rahu_start(res) == _rahu_start(base)
        assert res["timeline_24h"]["landmarks"]["sunrise_min"] == base["timeline_24h"]["landmarks"]["sunrise_min"]
        assert res["tz_source"] == "city" and res["requested_tz"] == viewer_tz


def test_muhurta_known_values_delhi_and_rahu_kaal_weekday_order():
    """Rahu Kaal falls in a fixed eighth of the day per weekday: Mon 2, Tue 7, Wed 5, Thu 6, Fri 4, Sat 3, Sun 8."""
    expected_octant = {"Monday": 2, "Tuesday": 7, "Wednesday": 5, "Thursday": 6, "Friday": 4, "Saturday": 3, "Sunday": 8}
    for day in range(28, 32):
        res = cc.compute_muhurta(f"2026-12-{day}", "12:00", None, city="Delhi")
        lm = res["timeline_24h"]["landmarks"]
        # Delhi sunrise about 07:13 and sunset about 17:33 at the end of December
        assert 425 <= lm["sunrise_min"] <= 441, lm["sunrise_min"]
        assert 1045 <= lm["sunset_min"] <= 1062, lm["sunset_min"]
        eighth = (lm["sunset_min"] - lm["sunrise_min"]) / 8.0
        hh, mm = [int(x) for x in _rahu_start(res).split(":")]
        octant = round(((hh * 60 + mm) - lm["sunrise_min"]) / eighth) + 1
        assert octant == expected_octant[res["vara"]["day_en"]], (res["vara"]["day_en"], _rahu_start(res))


def test_muhurta_foreign_city_uses_its_own_zone_and_daylight_saving():
    winter = cc.compute_muhurta("2026-12-30", "10:00", None, city="New York")
    summer = cc.compute_muhurta("2026-07-04", "10:00", None, city="New York")
    assert winter["tz"] == -5.0
    assert summer["tz"] in (-4.0, -5.0)  # -4 with the zone database, -5 on the standard-offset fallback
    lm = winter["timeline_24h"]["landmarks"]
    assert 420 <= lm["sunrise_min"] <= 450 and 970 <= lm["sunset_min"] <= 1000, lm  # about 07:19 / 16:37 local
    dubai = cc.compute_muhurta("2026-12-30", "10:00", 5.5, city="Dubai")
    assert dubai["tz"] == 4.0 and dubai["query_time"] == "08:30"
    assert 415 <= dubai["timeline_24h"]["landmarks"]["sunrise_min"] <= 432  # about 07:03 Dubai time, not 08:33


def test_muhurta_rejects_out_of_range_input_with_value_error():
    for kwargs in (
        {"date_str": "2026-12-30", "time_str": "99:99", "tz_hours": 5.5, "city": "Delhi"},
        {"date_str": "0001-01-01", "time_str": "10:00", "tz_hours": 5.5, "city": "Delhi"},
        {"date_str": "9999-12-31", "time_str": "10:00", "tz_hours": 5.5, "city": "Delhi"},
        {"date_str": "2026-12-30", "time_str": "10:00", "tz_hours": 1e10, "city": "Delhi"},
        {"date_str": "2026-12-30", "time_str": "10:00", "tz_hours": 5.5, "lat": 200.0, "lon": 10.0, "city": None},
    ):
        with pytest.raises(ValueError):
            cc.compute_muhurta(**kwargs)


def test_muhurta_api_returns_400_not_500_and_accepts_city_local_tz():
    rate_limiter.reset()
    client = TestClient(app_mod.api)
    for bad in (
        {"city": "Delhi", "date": "0001-01-01", "time": "10:00", "tz": 5.5},
        {"city": "Delhi", "date": "2026-12-30", "time": "10:00", "tz": 1e10},
        {"city": "Delhi", "date": "2026-12-30", "time": "99:99", "tz": 5.5},
        {"city": "Delhi", "date": "2026-12-30", "time": "10:00", "tz": "abc"},
        {"city": "Delhi", "date": "2026-12-30", "time": "10:00", "tz": 5.5, "lat": "x", "lon": 1},
    ):
        resp = client.post("/api/muhurta", json=bad)
        assert resp.status_code == 400, (bad, resp.status_code, resp.text[:120])
    ok = client.post("/api/muhurta", json={"city": "Delhi", "date": "2027-01-05", "time": "10:00", "tz": None})
    assert ok.status_code == 200
    body = ok.json()
    assert body["query_date"] == "2027-01-05" and body["tz"] == 5.5 and body["vara"]["day_en"] == "Tuesday"
    assert client.post("/api/muhurta", json={"city": "Delhi"}).status_code == 200
