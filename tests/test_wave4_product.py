import base64
import io
import os
import sys

import cv2
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import agent_engine  # noqa: E402
import app as app_mod  # noqa: E402
import mcp_server  # noqa: E402
from scripts import cast_chart as cc  # noqa: E402
from scripts import palm_vision as pv  # noqa: E402
from scripts import vastu_engine as ve  # noqa: E402


def _b64_png(bgr):
    ok, enc = cv2.imencode(".png", bgr)
    assert ok
    return "data:image/png;base64," + base64.b64encode(enc.tobytes()).decode("ascii")


def test_p1_13_palm_hand_gate_rejects_flat_skin_rect_and_logo():
    # 1. Flat skin-colored rectangle (not a hand!)
    rect = np.full((420, 420, 3), (20, 25, 35), dtype=np.uint8)
    rect[60:360, 80:340] = (145, 175, 225)
    res_rect = pv.analyze_palm_image(image_b64=_b64_png(rect), side="right")
    assert res_rect["quality"] == "retake"
    assert res_rect["findings"] == []
    assert res_rect["biometric_signature"] is None

    # 2. Geometric non-hand logo (dark background with gold ring + star)
    logo = np.full((420, 420, 3), (13, 16, 22), dtype=np.uint8)
    cv2.circle(logo, (210, 210), 120, (123, 197, 229), 8)
    cv2.circle(logo, (210, 210), 30, (123, 197, 229), -1)
    res_logo = pv.analyze_palm_image(image_b64=_b64_png(logo), side="left")
    assert res_logo["quality"] == "retake"
    assert res_logo["findings"] == []
    assert res_logo["biometric_signature"] is None


def test_p1_14_p1_15_palm_right_hand_mirror_and_experimental_wording():
    # Synthetic vertical Life Line on the RIGHT side (x ~ 0.78 -> thumb side of right palm facing camera)
    paths = [
        {"points": [[0.78, 0.3], [0.74, 0.55], [0.70, 0.85]], "px_count": 80, "arc_px": 140.0, "cx": 0.74, "cy": 0.56, "min_x": 0.70, "max_x": 0.78, "min_y": 0.30, "max_y": 0.85, "span_x": 0.08, "span_y": 0.55, "angle_deg": 82.0, "curvature": 1.15},
    ]
    named_r, _, _ = pv._classify_creases(paths, side="right")
    assert "life" in named_r, f"Right palm thumb-side vertical line should map to life, got {list(named_r.keys())}"

    # Verify experimental wording (never claims biometric identity certainty)
    cmp_res = pv.compare_palm_descriptors([0.1] * 128, [0.1] * 128)
    assert "experimental" in cmp_res["label"].lower()
    assert "same palm recognized" not in cmp_res["label"].lower()


