"""Adversarial regression, background-proof polygon masking, geodesic arc, and API tests for Palm Vision V3."""

import base64

import cv2
import numpy as np
from fastapi.testclient import TestClient

import app as app_mod
from scripts import palm_vision as pv


def _b64_jpg(bgr):
    ok, enc = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(enc.tobytes()).decode("ascii")


def _synthetic_palm_and_painting(mirror_left=False):
    """
    Build a 960x640 landscape scene replicating the exact failure mode from palmistry.mp4:
      - Far-left: warm beige wall painting with sharp vertical/horizontal dark lines & skin-colored shapes
      - Right/center: crisp open human palm with Heart, Head, Life, and Fate creases
    Returns (bgr, landmarks_21_normalized).
    """
    h, w = 640, 960
    img = np.full((h, w, 3), (218, 224, 232), dtype=np.uint8)

    # Warm beige wall painting on the far left (x=20..300) with crisp vertical & horizontal lines
    img[60:390, 20:300] = (130, 172, 212)
    cv2.rectangle(img, (20, 60), (300, 390), (48, 56, 72), 6)
    cv2.line(img, (75, 65), (75, 385), (36, 42, 54), 5)
    cv2.line(img, (150, 65), (150, 385), (42, 50, 64), 4)
    cv2.line(img, (25, 290), (295, 290), (40, 48, 60), 5)

    # Open palm centered around x=580, y=340 (skin tone)
    cx, cy = 580, 355
    skin = (146, 176, 224)
    cv2.ellipse(img, (cx, cy), (108, 128), 0, 0, 360, skin, -1)
    # 4 fingers + thumb (Right palm facing camera: thumb on RIGHT side!)
    cv2.ellipse(img, (cx - 72, cy - 170), (17, 62), -6, 0, 360, skin, -1)  # pinky
    cv2.ellipse(img, (cx - 28, cy - 196), (19, 76), -2, 0, 360, skin, -1)  # ring
    cv2.ellipse(img, (cx + 18, cy - 208), (20, 82), 2, 0, 360, skin, -1)   # middle
    cv2.ellipse(img, (cx + 64, cy - 188), (19, 74), 6, 0, 360, skin, -1)   # index
    cv2.ellipse(img, (cx + 132, cy - 42), (24, 62), 34, 0, 360, skin, -1)  # thumb

    # Crisp dark creases strictly inside the palm
    cv2.polylines(img, [np.array([[cx - 82, cy - 62], [cx - 22, cy - 72], [cx + 46, cy - 82]], np.int32)], False, (52, 68, 108), 4)  # Heart
    cv2.polylines(img, [np.array([[cx - 78, cy - 12], [cx - 12, cy - 8], [cx + 64, cy + 4]], np.int32)], False, (48, 64, 104), 4)    # Head
    cv2.polylines(img, [np.array([[cx + 68, cy - 22], [cx + 38, cy + 28], [cx + 22, cy + 82], [cx + 28, cy + 122]], np.int32)], False, (46, 60, 98), 4)  # Life
    cv2.polylines(img, [np.array([[cx - 6, cy + 114], [cx - 6, cy + 48], [cx - 4, cy - 18], [cx - 4, cy - 78]], np.int32)], False, (58, 76, 118), 3)    # Fate

    # Exact 21 normalized landmarks (MediaPipe ordering) for Right palm facing camera
    px_lm = [
        (cx, cy + 136),         # 0 wrist
        (cx + 64, cy + 92),     # 1 thumb CMC
        (cx + 98, cy + 38),     # 2 thumb MCP
        (cx + 126, cy - 12),    # 3 thumb IP
        (cx + 158, cy - 68),    # 4 thumb TIP
        (cx + 62, cy - 110),    # 5 index MCP
        (cx + 66, cy - 165),    # 6
        (cx + 68, cy - 210),    # 7
        (cx + 70, cy - 248),    # 8 index TIP
        (cx + 18, cy - 122),    # 9 middle MCP
        (cx + 18, cy - 182),    # 10
        (cx + 18, cy - 230),    # 11
        (cx + 18, cy - 270),    # 12 middle TIP
        (cx - 28, cy - 114),    # 13 ring MCP
        (cx - 28, cy - 168),    # 14
        (cx - 28, cy - 214),    # 15
        (cx - 28, cy - 252),    # 16 ring TIP
        (cx - 72, cy - 96),     # 17 pinky MCP
        (cx - 72, cy - 140),    # 18
        (cx - 72, cy - 178),    # 19
        (cx - 72, cy - 210),    # 20 pinky TIP
    ]

    if mirror_left:
        img = cv2.flip(img, 1)
        px_lm = [(w - x, y) for (x, y) in px_lm]

    lm_norm = [[round(x / float(w), 5), round(y / float(h), 5)] for (x, y) in px_lm]
    return img, lm_norm


