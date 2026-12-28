import argparse
import json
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
import db  # noqa: E402
import llm_proxy  # noqa: E402
import mcp_server  # noqa: E402
import rate_limiter  # noqa: E402
import vastu_engine as ve  # noqa: E402
from scripts import promote_admin  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    rate_limiter.reset()
    db_file = tmp_path / "wave3_rem.db"
    monkeypatch.setenv("GAJKESARI_DB_PATH", str(db_file))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    db._initialized_target = None
    db.init_db(force=True)
    return TestClient(app_mod.api)


def test_p1_10_compact_cast_chart_digest_and_cached_reference_index():
    chart = cc.compute(argparse.Namespace(
        date="1990-01-01", time="12:00", tz=5.5, lat=None, lon=None, city="Delhi",
        name="DigestTest", ayanamsa="lahiri", node="mean", query_date="2026-12-28",
        prashna=False, pdf=None, style="north",
    ))
    raw_len = len(json.dumps(chart))
    comp = llm_proxy._compact_result(chart)
    comp_len = len(json.dumps(comp))
    assert raw_len > 30000
    assert comp_len < 4000, f"Compact digest should be < 4 KB, got {comp_len} bytes"
    assert len(comp["planets"]) == 9

    # Cached reference index returns hits cleanly and populates _REF_CHUNKS_CACHE
    mcp_server._REF_CHUNKS_CACHE = None
    r1 = mcp_server.call_tool("search_references", {"query": "gajakesari yoga"})
    assert len(r1["matches"]) >= 1
    assert mcp_server._REF_CHUNKS_CACHE is not None and len(mcp_server._REF_CHUNKS_CACHE) > 20


def test_p1_11_gemini_safety_refusal_does_not_trip_circuit(monkeypatch):
    llm_proxy.reset_circuits()
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaFakeSafetyKey12345")
    for k in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)

    monkeypatch.setattr(
        llm_proxy,
        "_post_json",
        lambda url, payload, headers, timeout=20: {"promptFeedback": {"blockReason": "SAFETY"}, "candidates": []},
    )
    res = llm_proxy.run_tool_loop(
        system_prompt="Guru Ji",
        question="Test safety refusal",
        context_str="{}",
        tools=[],
        history=[],
        tool_executor=lambda n, a: {},
    )
    assert res is not None
    assert "safety_refusal" in res["backend"]
    assert llm_proxy.is_circuit_open("gemini") is False


def test_p1_24_all_vastu_mode_split_keys_exist_in_items_40():
    for key in ve.MODE_TARGETS_SPLIT:
        assert key in ve.ITEMS_40, f"Dead key in MODE_TARGETS_SPLIT: {key}"
    for key in ("study_desk", "locker", "meditation", "yoga_exercise", "sofa_seating"):
        assert key in ve.MODE_TARGETS_SPLIT
        r_fac = ve.evaluate_vastu_heading(key, ve.MODE_TARGETS_SPLIT[key]["facing"][0], mode="facing")
        r_loc = ve.evaluate_vastu_heading(key, ve.MODE_TARGETS_SPLIT[key]["location"][0], mode="location")
        assert r_fac["status"] == "locked"
        assert r_loc["status"] == "locked"


def test_p0_1_p1_3_palm_vastu_whitelist_and_masked_preview_queue(client):
    adm = db.create_user("adm_w3@example.com", "StrongPassword123", "Adm")
    promote_admin.promote_by_user_id(adm["id"], verify_email=True)
    ach = db.create_user("ach_w3@example.com", "StrongPassword123", "Acharya W3")
    db.apply_acharya(ach["id"], {"display_name": "Acharya W3", "bio": "Scholar", "experience_yrs": 8})
    db.set_acharya_verification(ach["id"], "approved")
    sk = db.create_user("sk_w3@example.com", "StrongPassword123", "Private Real Name")

    c = db.create_consultation(
        sk["id"],
        {
            "question": "Please review my palm and home map",
            "consent": {"kundali": False, "palm": True, "vastu": True},
            "shared_snapshot": {
                "palm": {
                    "side": "right",
                    "quality": "ok",
                    "evil_script": "<script>alert(1)</script>",
                    "findings": [{"line": "heart", "text": "Clear <img onerror=1> curve"}],
                },
                "vastu": {
                    "property_name": "My <b>Home</b>",
                    "extra_blob": {"nested": "drop_me"},
                    "items": [{"item": "work_chair", "heading": 45, "zone": "NE", "status": "locked"}],
                },
            },
        },
    )
    snap = c["shared_snapshot"]
    assert "evil_script" not in snap["palm"]
    assert "<" not in snap["palm"]["findings"][0]["text"]
    assert "extra_blob" not in snap["vastu"]
    assert "<" not in snap["vastu"]["property_name"]

    # Preview queue masks seeker's real name until claimed
    q = db.list_acharya_queue(ach["id"])
    assert len(q) == 1
    assert q[0]["is_preview"] is True
    assert q[0]["seeker_name"] == "Seeker"


def test_p1_30_livez_readyz_and_grievance_routes(client):
    assert client.get("/livez").status_code == 200
    r_ready = client.get("/readyz")
    assert r_ready.status_code == 200
    assert r_ready.json()["status"] == "ready"
    assert client.get("/grievance").status_code == 200