def test_palm_vision_handles_warm_indoor_lighting_and_portrait_photo():
    # Synthetic portrait 3:4 open hand under warm tungsten cast with clear creases
    img = np.full((640, 480, 3), (28, 34, 48), dtype=np.uint8)
    # Warm tungsten-shifted skin tone (slightly higher red/yellow)
    skin = (128, 168, 224)
    cv2.ellipse(img, (240, 380), (118, 138), 0, 0, 360, skin, -1)
    for fx, fy, fh in [(152, 195, 118), (198, 162, 142), (246, 152, 148), (294, 174, 132), (344, 300, 92)]:
        cv2.ellipse(img, (fx, fy), (20, fh // 2), 0, 0, 360, skin, -1)
    # Draw crisp heart, head, life, and fate creases
    cv2.polylines(img, [np.array([[155, 315], [210, 308], [268, 300], [322, 288]], np.int32)], False, (62, 85, 128), 3)
    cv2.polylines(img, [np.array([[152, 355], [210, 364], [272, 376], [318, 388]], np.int32)], False, (58, 80, 124), 3)
    cv2.polylines(img, [np.array([[312, 336], [278, 382], [266, 438], [268, 496]], np.int32)], False, (58, 80, 124), 3)
    cv2.polylines(img, [np.array([[238, 492], [236, 424], [235, 352], [234, 300]], np.int32)], False, (68, 92, 136), 2)
    res = pv.analyze_palm_image(image_b64=_b64_png(img), side="right")
    assert res["quality"] in ("ok", "partial")
    assert len(res["findings"]) >= 2
    assert len(res["overlay_lines"]) >= 2
    assert res["biometric_signature"] is not None


def test_p1_24_vastu_location_vs_facing_mode_split():
    # Sofa host seated facing North (0 deg) must be LOCKED in facing mode (not far!)
    f_res = ve.evaluate_vastu_heading("sofa_seating", 0.0, mode="facing")
    assert f_res["mode"] == "facing"
    assert f_res["status"] == "locked"

    # Sofa physical placement against South wall (180 deg) must be LOCKED in location mode
    l_res = ve.evaluate_vastu_heading("sofa_seating", 180.0, mode="location")
    assert l_res["mode"] == "location"
    assert l_res["status"] == "locked"
    # While South facing (180 deg) in facing mode is avoid_warning
    f_bad = ve.evaluate_vastu_heading("sofa_seating", 180.0, mode="facing")
    assert f_bad["status"] == "avoid_warning"


def test_p1_8_p1_9_p1_10_guruji_birth_parser_digest_and_reference_index():
    # Birth parser handles "in Pune" and bare "6am", and ignores non-birth meeting dates
    p1 = agent_engine._extract_birth_details("I was born 5 March 1991 at 4:30 pm in Pune")
    assert p1 is not None and p1["date"] == "1991-03-05" and p1["time"] == "16:30" and p1["city"] == "Pune"

    p2 = agent_engine._extract_birth_details("My DOB is 1990-01-01 at 6am in Mumbai")
    assert p2 is not None and p2["time"] == "06:00" and p2["city"] == "Mumbai" and p2["assumed_time"] is False

    # Incidental meeting date without birth cue MUST return None (never overwrite natal chart)
    assert agent_engine._extract_birth_details("Schedule my important meeting on 15 Jan 2027 at 10:00 am") is None

    # Heading-chunked reference search with alias finds Gajakesari Yoga
    ref_out = mcp_server.call_tool("search_references", {"query": "gajakesari yoga"})
    assert len(ref_out["matches"]) >= 1

    # No hardcoded "Jupiter is exceptionally strong" in Vastu answer
    import argparse
    ch = cc.compute(argparse.Namespace(
        date="1990-01-01", time="12:00", tz=5.5, lat=None, lon=None, city="Delhi",
        name="Test", ayanamsa="lahiri", node="mean", query_date="2026-12-28", prashna=False, pdf=None, style="north",
    ))
    ans = app_mod.answer_guruji_question("Where should I put my work chair for vastu?", "saral", ch)
    assert "exceptionally strong" not in ans["answer"].lower()
    # "bride and groom" must NOT misroute to Vastu via substring "room"
    ans_bg = app_mod.answer_guruji_question("Check bride and groom compatibility", "saral", ch)
    assert "vastu" not in ans_bg["title"].lower()

    # Structured chart digest contains all 9 planets
    dig = agent_engine._build_chart_digest(ch)
    assert dig["schema_version"] == "1.0" and len(dig["planets"]) == 9


def test_p1_28_self_hosted_tailwind_and_zero_gstatic_runtime():
    client = TestClient(app_mod.api)
    r_css = client.get("/static/css/tailwind.min.css")
    assert r_css.status_code == 200
    assert "text/css" in r_css.headers.get("content-type", "")
    assert len(r_css.content) > 5000

    for fname in ("website.html", "index.html", "acharya.html"):
        html = open(os.path.join(ROOT, "static", fname), "r", encoding="utf-8").read()
        assert "gstatic.com/antigravity" not in html, f"External Tailwind runtime still present in {fname}"
        assert "/static/css/tailwind.min.css" in html, f"Self-hosted Tailwind link missing in {fname}"
        assert "₹1,250" not in html, f"Hardcoded fake wallet still present in {fname}"
        assert "family=Inter" not in html, f"Secondary font Inter still loaded in {fname}"
        assert "Palatino Linotype" in html, f"Unified Palm Scan serif font missing in {fname}"
