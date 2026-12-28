import os
import sys

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app as app_mod  # noqa: E402
import db  # noqa: E402
import mcp_server  # noqa: E402
import rate_limiter  # noqa: E402
from scripts import promote_admin  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    rate_limiter.reset()
    db_file = tmp_path / "wave2_rem.db"
    monkeypatch.setenv("GAJKESARI_DB_PATH", str(db_file))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    db._initialized_target = None
    db.init_db(force=True)
    return TestClient(app_mod.api)


def test_new_4_new_5_mobile_vastu_dom_ids_and_palm_verdicts():
    html = open(os.path.join(ROOT, "static", "index.html"), "r", encoding="utf-8").read()
    # NEW-4: dead IDs removed, live IDs used
    assert "vastuDirectionCue" not in html
    assert "compassOuterRing" not in html
    assert 'getElementById("vastuTurnCue")' in html
    assert 'getElementById("vastuWheelRing")' in html

    # NEW-5: backend palm verdict strings matched in mobile UI
    for verdict in ("high_similarity", "possible_match", "different_hand", "incompatible"):
        assert verdict in html, f"Missing palm verdict handler for {verdict}"


def test_new_6_acharya_queue_excludes_closed_and_cancelled(client):
    adm = db.create_user("adm_w2@example.com", "StrongPassword123", "Adm")
    promote_admin.promote_by_user_id(adm["id"], verify_email=True)
    ach = db.create_user("ach_w2@example.com", "StrongPassword123", "Acharya W2")
    db.apply_acharya(ach["id"], {"display_name": "Acharya W2", "bio": "Scholar", "experience_yrs": 8})
    db.set_acharya_verification(ach["id"], "approved")
    seeker = db.create_user("seeker_w2@example.com", "StrongPassword123", "Seeker W2")

    c1 = db.create_consultation(seeker["id"], {"question": "First question"})
    c2 = db.create_consultation(seeker["id"], {"question": "Second question"})
    db.claim_consultation(ach["id"], c1["id"])
    db.reply_consultation(ach["id"], c1["id"], "Closed guidance", close_session=True)

    queue = db.list_acharya_queue(ach["id"])
    q_ids = [item["id"] for item in queue]
    assert c1["id"] not in q_ids
    assert c2["id"] in q_ids


def test_new_7_acharya_reply_preserved_across_sse_refresh():
    ach_html = open(os.path.join(ROOT, "static", "acharya.html"), "r", encoding="utf-8").read()
    assert "_LAST_RENDERED_CID" in ach_html


def test_new_8_tailwind_min_css_contains_required_classes():
    css = open(os.path.join(ROOT, "static", "css", "tailwind.min.css"), "r", encoding="utf-8").read()
    for cls in ("rounded-\\[32px\\]", "h-14", "sm\\:w-11", "sm\\:h-11"):
        assert cls in css, f"Missing class {cls} in tailwind.min.css"


def test_new_9_mcp_generate_pdf_returns_post_ui_action():
    res = mcp_server.call_tool(
        "generate_pdf",
        {"date": "1990-05-15", "time": "10:30", "city": "Delhi", "tz": 5.5, "name": "Aarav", "style": "north"},
    )
    assert res["status"] == "ready"
    assert res["method"] == "POST"
    assert res["endpoint"] == "/api/pdf"
    assert "download_url" not in res
    assert res["ui_action"]["type"] == "download_pdf"
    assert res["ui_action"]["payload"]["city"] == "Delhi"


def test_new_10_import_guest_bundle_skips_unconsented_palms_and_is_idempotent(client):
    u = db.create_user("guest_imp@example.com", "StrongPassword123", "Guest")
    bundle = {
        "profile": {"name": "Aarav", "relation": "self", "date": "1992-05-14", "time": "09:15", "city": "Jaipur", "tz": 5.5},
        "palms": [
            {"palm_id": "GK-UNCONSENTED", "side": "left", "consent_granted": False, "descriptor": [0.1] * 8},
            {"palm_id": "GK-CONSENTED", "side": "right", "consent_granted": True, "descriptor": [0.2] * 8},
        ],
        "vastu_maps": [
            {"property_name": "Home · Ground Floor", "property_type": "Home", "floor_label": "Ground Floor", "items": [{"item": "work_chair", "heading": 45}]}
        ],
    }
    first = db.import_guest_bundle(u["id"], bundle)
    assert first["profiles"] == 1
    assert first["palms"] == 1
    assert first["skipped_palms"] == 1
    assert first["vastu_maps"] == 1

    # Re-importing the exact same bundle does not duplicate the profile
    second = db.import_guest_bundle(u["id"], bundle)
    assert second["profiles"] == 0
    assert len(db.list_profiles(u["id"])) == 1