def test_landmark_mask_blocks_background_painting_completely():
    """CRITICAL regression for palmistry.mp4: 0% of traced lines may ever land on the wall painting!"""
    img, lm_norm = _synthetic_palm_and_painting(mirror_left=False)
    res = pv.analyze_palm_image(image_b64=_b64_jpg(img), side="right", landmarks=lm_norm, handedness="right")

    assert res["version"] == "3.0"
    assert res["engine"] == "landmarks_v3"
    assert res["quality"] in ("ok", "partial")
    assert res["focused_preview"] and res["focused_preview"].startswith("data:image/jpeg;base64,")
    assert res["enhanced_preview"] and res["enhanced_preview"].startswith("data:image/jpeg;base64,")
    assert res["palm_mask_preview"] and res["palm_mask_preview"].startswith("data:image/jpeg;base64,")
    assert len(res["palm_polygon"]) >= 7
    assert len(res["overlay_lines"]) >= 2

    # Assert EVERY SINGLE traced point across ALL lines sits strictly inside the palm region (NEVER x < 0.42 wall painting!)
    poly_px = np.array([[p[0] * 960, p[1] * 640] for p in res["palm_polygon"]], dtype=np.float32)
    for name, info in res["overlay_lines"].items():
        for (nx, ny) in info["points"]:
            assert nx > 0.44, f"Line '{name}' leaked onto background painting at x={nx:.3f}!"
            inside = cv2.pointPolygonTest(poly_px, (float(nx * 960), float(ny * 640)), True)
            assert inside >= -2.5, f"Line '{name}' point ({nx:.3f},{ny:.3f}) escaped anatomical palm polygon (dist={inside:.1f})!"


def test_handedness_mirror_symmetry():
    """Right and mirrored Left palms with exact landmarks MUST classify consistent principal lines."""
    img_r, lm_r = _synthetic_palm_and_painting(mirror_left=False)
    img_l, lm_l = _synthetic_palm_and_painting(mirror_left=True)

    res_r = pv.analyze_palm_image(image_b64=_b64_jpg(img_r), side="unknown", landmarks=lm_r)
    res_l = pv.analyze_palm_image(image_b64=_b64_jpg(img_l), side="unknown", landmarks=lm_l)

    assert res_r["side"] == "right"
    assert res_l["side"] == "left"
    assert len(res_r["overlay_lines"]) >= 2
    assert len(res_l["overlay_lines"]) >= 2


def test_hardened_fallback_rejects_cluttered_wall_painting_scene():
    """Without landmarks, a cluttered wall-painting touching the frame MUST return retake with 0 false lines."""
    img = np.full((640, 960, 3), (200, 206, 214), dtype=np.uint8)
    # Huge warm beige wall/painting spanning two edges
    img[0:520, 0:780] = (138, 178, 222)
    cv2.line(img, (80, 0), (80, 500), (40, 48, 60), 6)
    cv2.line(img, (0, 260), (760, 260), (40, 48, 60), 6)

    res = pv.analyze_palm_image(image_b64=_b64_jpg(img), side="right", landmarks=None)
    assert res["quality"] == "retake"
    assert res["overlay_lines"] == {}
    assert res["findings"] == []


def test_geodesic_tracer_preserves_curved_arc_order():
    """BFS tree-diameter ordering keeps a curved C-shaped Life arc monotonically ordered."""
    canvas = np.zeros((160, 160), dtype=np.uint8)
    pts_true = np.array([[110, 20], [90, 45], [65, 78], [58, 112], [68, 142]], np.int32)
    cv2.polylines(canvas, [pts_true], False, 255, 1)
    ys, xs = np.where(canvas > 0)
    ordered = pv._order_component_geodesic(xs, ys)
    # Ensure endpoints are the actual top (y<=25) and bottom (y>=135) extremes, never scrambled middle!
    end_ys = sorted([float(ordered[0, 1]), float(ordered[-1, 1])])
    assert end_ys[0] <= 24.0 and end_ys[1] >= 138.0


def test_api_palm_scan_landmarks_and_report_schema():
    client = TestClient(app_mod.api)
    img, lm_norm = _synthetic_palm_and_painting(mirror_left=False)
    b64 = _b64_jpg(img)

    # Malformed landmarks must return HTTP 400 cleanly
    bad = client.post("/api/palm/scan", json={"image": b64, "landmarks": [[0.5, 0.5]]})
    assert bad.status_code == 400

    # Valid landmarks succeed with focused bokeh preview + V3 engine tag
    ok = client.post("/api/palm/scan", json={"image": b64, "side": "right", "landmarks": lm_norm})
    assert ok.status_code == 200
    data = ok.json()
    assert data["engine"] == "landmarks_v3"
    assert data["focused_preview"] is not None

    # Verify /api/palm returns exact `name`, `tradition`, `text`, and `comparison` keys expected by palm_studio.js
    eval_resp = client.post(
        "/api/palm",
        json={
            "mode": "compare",
            "register": "saral",
            "palms": [{
                "image_id": "1",
                "side": "right",
                "findings": [{"id": "1sun", "feature": "sun", "state": "visible", "confidence": "high", "tag": "clear_ring"}],
            }],
        },
    )
    assert eval_resp.status_code == 200
    ev = eval_resp.json()
    readings = ev["palms"][0]["readings"]
    assert readings and readings[0]["name"] and readings[0]["tradition"] and readings[0]["text"]
    assert ev["comparison"] and ev["comparison"][0]["indian_view"] and ev["comparison"][0]["western_view"]
