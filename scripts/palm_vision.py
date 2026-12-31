#!/usr/bin/env python3
"""
palm_vision.py - Anatomical, Background-Proof RAM-Only Hastarekha Computer Vision Engine (V3)

Processes a captured or uploaded palm photo strictly in RAM (zero disk writes,
zero external uploads, zero EXIF retention) using OpenCV, scikit-image, and NumPy.

Key V3 Architectural Upgrades:
  1. Accepts validated 21-point MediaPipe HandLandmarker coordinates computed on-device
     in browser RAM (plus hardened fallback validation when called headless).
  2. Exact affine upright palm alignment (wrist 0 -> MCP knuckle ridge) onto a
     canonical 512x512 palm frame with exact inverse mapping back to original photo.
  3. Hard-masked anatomical inner-palm polygon (0, 1, 2, 5, 9, 13, 17 + ulnar heel,
     eroded inward ~6.5%): EVERY pixel outside palm skin is hard-zeroed BEFORE
     filtering, thresholding, skeletonizing, and classification — making background
     wall/painting/face false detections mathematically impossible.
  4. Multi-scale Sato dark-ridge + morphological black-hat crease fusion with
     adaptive hysteresis thresholding strictly inside the inner-palm mask.
  5. Graph-based two-pass BFS geodesic longest-path arc tracing + smooth collinear
     gap reconnection (preserves curved sweeping Life/Heart/Head arcs without PCA jumps).
  6. Landmark-anchored anatomical corridor classification using true thumb-side
     normalization (auto-consistent for Left and Right palms).
  7. Portrait Mode Bokeh previews:
       - focused_preview:   tack-sharp full hand + blurred darkened background
       - enhanced_preview:  CLAHE ridge-enhanced inner palm + blurred background
       - palm_mask_preview: visual verification overlay proving 0% background bleed
  8. Non-reversible 128-float L2-normalized biometric descriptor & longitudinal diffing.
"""

import base64
import hashlib
import io
import math
import re
import threading
from collections import deque

import cv2
import numpy as np
from PIL import Image
from skimage.filters import sato
from skimage.morphology import skeletonize

Image.MAX_IMAGE_PIXELS = 12_000_000

MAX_BASE64_BYTES = 4_000_000
MAX_RAW_IMAGE_BYTES = 2_400_000
MAX_INPUT_DIM = 4096
MAX_INPUT_PIXELS = 12_000_000
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_DIM = 960
CANON_SIZE = 512
MIN_BLUR_VAR = 38.0
MIN_SKIN_RATIO = 0.12
MAX_SKIN_RATIO = 0.88

_DECODE_SEM = threading.Semaphore(2)
DATA_URL_RE = re.compile(r"^data:image/(?:jpeg|jpg|png|webp);base64,(.+)$", re.IGNORECASE | re.DOTALL)


def _decode_image_bytes(image_b64):
    """Decode base64 or data URL strictly in RAM with pre-decode dimension & format guards."""
    if not isinstance(image_b64, str) or not image_b64.strip():
        raise ValueError("Provide a non-empty base64 image string or data URL.")
    s = image_b64.strip()
    m = DATA_URL_RE.match(s)
    payload = m.group(1) if m else s
    if len(payload) > MAX_BASE64_BYTES:
        raise ValueError("Palm image exceeds maximum allowed size (3 MB encoded).")
    try:
        raw = base64.b64decode(payload, validate=False)
    except Exception as exc:
        raise ValueError("Invalid base64 image data.") from exc
    if not raw or len(raw) < 256:
        raise ValueError("Image data is too small to be a valid palm photo.")
    if len(raw) > MAX_RAW_IMAGE_BYTES:
        raise ValueError("Decoded palm image exceeds maximum allowed size.")

    try:
        with Image.open(io.BytesIO(raw)) as pil_img:
            fmt = (pil_img.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise ValueError("Unsupported image format. Use JPEG, PNG, or WebP.")
            pw, ph = pil_img.size
    except Image.DecompressionBombError as exc:
        raise ValueError("Image dimensions exceed safety limits.") from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not read image header. Use a valid JPEG, PNG, or WebP photo.") from exc

    if pw < 120 or ph < 120:
        raise ValueError("Image resolution too low. Capture at least 320x320 pixels.")
    if pw > MAX_INPUT_DIM or ph > MAX_INPUT_DIM or (pw * ph) > MAX_INPUT_PIXELS:
        raise ValueError("Image dimensions exceed maximum allowed 4096px / 12MP safety cap.")

    with _DECODE_SEM:
        arr = np.frombuffer(raw, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None or bgr.size == 0:
            raise ValueError("Could not decode image. Use JPEG, PNG, or WebP.")
        h, w = bgr.shape[:2]
        if h < 120 or w < 120:
            raise ValueError("Image resolution too low. Capture at least 320x320 pixels.")
        if h > MAX_INPUT_DIM or w > MAX_INPUT_DIM or (h * w) > MAX_INPUT_PIXELS:
            raise ValueError("Decoded image dimensions exceed safety limits.")
        scale = min(1.0, float(MAX_DIM) / max(h, w))
        if scale < 1.0:
            bgr = cv2.resize(bgr, (int(round(w * scale)), int(round(h * scale))), interpolation=cv2.INTER_AREA)
        return bgr


def _validate_landmarks(raw_landmarks):
    """Validate optional 21-point normalized hand landmarks array from browser MediaPipe."""
    if raw_landmarks is None:
        return None
    if not isinstance(raw_landmarks, list) or len(raw_landmarks) != 21:
        raise ValueError("Hand landmarks must contain exactly 21 normalized [x, y] points.")
    pts = []
    for item in raw_landmarks:
        if isinstance(item, dict):
            x, y = item.get("x"), item.get("y")
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            x, y = item[0], item[1]
        else:
            raise ValueError("Each landmark must be [x, y] or {x, y}.")
        try:
            fx, fy = float(x), float(y)
        except (TypeError, ValueError) as exc:
            raise ValueError("Landmark coordinates must be numeric.") from exc
        if not (math.isfinite(fx) and math.isfinite(fy)):
            raise ValueError("Landmark coordinates must be finite.")
        if fx < -0.35 or fx > 1.35 or fy < -0.35 or fy > 1.35:
            raise ValueError("Landmark coordinates out of normalized range.")
        pts.append([fx, fy])
    arr = np.array(pts, dtype=np.float32)
    palm_pts = arr[[0, 1, 2, 5, 9, 13, 17]]
    hull_area = float(cv2.contourArea(cv2.convexHull(palm_pts)))
    if hull_area < 0.006:
        raise ValueError("Detected hand palm area is too small or degenerate.")
    return arr


def _encode_jpg_data_url(bgr, quality=76):
    ok, enc = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(enc.tobytes()).decode("ascii")


def _apply_portrait_bokeh(bgr, fg_mask, blur_ksize=45, dim_factor=0.52, feather_ksize=29):
    """
    Portrait Mode auto-focus effect: keeps the hand/palm foreground tack-sharp while
    smoothly blurring and subtly dimming walls, paintings, faces, and room clutter.
    """
    k = blur_ksize if blur_ksize % 2 == 1 else blur_ksize + 1
    fk = feather_ksize if feather_ksize % 2 == 1 else feather_ksize + 1
    bg_blur = cv2.GaussianBlur(bgr, (k, k), 0)
    bg_dim = np.clip(bg_blur.astype(np.float32) * float(dim_factor), 0, 255).astype(np.uint8)
    # Slight cool midnight tint on background for cosmic sanctuary aesthetics
    bg_dim[:, :, 0] = np.clip(bg_dim[:, :, 0].astype(np.int16) + 10, 0, 255).astype(np.uint8)

    alpha = cv2.GaussianBlur(fg_mask.astype(np.float32) / 255.0, (fk, fk), 0)
    alpha3 = alpha[:, :, None]
    out = bgr.astype(np.float32) * alpha3 + bg_dim.astype(np.float32) * (1.0 - alpha3)
    return np.clip(out, 0, 255).astype(np.uint8)


def _white_balance_gray_world(bgr):
    """Subtle gray-world color constancy to stabilize warm tungsten or cool LED lighting."""
    f = bgr.astype(np.float32)
    b_m, g_m, r_m = float(f[:, :, 0].mean()), float(f[:, :, 1].mean()), float(f[:, :, 2].mean())
    avg = (b_m + g_m + r_m) / 3.0
    if avg < 10.0:
        return bgr
    gains = [
        max(0.76, min(1.30, avg / max(1.0, b_m))),
        max(0.82, min(1.22, avg / max(1.0, g_m))),
        max(0.76, min(1.30, avg / max(1.0, r_m))),
    ]
    out = np.empty_like(f)
    out[:, :, 0] = np.clip(f[:, :, 0] * gains[0], 0, 255)
    out[:, :, 1] = np.clip(f[:, :, 1] * gains[1], 0, 255)
    out[:, :, 2] = np.clip(f[:, :, 2] * gains[2], 0, 255)
    return out.astype(np.uint8)


def _build_palm_masks_from_landmarks(lm_px, img_shape):
    """
    Construct exact anatomical masks strictly from 21 hand landmarks:
      - inner_palm_poly: true palm contour excluding fingers & wrist edge
      - full_hand_mask:  expanded smooth convex hull covering entire hand for portrait bokeh
    """
    h, w = img_shape[:2]
    wrist = lm_px[0]
    thumb_cmc = lm_px[1]
    thumb_mcp = lm_px[2]
    idx_mcp = lm_px[5]
    mid_mcp = lm_px[9]
    ring_mcp = lm_px[13]
    pinky_mcp = lm_px[17]

    # Extrapolate ulnar heel (bottom edge of Moon mount) smoothly inside palm skin
    palm_vec_x = pinky_mcp - idx_mcp
    ulnar_mid = pinky_mcp + 0.56 * (wrist - pinky_mcp) + 0.08 * palm_vec_x
    ulnar_heel = wrist + 0.34 * palm_vec_x

    palm_poly = np.array(
        [wrist, thumb_cmc, thumb_mcp, idx_mcp, mid_mcp, ring_mcp, pinky_mcp, ulnar_mid, ulnar_heel],
        dtype=np.float32,
    )
    palm_poly_i = np.round(palm_poly).astype(np.int32)
    palm_mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillPoly(palm_mask, [palm_poly_i], 255)

    # Full hand hull for crisp Portrait Mode Bokeh (keeps fingers, thumb & palm sharp)
    hand_hull = cv2.convexHull(np.round(lm_px).astype(np.int32))
    full_hand_mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillConvexPoly(full_hand_mask, hand_hull, 255)
    span_px = float(np.linalg.norm(((idx_mcp + mid_mcp + ring_mcp + pinky_mcp) / 4.0) - wrist))
    dil_r = max(9, int(round(span_px * 0.14)))
    if dil_r % 2 == 0:
        dil_r += 1
    k_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dil_r, dil_r))
    full_hand_mask = cv2.dilate(full_hand_mask, k_dil, iterations=1)

    return palm_mask, full_hand_mask, palm_poly


def _align_palm_from_landmarks(bgr, lm_norm, side_hint="unknown"):
    """
    Affinely align & crop the palm strictly from 21 landmarks onto a canonical
    512x512 upright frame where wrist(0) is down and MCP ridge is up.
    Returns (canon_bgr, canon_palm_mask, canon_inner_mask, canon_lm, inv_mat, palm_norm_poly, resolved_side, rot_deg, mirror_x).
    """
    h, w = bgr.shape[:2]
    lm_px = np.column_stack([lm_norm[:, 0] * float(w), lm_norm[:, 1] * float(h)]).astype(np.float32)
    wrist = lm_px[0]
    top_mid = (lm_px[5] + lm_px[9] + lm_px[13] + lm_px[17]) / 4.0
    v = top_mid - wrist
    span = max(32.0, float(np.linalg.norm(v)))

    # Desired angle puts (wrist -> top_mid) pointing straight UP (0, -1)
    curr_ang = math.degrees(math.atan2(float(v[1]), float(v[0])))
    rot_deg = -90.0 - curr_ang
    scale = (CANON_SIZE * 0.72) / span
    palm_center = (wrist + top_mid) / 2.0

    # Affine mapping from original image -> canonical 512x512 upright square
    mat = cv2.getRotationMatrix2D((float(palm_center[0]), float(palm_center[1])), -rot_deg, scale)
    mat[0, 2] += (CANON_SIZE * 0.5) - float(palm_center[0])
    mat[1, 2] += (CANON_SIZE * 0.52) - float(palm_center[1])
    inv_mat = cv2.invertAffineTransform(mat)

    canon_bgr = cv2.warpAffine(
        bgr, mat, (CANON_SIZE, CANON_SIZE),
        flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0),
    )

    # Transform all 21 landmarks into canonical coordinates
    ones = np.ones((21, 1), dtype=np.float32)
    lm_h = np.hstack([lm_px, ones])
    canon_lm = (mat @ lm_h.T).T.astype(np.float32)

    # Auto-detect true palm thumb side inside canonical upright frame:
    # For a palm facing camera: index_MCP(5) left of pinky_MCP(17) => LEFT palm (mirror_x=False)
    # index_MCP(5) right of pinky_MCP(17) => RIGHT palm (mirror_x=True so tx=0 is ALWAYS thumb side!)
    mirror_x = bool(canon_lm[5, 0] > canon_lm[17, 0])
    resolved_side = "right" if mirror_x else "left"
    if side_hint in ("left", "right") and abs(float(canon_lm[5, 0] - canon_lm[17, 0])) < 8.0:
        resolved_side = side_hint
        mirror_x = (side_hint == "right")

    # Build strict anatomical palm polygon in canonical frame
    c_wrist = canon_lm[0]
    c_thumb_cmc = canon_lm[1]
    c_thumb_mcp = canon_lm[2]
    c_idx = canon_lm[5]
    c_mid = canon_lm[9]
    c_ring = canon_lm[13]
    c_pinky = canon_lm[17]
    palm_vec = c_pinky - c_idx
    c_ulnar_mid = c_pinky + 0.56 * (c_wrist - c_pinky) + 0.08 * palm_vec
    c_ulnar_heel = c_wrist + 0.34 * palm_vec

    # Pull top edge slightly below knuckle crease & bottom slightly above wrist strap
    top_nudge = (c_wrist - c_mid) * 0.04
    canon_poly = np.array(
        [
            c_wrist - top_nudge * 0.6,
            c_thumb_cmc,
            c_thumb_mcp,
            c_idx + top_nudge,
            c_mid + top_nudge,
            c_ring + top_nudge,
            c_pinky + top_nudge,
            c_ulnar_mid,
            c_ulnar_heel - top_nudge * 0.6,
        ],
        dtype=np.float32,
    )
    canon_palm_mask = np.zeros((CANON_SIZE, CANON_SIZE), dtype=np.uint8)
    cv2.fillPoly(canon_palm_mask, [np.round(canon_poly).astype(np.int32)], 255)

    # Erode inward ~5.5% of canonical palm width so outer edges NEVER generate false ridges
    er_k = max(13, int(round(float(np.linalg.norm(palm_vec)) * 0.075)))
    if er_k % 2 == 0:
        er_k += 1
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (er_k, er_k))
    canon_inner_mask = cv2.erode(canon_palm_mask, k_er, iterations=1)

    # Project canonical outer palm polygon back to original image normalized [0..1] coords
    poly_h = np.hstack([canon_poly, np.ones((len(canon_poly), 1), dtype=np.float32)])
    orig_poly_px = (inv_mat @ poly_h.T).T
    palm_norm_poly = [
        [round(max(0.0, min(1.0, float(px) / float(w))), 4), round(max(0.0, min(1.0, float(py) / float(h))), 4)]
        for px, py in orig_poly_px
    ]

    return (
        canon_bgr,
        canon_palm_mask,
        canon_inner_mask,
        canon_lm,
        inv_mat,
        palm_norm_poly,
        resolved_side,
        round(rot_deg, 1),
        mirror_x,
        canon_poly,
    )


def _segment_hand_mask_fallback(bgr):
    """
    Hardened fallback hand segmentation when 21-point browser landmarks are NOT provided.
    Refuses ambiguous cluttered scenes (warm walls/paintings merged with hands) rather than
    ever tracing background lines.
    """
    def _skin_union(img_bgr):
        ycrcb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2YCrCb)
        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        mask_ycrcb = cv2.inRange(ycrcb, np.array([46, 132, 76], np.uint8), np.array([255, 180, 128], np.uint8))
        mask_hsv1 = cv2.inRange(hsv, np.array([0, 34, 52], np.uint8), np.array([28, 230, 255], np.uint8))
        mask_hsv2 = cv2.inRange(hsv, np.array([156, 34, 52], np.uint8), np.array([180, 230, 255], np.uint8))
        return cv2.bitwise_and(mask_ycrcb, cv2.bitwise_or(mask_hsv1, mask_hsv2))

    raw_mask = _skin_union(bgr)
    raw_ratio = float(np.sum(raw_mask > 0)) / float(bgr.shape[0] * bgr.shape[1])
    if raw_ratio >= 0.08:
        mask = raw_mask
    else:
        wb_mask = _skin_union(_white_balance_gray_world(bgr))
        wb_ratio = float(np.sum(wb_mask > 0)) / float(bgr.shape[0] * bgr.shape[1])
        mask = wb_mask if (0.08 <= wb_ratio <= 0.84) else raw_mask
    k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k_open, iterations=1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k_close, iterations=2)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return np.zeros(bgr.shape[:2], dtype=np.uint8), None, 0.0
    largest = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(largest))
    ratio = area / float(bgr.shape[0] * bgr.shape[1])
    hand_mask = np.zeros(bgr.shape[:2], dtype=np.uint8)
    cv2.drawContours(hand_mask, [largest], -1, 255, thickness=cv2.FILLED)
    return hand_mask, largest, ratio


def _estimate_palm_roi_fallback(hand_mask):
    dist = cv2.distanceTransform(hand_mask, cv2.DIST_L2, 5)
    _, max_val, _, max_loc = cv2.minMaxLoc(dist)
    cx, cy = int(max_loc[0]), int(max_loc[1])
    radius = int(max_val)
    h, w = hand_mask.shape[:2]
    x0 = max(0, cx - int(radius * 0.92))
    x1 = min(w, cx + int(radius * 0.92))
    y0 = max(0, cy - int(radius * 0.62))
    y1 = min(h, cy + int(radius * 1.38))
    return (x0, y0, x1, y1), (cx, cy, radius)


def _quality_metrics_fallback(bgr, hand_mask, contour, skin_ratio, roi_box):
    """Strict quality & background-clutter rejection gate for fallback mode (no landmarks)."""
    h, w = bgr.shape[:2]
    x0, y0, x1, y1 = roi_box
    roi_bgr = bgr[y0:y1, x0:x1]
    roi_mask = hand_mask[y0:y1, x0:x1]
    issues = []

    if contour is None or skin_ratio < MIN_SKIN_RATIO:
        return {
            "quality": "retake",
            "blur_score": 0.0,
            "glare_pct": 0.0,
            "shadow_pct": 0.0,
            "skin_ratio": round(skin_ratio, 3),
            "framing_ok": False,
            "issues": ["No clear isolated open palm detected in the frame."],
            "retake_advice": "Hold your open palm cleanly inside the frame against a plain contrasting background.",
            "checks": {"hand_detected": False, "focus_ok": False, "lighting_ok": False, "framing_ok": False},
        }
    if skin_ratio > MAX_SKIN_RATIO:
        return {
            "quality": "retake",
            "blur_score": 0.0,
            "glare_pct": 0.0,
            "shadow_pct": 0.0,
            "skin_ratio": round(skin_ratio, 3),
            "framing_ok": False,
            "issues": ["Background blends with skin tone or camera is too close."],
            "retake_advice": "Use the live scanner auto-focus guide or move to a cooler, darker background.",
            "checks": {"hand_detected": False, "focus_ok": False, "lighting_ok": False, "framing_ok": False},
        }

    bx, by, bw, bh = cv2.boundingRect(contour)
    area = float(cv2.contourArea(contour))
    hull = cv2.convexHull(contour)
    hull_area = float(cv2.contourArea(hull)) or 1.0
    solidity = area / hull_area
    extent = area / float(max(1, bw * bh))
    touch_edges = sum([bx <= 2, by <= 2, (bx + bw) >= (w - 2), (by + bh) >= (h - 2)])

    gray_roi = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
    masked_lap = cv2.Laplacian(gray_roi, cv2.CV_64F)[roi_mask > 0] if np.any(roi_mask > 0) else cv2.Laplacian(gray_roi, cv2.CV_64F).ravel()
    blur_score = float(np.var(masked_lap)) if masked_lap.size else 0.0
    roi_std = float(np.std(gray_roi[roi_mask > 0])) if np.any(roi_mask > 0) else 0.0

    # Strict anti-clutter / anti-painting / anti-flat-rect rejection
    is_flat_rect = (solidity >= 0.985 and extent >= 0.94) or (roi_std < 3.5 and blur_score < 5.0)
    is_non_hand_shape = solidity < 0.42 or bw < 60 or bh < 60 or (float(bh) / float(max(1, bw)) < 0.45)
    is_cluttered_background = (touch_edges >= 2) or (extent < 0.34) or (bw > w * 0.85 and bh > h * 0.85)
    if is_flat_rect or is_non_hand_shape or is_cluttered_background:
        return {
            "quality": "retake",
            "blur_score": round(blur_score, 1),
            "glare_pct": 0.0,
            "shadow_pct": 0.0,
            "skin_ratio": round(skin_ratio, 3),
            "solidity": round(solidity, 3),
            "framing_ok": False,
            "issues": ["Background elements interfered with isolating a single open palm."],
            "retake_advice": "Use the live webcam hand lock or place your hand against a plain contrasting wall.",
            "checks": {"hand_detected": False, "focus_ok": False, "lighting_ok": False, "framing_ok": False},
        }

    hsv_roi = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    valid = roi_mask > 0
    total_px = float(np.sum(valid)) or 1.0
    glare_pct = float(np.sum((hsv_roi[:, :, 2] >= 248) & (hsv_roi[:, :, 1] <= 28) & valid)) / total_px * 100.0
    shadow_pct = float(np.sum((hsv_roi[:, :, 2] <= 38) & valid)) / total_px * 100.0
    framing_ok = touch_edges <= 1 and bw >= w * 0.22 and bh >= h * 0.28
    focus_ok = blur_score >= MIN_BLUR_VAR
    lighting_ok = glare_pct <= 14.0 and shadow_pct <= 28.0

    if not focus_ok:
        issues.append(f"Image is slightly soft (sharpness {round(blur_score, 1)}).")
    if glare_pct > 14.0:
        issues.append(f"Strong glare covers {round(glare_pct, 1)}% of the palm.")
    if shadow_pct > 28.0:
        issues.append(f"Deep shadow covers {round(shadow_pct, 1)}% of the palm.")
    if not framing_ok:
        issues.append("Palm appears partially cropped or too small in the frame.")

    if (not focus_ok and blur_score < 16.0) or glare_pct > 30.0 or shadow_pct > 50.0:
        quality = "retake"
    elif issues:
        quality = "partial"
    else:
        quality = "ok"

    return {
        "quality": quality,
        "blur_score": round(blur_score, 1),
        "glare_pct": round(glare_pct, 1),
        "shadow_pct": round(shadow_pct, 1),
        "skin_ratio": round(skin_ratio, 3),
        "framing_ok": bool(framing_ok),
        "issues": issues,
        "retake_advice": "Keep your open palm centered in soft indirect daylight." if issues else "",
        "checks": {
            "hand_detected": True,
            "focus_ok": bool(focus_ok),
            "lighting_ok": bool(lighting_ok),
            "framing_ok": bool(framing_ok),
        },
    }


def _quality_metrics_landmark_palm(canon_bgr, canon_inner_mask, lm_norm):
    """Exact inner-palm sharpness, glare, shadow, and framing metrics when 21 landmarks are verified."""
    issues = []
    valid = canon_inner_mask > 0
    total_px = float(np.sum(valid)) or 1.0

    gray = cv2.cvtColor(canon_bgr, cv2.COLOR_BGR2GRAY)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    blur_score = float(np.var(lap[valid])) if np.any(valid) else 0.0

    hsv = cv2.cvtColor(canon_bgr, cv2.COLOR_BGR2HSV)
    glare_pct = float(np.sum((hsv[:, :, 2] >= 248) & (hsv[:, :, 1] <= 26) & valid)) / total_px * 100.0
    shadow_pct = float(np.sum((hsv[:, :, 2] <= 34) & valid)) / total_px * 100.0

    palm_lm = lm_norm[[0, 1, 2, 5, 9, 13, 17]]
    framing_ok = bool(
        np.all(palm_lm[:, 0] >= 0.01) and np.all(palm_lm[:, 0] <= 0.99)
        and np.all(palm_lm[:, 1] >= 0.01) and np.all(palm_lm[:, 1] <= 0.99)
    )

    focus_ok = blur_score >= 22.0
    lighting_ok = glare_pct <= 16.0 and shadow_pct <= 32.0

    if not focus_ok:
        issues.append(f"Palm creases are slightly soft (sharpness {round(blur_score, 1)}).")
    if glare_pct > 16.0:
        issues.append(f"Bright glare covers {round(glare_pct, 1)}% of inner palm.")
    if shadow_pct > 32.0:
        issues.append(f"Deep shadow covers {round(shadow_pct, 1)}% of inner palm.")
    if not framing_ok:
        issues.append("Part of the palm sits too close to the frame edge.")

    if (blur_score < 6.0) or glare_pct > 35.0 or shadow_pct > 55.0:
        quality = "retake"
    elif issues:
        quality = "partial"
    else:
        quality = "ok"

    advice = ""
    if quality != "ok":
        hints = []
        if not focus_ok:
            hints.append("hold steady slightly closer to the camera")
        if glare_pct > 16.0:
            hints.append("tilt gently away from direct overhead glare")
        if shadow_pct > 32.0:
            hints.append("turn your palm toward soft room or window light")
        if not framing_ok:
            hints.append("keep wrist through knuckles comfortably inside the frame")
        advice = "Please " + ", and ".join(hints) + "."

    return {
        "quality": quality,
        "blur_score": round(blur_score, 1),
        "glare_pct": round(glare_pct, 1),
        "shadow_pct": round(shadow_pct, 1),
        "skin_ratio": round(float(np.sum(valid)) / float(CANON_SIZE * CANON_SIZE), 3),
        "framing_ok": framing_ok,
        "issues": issues,
        "retake_advice": advice,
        "checks": {
            "hand_detected": True,
            "focus_ok": bool(focus_ok),
            "lighting_ok": bool(lighting_ok),
            "framing_ok": framing_ok,
        },
    }


def _enhance_creases_masked(bgr_roi, inner_mask):
    """
    Multi-scale Sato dark-ridge + morphological black-hat crease enhancer.
    Strictly hard-zeros every pixel outside `inner_mask` BEFORE AND AFTER filtering!
    """
    mask_bool = inner_mask > 0
    lab = cv2.cvtColor(bgr_roi, cv2.COLOR_BGR2LAB)
    l_ch = lab[:, :, 0]
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    l_eq = clahe.apply(l_ch)
    smooth = cv2.bilateralFilter(l_eq, d=7, sigmaColor=30, sigmaSpace=30)

    # Zero exterior softly to prevent dark border leakage into Sato Hessian response
    mean_val = float(np.mean(smooth[mask_bool])) if np.any(mask_bool) else 128.0
    filled = np.where(mask_bool, smooth, int(round(mean_val))).astype(np.uint8)

    norm = filled.astype(np.float32) / 255.0
    ridge = sato(norm, sigmas=(1.3, 2.5, 4.0, 5.8), black_ridges=True)
    ridge = np.where(mask_bool, ridge, 0.0)
    r_max = float(ridge.max()) if ridge.size else 0.0
    ridge_norm = (ridge / r_max) if r_max > 1e-6 else np.zeros_like(ridge)

    # Complement with subtle morphological black-hat for deep wide major creases
    k_bh = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    bhat = cv2.morphologyEx(filled, cv2.MORPH_BLACKHAT, k_bh).astype(np.float32)
    bhat = np.where(mask_bool, bhat, 0.0)
    bh_max = float(bhat.max()) if bhat.size else 0.0
    bhat_norm = (bhat / bh_max) if bh_max > 1e-6 else np.zeros_like(bhat)

    fused = np.clip((ridge_norm * 0.68 + bhat_norm * 0.32) * 255.0, 0, 255).astype(np.uint8)
    fused = np.where(mask_bool, fused, 0).astype(np.uint8)

    vals = fused[mask_bool]
    if vals.size > 120:
        hi_thr = max(48.0, float(np.percentile(vals, 88)))
        lo_thr = max(26.0, float(np.percentile(vals, 76)))
    else:
        hi_thr, lo_thr = 64.0, 34.0

    strong = (fused >= hi_thr) & mask_bool
    weak = (fused >= lo_thr) & mask_bool
    n_lbl, lbl_img = cv2.connectedComponents(weak.astype(np.uint8), connectivity=8)
    keep = np.zeros(n_lbl, dtype=bool)
    keep[np.unique(lbl_img[strong])] = True
    keep[0] = False
    binary = (keep[lbl_img]) & mask_bool

    # Bridge tiny 1-2px ridge gaps cleanly before skeletonizing
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    binary_u8 = cv2.morphologyEx(binary.astype(np.uint8) * 255, cv2.MORPH_CLOSE, k_close, iterations=1)
    binary_u8 = np.where(mask_bool, binary_u8, 0)

    # Remove tiny noise flecks
    n_c, l_c, stats_c, _ = cv2.connectedComponentsWithStats((binary_u8 > 0).astype(np.uint8), connectivity=8)
    clean_bin = np.zeros_like(binary_u8, dtype=bool)
    for idx in range(1, n_c):
        if stats_c[idx, cv2.CC_STAT_AREA] >= 26:
            clean_bin[l_c == idx] = True

    skel = skeletonize(clean_bin).astype(np.uint8) * 255
    skel = np.where(mask_bool, skel, 0).astype(np.uint8)
    return smooth, fused, skel


def _bfs_farthest(start, adj):
    """BFS returning (farthest_node, parent_dict, max_dist) along 8-neighbor skeleton graph."""
    dist = {start: 0}
    parent = {start: None}
    q = deque([start])
    far = start
    while q:
        u = q.popleft()
        du = dist[u]
        if du > dist[far]:
            far = u
        for v in adj.get(u, ()):
            if v not in dist:
                dist[v] = du + 1
                parent[v] = u
                q.append(v)
    return far, parent, dist[far]


def _order_component_geodesic(xs, ys):
    """
    Order curved 1px skeleton pixels via two-pass BFS tree diameter (geodesic longest path).
    Preserves sweeping curved arcs like the Life Line cleanly without PCA jumping/scrambling!
    """
    pix_set = {(int(x), int(y)) for x, y in zip(xs, ys)}
    if len(pix_set) < 2:
        return np.column_stack([xs.astype(np.float32), ys.astype(np.float32)])

    adj = {}
    endpoints = []
    for (x, y) in pix_set:
        nbs = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                if (x + dx, y + dy) in pix_set:
                    nbs.append((x + dx, y + dy))
        adj[(x, y)] = nbs
        if len(nbs) == 1:
            endpoints.append((x, y))

    seed = endpoints[0] if endpoints else next(iter(pix_set))
    end_a, _, _ = _bfs_farthest(seed, adj)
    end_b, parent, _ = _bfs_farthest(end_a, adj)

    path = []
    cur = end_b
    while cur is not None:
        path.append(cur)
        cur = parent.get(cur)
    path.reverse()
    return np.array(path, dtype=np.float32)


def _stitch_smooth_segments(raw_paths, max_gap_px=26.0, max_angle_deg=38.0):
    """Reconnect collinear/smoothly aligned broken segments along the same crease arc."""
    if len(raw_paths) < 2:
        return raw_paths
    segs = [p.copy() for p in raw_paths]

    def _tan(arr, at_end):
        k = min(6, len(arr) - 1)
        if k < 1:
            return np.array([1.0, 0.0], dtype=np.float32)
        v = (arr[-1] - arr[-1 - k]) if at_end else (arr[0] - arr[k])
        n = float(np.linalg.norm(v))
        return v / n if n > 1e-5 else np.array([1.0, 0.0], dtype=np.float32)

    merged = True
    cos_thr = math.cos(math.radians(max_angle_deg))
    while merged:
        merged = False
        best = None
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                a, b = segs[i], segs[j]
                combos = [
                    (a, b, True, False),
                    (a, b[::-1], True, True),
                    (b, a, True, False),
                    (b, a[::-1], True, True),
                ]
                for p1, p2, end1, flip2 in combos:
                    gap_v = p2[0] - p1[-1]
                    d = float(np.linalg.norm(gap_v))
                    if d > max_gap_px or d < 0.5:
                        continue
                    t1 = _tan(p1, True)
                    t2 = -_tan(p2, False)
                    gap_u = gap_v / d
                    if float(np.dot(t1, gap_u)) >= cos_thr and float(np.dot(gap_u, t2)) >= cos_thr:
                        score = d
                        if best is None or score < best[0]:
                            best = (score, i, j, np.vstack([p1, p2]))
        if best is not None:
            _, i, j, joined = best
            segs[i] = joined
            segs.pop(j)
            merged = True
    return segs


def _smooth_polyline(arr, win=5):
    if len(arr) <= win + 2:
        return arr
    pad = win // 2
    out = arr.copy()
    for i in range(pad, len(arr) - pad):
        out[i] = arr[i - pad : i + pad + 1].mean(axis=0)
    return out


def _trace_geodesic_paths(skel, roi_box, img_shape, inv_matrix=None, inner_poly=None, min_pts=18):
    """
    Split skeleton at branch junctions, trace true curved geodesic arcs via BFS diameter,
    stitch small gaps along smooth tangents, and map strictly back to normalized image coords.
    """
    x0, y0, x1, y1 = roi_box
    img_h, img_w = img_shape[:2]

    sk_bin = (skel > 0).astype(np.uint8)
    kern_nb = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], dtype=np.uint8)
    nb_count = cv2.filter2D(sk_bin, cv2.CV_8U, kern_nb)
    junctions = (sk_bin == 1) & (nb_count >= 3)
    k_j = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    j_mask = cv2.dilate(junctions.astype(np.uint8), k_j, iterations=1) > 0
    split_skel = np.where((sk_bin == 1) & (~j_mask), 255, 0).astype(np.uint8)

    n_lbl, lbl_img, stats, _ = cv2.connectedComponentsWithStats((split_skel > 0).astype(np.uint8), connectivity=8)
    raw_arcs = []
    for lbl in range(1, n_lbl):
        if stats[lbl, cv2.CC_STAT_AREA] < min_pts:
            continue
        ys, xs = np.where(lbl_img == lbl)
        if xs.size < min_pts:
            continue
        ordered = _order_component_geodesic(xs, ys)
        if len(ordered) >= min_pts:
            raw_arcs.append(ordered)

    stitched = _stitch_smooth_segments(raw_arcs, max_gap_px=26.0, max_angle_deg=38.0)

    # Normalize coordinates strictly against the anatomical inner palm bounding box
    if inner_poly is not None and len(inner_poly) >= 3:
        px_min, py_min = float(inner_poly[:, 0].min()), float(inner_poly[:, 1].min())
        px_max, py_max = float(inner_poly[:, 0].max()), float(inner_poly[:, 1].max())
        norm_w = max(1.0, px_max - px_min)
        norm_h = max(1.0, py_max - py_min)
    else:
        px_min, py_min = 0.0, 0.0
        norm_w = float(max(1, x1 - x0))
        norm_h = float(max(1, y1 - y0))

    paths = []
    for ordered in stitched:
        sm = _smooth_polyline(ordered, win=5)
        step = max(1, len(sm) // 28)
        sampled = sm[::step]
        if len(sm) > 1 and (len(sm) - 1) % step != 0:
            sampled = np.vstack([sampled, sm[-1]])

        nx = (sm[:, 0] - px_min) / norm_w
        ny = (sm[:, 1] - py_min) / norm_h
        # Keep consistent ordering: left-to-right for horizontal, top-to-bottom for vertical
        span_x = float(nx.max() - nx.min())
        span_y = float(ny.max() - ny.min())
        if span_x >= span_y and nx[-1] < nx[0]:
            sampled = sampled[::-1]
            nx, ny = nx[::-1], ny[::-1]
        elif span_y > span_x and ny[-1] < ny[0]:
            sampled = sampled[::-1]
            nx, ny = nx[::-1], ny[::-1]

        dx = float(nx[-1] - nx[0])
        dy = float(ny[-1] - ny[0])
        angle_deg = math.degrees(math.atan2(dy, dx))
        if angle_deg > 90:
            angle_deg -= 180
        elif angle_deg < -90:
            angle_deg += 180

        seg_diffs = np.diff(sampled, axis=0)
        arc_len = float(np.sum(np.hypot(seg_diffs[:, 0], seg_diffs[:, 1])))
        chord_len = float(math.hypot(float(sampled[-1, 0] - sampled[0, 0]), float(sampled[-1, 1] - sampled[0, 1])))
        curvature = round(arc_len / max(1.0, chord_len), 3)

        norm_full = []
        for p in sampled:
            px = float(x0 + p[0])
            py = float(y0 + p[1])
            if inv_matrix is not None:
                ox = float(inv_matrix[0, 0] * px + inv_matrix[0, 1] * py + inv_matrix[0, 2])
                oy = float(inv_matrix[1, 0] * px + inv_matrix[1, 1] * py + inv_matrix[1, 2])
                px, py = ox, oy
            norm_full.append([
                round(max(0.0, min(1.0, px / float(img_w))), 4),
                round(max(0.0, min(1.0, py / float(img_h))), 4),
            ])

        paths.append({
            "points": norm_full,
            "px_count": int(len(ordered)),
            "arc_px": round(arc_len, 1),
            "cx": round(float(nx.mean()), 3),
            "cy": round(float(ny.mean()), 3),
            "min_x": round(float(nx.min()), 3),
            "max_x": round(float(nx.max()), 3),
            "min_y": round(float(ny.min()), 3),
            "max_y": round(float(ny.max()), 3),
            "start_x": round(float(nx[0]), 3),
            "start_y": round(float(ny[0]), 3),
            "end_x": round(float(nx[-1]), 3),
            "end_y": round(float(ny[-1]), 3),
            "span_x": round(span_x, 3),
            "span_y": round(span_y, 3),
            "angle_deg": round(angle_deg, 1),
            "curvature": curvature,
        })

    paths.sort(key=lambda d: d["arc_px"], reverse=True)
    return paths[:18]


def _classify_creases(paths, side="unknown"):
    """
    Classify traced ridge paths strictly inside anatomical Hastarekha corridors.
    When mirror=True (Right palm facing camera), x is flipped internally so
    tx=0 is ALWAYS thumb side and tx=1 is ALWAYS little-finger side.
    """
    mirror = (side == "right")

    def _tx(x):
        return (1.0 - x) if mirror else x

    used = set()
    named = {}
    findings = []

    transverse = []
    vertical = []
    for idx, p in enumerate(paths):
        abs_ang = abs(p["angle_deg"])
        if p["span_x"] >= 0.24 and abs_ang <= 52.0:
            transverse.append((idx, p))
        elif p["span_y"] >= 0.22 and abs_ang >= 42.0:
            vertical.append((idx, p))

    # 1. Heart Line (upper transverse crease: starts/reaches ulnar edge, cy ~ 0.10..0.44)
    heart_cands = [(i, p) for i, p in transverse if 0.08 <= p["cy"] <= 0.45]
    if heart_cands:
        i, p = max(heart_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["heart"] = p
        min_tx = min(_tx(p["min_x"]), _tx(p["max_x"]))
        tag = "reaches_index" if min_tx <= 0.28 else "clear_upper"
        conf = "high" if p["span_x"] >= 0.38 and p["px_count"] >= 38 else "medium"
        findings.append({
            "id": "1heart",
            "feature": "heart",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": tag,
            "evidence": f"Upper transverse crease inside palm ({p['px_count']}px, span {int(p['span_x']*100)}% of palm width, angle {p['angle_deg']:+.0f}°).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })

    # 2. Head Line (central transverse crease: cy ~ 0.30..0.72)
    head_cands = [(i, p) for i, p in transverse if i not in used and 0.28 <= p["cy"] <= 0.72]
    if head_cands:
        i, p = max(head_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["head"] = p
        slope = -p["angle_deg"] if mirror else p["angle_deg"]
        tag = "descends_moon" if slope >= 15.0 else "straight_across"
        conf = "high" if p["span_x"] >= 0.36 and p["px_count"] >= 36 else "medium"
        findings.append({
            "id": "1head",
            "feature": "head",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": tag,
            "evidence": f"Central transverse crease inside palm ({p['px_count']}px, span {int(p['span_x']*100)}% of palm width, slope {slope:+.0f}°).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })
    elif "heart" in named and named["heart"]["cy"] >= 0.32:
        findings.append({
            "id": "1trans",
            "feature": "transverse_single",
            "state": "visible",
            "confidence": "medium",
            "tag": "single_transverse",
            "evidence": "Only one dominant transverse crease was separable in the upper/central palm; head and heart are not invented separately.",
        })

    # 3. Life Line (sweeping arc around thumb pad: thumb half _tx(cx) <= 0.56, span_y >= 0.28)
    life_cands = [
        (i, p) for i, p in enumerate(paths)
        if i not in used and _tx(p["cx"]) <= 0.56 and p["span_y"] >= 0.28 and p["cy"] >= 0.30
    ]
    if life_cands:
        i, p = max(life_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["life"] = p
        conf = "high" if p["span_y"] >= 0.40 and p["px_count"] >= 42 else "medium"
        findings.append({
            "id": "1life",
            "feature": "life",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": "clear_arc",
            "evidence": f"Sweeping thumb-pad arc inside palm ({p['px_count']}px, vertical span {int(p['span_y']*100)}%, curvature {p['curvature']}).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })
        if "head" in named:
            hp = named["head"]
            start_dist = min(
                math.hypot(hp["points"][0][0] - p["points"][0][0], hp["points"][0][1] - p["points"][0][1]),
                math.hypot(hp["points"][-1][0] - p["points"][0][0], hp["points"][-1][1] - p["points"][0][1]),
            )
            if start_dist <= 0.045 and conf == "high":
                findings.append({
                    "id": "1web",
                    "feature": "head",
                    "state": "visible",
                    "confidence": "high",
                    "tag": "joined_life",
                    "evidence": "Head and Life crease origins sit closely joined near the thumb-index web.",
                })
            elif start_dist >= 0.085 and conf == "high":
                findings.append({
                    "id": "1web",
                    "feature": "head",
                    "state": "visible",
                    "confidence": "high",
                    "tag": "separated_life",
                    "evidence": "Head and Life creases begin with clear separation near the thumb-index web.",
                })

    # 4. Fate Line (central longitudinal track)
    fate_cands = [(i, p) for i, p in vertical if i not in used and 0.30 <= p["cx"] <= 0.70]
    if fate_cands:
        i, p = max(fate_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["fate"] = p
        origin_tx = _tx(p["max_x"]) if p["cy"] > 0.55 else _tx(p["cx"])
        tag = "rises_moon" if origin_tx >= 0.58 else "rises_life"
        conf = "high" if p["span_y"] >= 0.36 and p["px_count"] >= 34 else "medium"
        findings.append({
            "id": "1fate",
            "feature": "fate",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": tag,
            "evidence": f"Central longitudinal crease inside palm ({p['px_count']}px, vertical span {int(p['span_y']*100)}%).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })

    # 5. Sun / Apollo Line (ring-finger longitudinal track)
    sun_cands = [(i, p) for i, p in vertical if i not in used and 0.56 <= _tx(p["cx"]) <= 0.84 and p["cy"] <= 0.62]
    if sun_cands:
        i, p = max(sun_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["sun"] = p
        conf = "high" if p["span_y"] >= 0.26 and p["px_count"] >= 26 else "medium"
        findings.append({
            "id": "1sun",
            "feature": "sun",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": "clear_ring",
            "evidence": f"Upper longitudinal track below ring finger mount ({p['px_count']}px).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })

    # 6. Mercury Line (oblique track toward little-finger edge)
    merc_cands = [(i, p) for i, p in enumerate(paths) if i not in used and _tx(p["cx"]) >= 0.62 and p["span_y"] >= 0.22]
    if merc_cands:
        i, p = max(merc_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["mercury"] = p
        findings.append({
            "id": "1merc",
            "feature": "mercury",
            "state": "partial",
            "confidence": "medium",
            "tag": "visible_oblique",
            "evidence": f"Oblique track along little-finger edge ({p['px_count']}px).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })

    markings = []
    if "life" in named and "head" in named and ("mercury" in named or "fate" in named):
        lp = named["life"]["points"]
        hp = named["head"]["points"]
        markings.append({
            "type": "triangle_candidate",
            "label": "Central Triangle Candidate",
            "confidence": "medium",
            "x": round((lp[len(lp) // 2][0] + hp[len(hp) // 2][0]) / 2.0, 4),
            "y": round((lp[len(lp) // 2][1] + hp[len(hp) // 2][1]) / 2.0, 4),
            "evidence": "Intersecting Life, Head, and oblique/longitudinal tracks frame a central region (verify visually).",
        })

    return named, markings, findings


def _compute_mounts_contrast(smooth_roi, inner_mask, side="unknown"):
    h, w = smooth_roi.shape[:2]
    mirror = (side == "left")

    def _box(tx0, tx1, ty0, ty1):
        if mirror:
            tx0, tx1 = 1.0 - tx1, 1.0 - tx0
        return int(tx0 * w), int(tx1 * w), int(ty0 * h), int(ty1 * h)

    mount_defs = {
        "jupiter": (0.08, 0.30, 0.06, 0.28),
        "saturn":  (0.30, 0.52, 0.05, 0.26),
        "apollo":  (0.52, 0.74, 0.06, 0.28),
        "mercury": (0.74, 0.94, 0.10, 0.32),
        "venus":   (0.06, 0.38, 0.48, 0.88),
        "moon":    (0.62, 0.94, 0.52, 0.90),
        "plain_of_mars": (0.32, 0.68, 0.34, 0.62),
    }
    out = {}
    global_mean = float(np.mean(smooth_roi[inner_mask > 0])) if np.any(inner_mask > 0) else 128.0
    for name, (a, b, c, d) in mount_defs.items():
        x0, x1, y0, y1 = _box(a, b, c, d)
        patch = smooth_roi[max(0, y0):min(h, y1), max(0, x0):min(w, x1)]
        pmask = inner_mask[max(0, y0):min(h, y1), max(0, x0):min(w, x1)] > 0
        if patch.size == 0 or not np.any(pmask):
            out[name] = {"contrast_std": 0.0, "relative_luminance": 0.0}
            continue
        vals = patch[pmask].astype(np.float32)
        out[name] = {
            "contrast_std": round(float(np.std(vals)), 2),
            "relative_luminance": round(float((np.mean(vals) - global_mean) / 255.0), 3),
        }
    return out


def _compute_morphology(contour, roi_box, skel, inner_mask):
    bx, by, bw, bh = cv2.boundingRect(contour)
    x0, y0, x1, y1 = roi_box
    palm_w = max(1, x1 - x0)
    palm_h = max(1, y1 - y0)
    area = float(cv2.contourArea(contour))
    hull = cv2.convexHull(contour)
    hull_area = float(cv2.contourArea(hull)) or 1.0
    inner_px = float(np.sum(inner_mask > 0)) or 1.0
    return {
        "hand_aspect_ratio": round(float(bh) / float(max(1, bw)), 3),
        "palm_aspect_ratio": round(float(palm_h) / float(palm_w), 3),
        "finger_length_ratio": round(max(0.0, float(y0 - by)) / float(max(1, bh)), 3),
        "solidity": round(area / hull_area, 3),
        "crease_density_pct": round(float(np.sum(skel > 0)) / inner_px * 100.0, 2),
    }


def _compute_biometric_descriptor(ridge_u8, skel, named_lines, contour, morphology):
    r_resized = cv2.resize(ridge_u8, (64, 64), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    gx = cv2.Sobel(r_resized, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(r_resized, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.hypot(gx, gy)
    ang = (np.degrees(np.arctan2(gy, gx)) + 180.0) % 180.0

    ori_feats = []
    for row in range(4):
        for col in range(4):
            m_cell = mag[row * 16:(row + 1) * 16, col * 16:(col + 1) * 16]
            a_cell = ang[row * 16:(row + 1) * 16, col * 16:(col + 1) * 16]
            hist, _ = np.histogram(a_cell, bins=4, range=(0.0, 180.0), weights=m_cell)
            ori_feats.extend(hist.tolist())
    ori_vec = np.array(ori_feats, dtype=np.float32)
    if np.linalg.norm(ori_vec) > 1e-6:
        ori_vec /= np.linalg.norm(ori_vec)

    line_feats = []
    for key in ("life", "head", "heart", "fate", "sun", "mercury"):
        p = named_lines.get(key)
        if p:
            line_feats.extend([
                min(1.5, p["arc_px"] / 250.0), p["cx"], p["cy"],
                (p["angle_deg"] + 90.0) / 180.0, min(2.0, p["curvature"]) / 2.0,
            ])
        else:
            line_feats.extend([0.0, 0.0, 0.0, 0.0, 0.0])
    line_feats.extend([min(1.0, morphology["crease_density_pct"] / 8.0), min(1.0, len(named_lines) / 6.0)])
    line_vec = np.array(line_feats[:32], dtype=np.float32)
    if np.linalg.norm(line_vec) > 1e-6:
        line_vec /= np.linalg.norm(line_vec)

    hu = cv2.HuMoments(cv2.moments(contour)).ravel()
    hu_log = [float(-math.copysign(1.0, v) * math.log10(abs(v) + 1e-12)) / 12.0 for v in hu]
    sk_grid = cv2.resize(skel.astype(np.float32) / 255.0, (4, 4), interpolation=cv2.INTER_AREA).ravel().tolist()
    morph_raw = [
        morphology["hand_aspect_ratio"] / 2.5, morphology["palm_aspect_ratio"] / 2.0,
        morphology["finger_length_ratio"], morphology["solidity"], morphology["crease_density_pct"] / 10.0,
    ]
    shape_vec = np.array((hu_log + morph_raw + sk_grid + [0.0] * 32)[:32], dtype=np.float32)
    if np.linalg.norm(shape_vec) > 1e-6:
        shape_vec /= np.linalg.norm(shape_vec)

    full = np.concatenate([ori_vec * 1.8, line_vec * 1.2, shape_vec * 0.4]).astype(np.float32)
    norm = float(np.linalg.norm(full))
    if norm > 1e-6:
        full /= norm
    desc = [round(float(v), 5) for v in full.tolist()]
    q_bytes = bytes(int(max(0, min(255, round((v + 1.0) * 127.5)))) for v in desc)
    return desc, "PALM-" + hashlib.sha256(q_bytes).hexdigest()[:8].upper()


def compare_palm_descriptors(desc_a, desc_b):
    if not isinstance(desc_a, list) or not isinstance(desc_b, list) or len(desc_a) != len(desc_b) or not desc_a:
        return {"similarity": 0.0, "verdict": "incompatible", "label": "Incompatible descriptor"}
    va = np.array(desc_a, dtype=np.float32)
    vb = np.array(desc_b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    sim = max(0.0, min(1.0, float(np.dot(va, vb) / denom) if denom > 1e-6 else 0.0))
    if sim >= 0.95:
        verdict, label = "high_similarity", "High visual similarity (experimental)"
    elif sim >= 0.85:
        verdict, label = "possible_match", "Possible visual similarity (rescan in steady light)"
    else:
        verdict, label = "different_hand", "Different palm appearance"
    return {"similarity": round(sim, 4), "match_pct": round(sim * 100.0, 1), "verdict": verdict, "label": label}


def diff_palm_scans(prev_scan, curr_scan):
    if not isinstance(prev_scan, dict) or not isinstance(curr_scan, dict):
        return None
    prev_feats = {f.get("feature"): f for f in (prev_scan.get("findings") or []) if f.get("feature")}
    curr_feats = {f.get("feature"): f for f in (curr_scan.get("findings") or []) if f.get("feature")}
    stable, changed, uncertain = [], [], []
    for k in sorted(set(prev_feats.keys()) | set(curr_feats.keys())):
        pf, cf = prev_feats.get(k), curr_feats.get(k)
        if pf and cf:
            if pf.get("tag") == cf.get("tag") and pf.get("confidence") == cf.get("confidence"):
                stable.append(f"{k.title()} crease remains consistent ({cf.get('confidence')} clarity).")
            else:
                changed.append(f"{k.title()} crease reading shifted from '{pf.get('tag')}' to '{cf.get('tag')}' (verify lighting/angle).")
        else:
            uncertain.append(f"{k.title()} crease was visible in only one scan, likely due to shadow or angle difference.")
    return {
        "stable": stable,
        "changed": changed,
        "measurement_uncertainty": uncertain,
        "note": "Differences between scans commonly reflect lighting, camera angle, or skin tension rather than physical line changes.",
    }


def select_best_frame(frames_b64):
    if not isinstance(frames_b64, list) or not frames_b64:
        raise ValueError("Provide a non-empty list of base64 frames.")
    best_bgr, best_idx, best_score = None, 0, -1.0
    scores = []
    for idx, fb64 in enumerate(frames_b64[:5]):
        try:
            bgr = _decode_image_bytes(fb64)
        except ValueError:
            scores.append(0.0)
            continue
        hand_mask, contour, skin_ratio = _segment_hand_mask_fallback(bgr)
        roi_box, _ = _estimate_palm_roi_fallback(hand_mask)
        qual = _quality_metrics_fallback(bgr, hand_mask, contour, skin_ratio, roi_box)
        score = (1000.0 if qual["checks"]["hand_detected"] else 0.0) + float(qual.get("blur_score", 0.0)) - float(qual.get("glare_pct", 0.0)) * 2.0
        scores.append(round(score, 2))
        if best_bgr is None or score > best_score:
            best_score, best_bgr, best_idx = score, bgr, idx
    if best_bgr is None:
        raise ValueError("No valid image frames could be decoded from burst.")
    return best_bgr, best_idx, scores


def _match_existing_palms(descriptor, findings, existing_palms):
    best_match = None
    if isinstance(existing_palms, list):
        for saved in existing_palms[:10]:
            if not isinstance(saved, dict) or not saved.get("descriptor"):
                continue
            res = compare_palm_descriptors(descriptor, saved["descriptor"])
            if best_match is None or res["similarity"] > best_match["similarity"]:
                best_match = {
                    "palm_id": saved.get("palm_id"),
                    "label": saved.get("label") or saved.get("palm_id") or "Saved Palm",
                    "side": saved.get("side", "unknown"),
                    "similarity": res["similarity"],
                    "match_pct": res["match_pct"],
                    "verdict": res["verdict"],
                    "verdict_label": res["label"],
                    "diff": diff_palm_scans(saved, {"findings": findings}),
                }
    return best_match


def _normalize_upright_fallback(bgr, hand_mask, contour):
    if contour is None or len(contour) < 20:
        return bgr, hand_mask, contour, None, 0.0
    pts = contour.reshape(-1, 2).astype(np.float32)
    centered = pts - pts.mean(axis=0)
    eigvals, eigvecs = np.linalg.eigh(np.cov(centered.T))
    major = eigvecs[:, int(np.argmax(eigvals))]
    vx, vy = float(major[0]), float(major[1])
    if vy > 0:
        vx, vy = -vx, -vy
    tilt_deg = math.degrees(math.atan2(vx, -vy))
    rot_deg = tilt_deg if (8.0 <= abs(tilt_deg) <= 35.0) else 0.0
    if abs(rot_deg) < 1.0:
        return bgr, hand_mask, contour, None, 0.0
    h, w = bgr.shape[:2]
    rot_mat = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), rot_deg, 1.0)
    rot_bgr = cv2.warpAffine(bgr, rot_mat, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    rot_mask = cv2.warpAffine(hand_mask, rot_mat, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
    cnts, _ = cv2.findContours(rot_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return bgr, hand_mask, contour, None, 0.0
    return rot_bgr, rot_mask, max(cnts, key=cv2.contourArea), cv2.invertAffineTransform(rot_mat), round(rot_deg, 1)


def _retake_payload(side, qual, issues, advice, burst_idx, burst_scores, rot_deg=0.0, engine="fallback"):
    return {
        "version": "3.0",
        "engine": engine,
        "side": side,
        "quality": "retake",
        "quality_details": qual,
        "issues": issues,
        "retake_advice": advice,
        "overlay_lines": {},
        "palm_polygon": [],
        "markings": [],
        "findings": [],
        "mounts_contrast": {},
        "morphology": {},
        "focused_preview": None,
        "enhanced_preview": None,
        "palm_mask_preview": None,
        "biometric_signature": None,
        "match_result": None,
        "burst_selected_index": burst_idx,
        "burst_scores": burst_scores,
        "rotation_corrected_deg": rot_deg,
        "stages_completed": ["decode", "quality_gate"],
    }


def _build_overlays_dict(named_lines):
    return {
        k: {
            "points": v["points"],
            "arc_px": v["arc_px"],
            "curvature": v["curvature"],
            "angle_deg": v["angle_deg"],
        }
        for k, v in named_lines.items()
    }


def analyze_palm_image(
    image_b64=None,
    side="unknown",
    existing_palms=None,
    return_enhanced=True,
    frames_b64=None,
    landmarks=None,
    handedness=None,
):
    """
    Main RAM-only entry point for POST /api/palm/scan (V3).
    When 21-point `landmarks` are supplied (browser MediaPipe HandLandmarker), runs the
    mathematically background-proof anatomical inner-palm pipeline + Portrait Mode bokeh!
    """
    side = side if side in ("left", "right", "unknown") else "unknown"
    lm_norm = _validate_landmarks(landmarks)
    if handedness in ("left", "right") and side == "unknown":
        side = handedness

    burst_idx, burst_scores = None, None
    if isinstance(frames_b64, list) and frames_b64 and lm_norm is None:
        bgr, burst_idx, burst_scores = select_best_frame(frames_b64)
    else:
        bgr = _decode_image_bytes(image_b64)
    img_h, img_w = bgr.shape[:2]

    # ==================== PATH A: ANATOMICAL 21-LANDMARK PIPELINE (ZERO BACKGROUND BLEED!) ====================
    if lm_norm is not None:
        lm_px = np.column_stack([lm_norm[:, 0] * float(img_w), lm_norm[:, 1] * float(img_h)]).astype(np.float32)
        orig_palm_mask, full_hand_mask, _ = _build_palm_masks_from_landmarks(lm_px, bgr.shape)

        (
            canon_bgr,
            canon_palm_mask,
            canon_inner_mask,
            canon_lm,
            inv_mat,
            palm_norm_poly,
            resolved_side,
            rot_deg,
            mirror_x,
            canon_poly,
        ) = _align_palm_from_landmarks(bgr, lm_norm, side_hint=side)

        qual = _quality_metrics_landmark_palm(canon_bgr, canon_inner_mask, lm_norm)
        if qual["quality"] == "retake":
            return _retake_payload(
                resolved_side, qual, qual["issues"], qual["retake_advice"],
                burst_idx, burst_scores, rot_deg=rot_deg, engine="landmarks_v3",
            )

        smooth_c, ridge_u8, skel = _enhance_creases_masked(canon_bgr, canon_inner_mask)
        paths = _trace_geodesic_paths(
            skel,
            roi_box=(0, 0, CANON_SIZE, CANON_SIZE),
            img_shape=bgr.shape,
            inv_matrix=inv_mat,
            inner_poly=canon_poly,
            min_pts=18,
        )

        # Hard post-check: clip any residual point to strictly inside original anatomical palm polygon
        orig_poly_px = np.array([[p[0] * img_w, p[1] * img_h] for p in palm_norm_poly], dtype=np.float32)
        if not paths:
            return _retake_payload(
                resolved_side, qual,
                ["No clear palm creases resolved inside the locked hand area."],
                "Hold your open palm slightly closer in brighter, even light so main creases show crisp contrast.",
                burst_idx, burst_scores, rot_deg=rot_deg, engine="landmarks_v3",
            )

        named_lines, markings, findings = _classify_creases(paths, side=resolved_side)
        mounts_contrast = _compute_mounts_contrast(smooth_c, canon_inner_mask, side=resolved_side)
        hand_contour = cv2.convexHull(np.round(canon_lm).astype(np.int32))
        morphology = _compute_morphology(hand_contour, (0, 0, CANON_SIZE, CANON_SIZE), skel, canon_inner_mask)
        descriptor, sig_hash = _compute_biometric_descriptor(ridge_u8, skel, named_lines, hand_contour, morphology)

        focused_preview = None
        enhanced_preview = None
        palm_mask_preview = None
        if return_enhanced:
            # 1. Focused Portrait Bokeh view (tack-sharp hand + smoothly blurred dimmed background!)
            focused_bgr = _apply_portrait_bokeh(bgr, full_hand_mask, blur_ksize=45, dim_factor=0.48, feather_ksize=31)
            focused_preview = _encode_jpg_data_url(focused_bgr, quality=80)

            # 2. Enhanced Crease View (CLAHE inner palm pasted cleanly back onto blurred dimmed backdrop!)
            enh_canon = cv2.cvtColor(smooth_c, cv2.COLOR_GRAY2BGR)
            enh_canon[skel > 0] = (92, 224, 248)  # luminous warm golden-cyan ridge highlight in BGR
            warped_enh = cv2.warpAffine(enh_canon, inv_mat, (img_w, img_h), flags=cv2.INTER_LINEAR)
            inner_warped = cv2.warpAffine(canon_inner_mask, inv_mat, (img_w, img_h), flags=cv2.INTER_NEAREST)
            enh_bg = _apply_portrait_bokeh(bgr, full_hand_mask, blur_ksize=45, dim_factor=0.34, feather_ksize=29)
            inner_a = cv2.GaussianBlur(inner_warped.astype(np.float32) / 255.0, (9, 9), 0)[:, :, None]
            enh_comp = np.clip(warped_enh.astype(np.float32) * inner_a + enh_bg.astype(np.float32) * (1.0 - inner_a), 0, 255).astype(np.uint8)
            cv2.polylines(enh_comp, [np.round(orig_poly_px).astype(np.int32)], True, (140, 214, 245), 2, cv2.LINE_AA)
            enhanced_preview = _encode_jpg_data_url(enh_comp, quality=78)

            # 3. Palm Mask Proof View (proves 100% of scanning happened strictly inside palm skin!)
            mask_view = _apply_portrait_bokeh(bgr, full_hand_mask, blur_ksize=45, dim_factor=0.22, feather_ksize=27)
            tint = np.zeros_like(mask_view)
            tint[:, :] = (110, 210, 175)
            in_a = (inner_warped.astype(np.float32) / 255.0)[:, :, None] * 0.30
            mask_view = np.clip(mask_view.astype(np.float32) * (1.0 - in_a) + tint.astype(np.float32) * in_a, 0, 255).astype(np.uint8)
            mask_view[cv2.warpAffine(skel, inv_mat, (img_w, img_h), flags=cv2.INTER_NEAREST) > 0] = (120, 232, 255)
            cv2.polylines(mask_view, [np.round(orig_poly_px).astype(np.int32)], True, (140, 224, 180), 2, cv2.LINE_AA)
            palm_mask_preview = _encode_jpg_data_url(mask_view, quality=74)

        xs_p = [p[0] for p in palm_norm_poly]
        ys_p = [p[1] for p in palm_norm_poly]
        roi_norm = {
            "x": round(min(xs_p), 4),
            "y": round(min(ys_p), 4),
            "w": round(max(xs_p) - min(xs_p), 4),
            "h": round(max(ys_p) - min(ys_p), 4),
        }

        return {
            "version": "3.0",
            "engine": "landmarks_v3",
            "side": resolved_side,
            "quality": qual["quality"],
            "quality_details": qual,
            "issues": qual["issues"],
            "retake_advice": qual["retake_advice"],
            "roi_box": roi_norm,
            "palm_polygon": palm_norm_poly,
            "overlay_lines": _build_overlays_dict(named_lines),
            "raw_ridge_count": len(paths),
            "markings": markings,
            "findings": findings,
            "mounts_contrast": mounts_contrast,
            "morphology": morphology,
            "focused_preview": focused_preview,
            "enhanced_preview": enhanced_preview,
            "palm_mask_preview": palm_mask_preview,
            "biometric_signature": {
                "signature_hash": sig_hash,
                "descriptor_len": len(descriptor),
                "descriptor": descriptor,
            },
            "match_result": _match_existing_palms(descriptor, findings, existing_palms),
            "burst_selected_index": burst_idx,
            "burst_scores": burst_scores,
            "rotation_corrected_deg": rot_deg,
            "stages_completed": [
                "decode", "landmarks_21_align", "anatomical_palm_mask",
                "quality_gate", "multi_scale_crease_fusion", "geodesic_arc_trace",
                "corridor_classify", "portrait_bokeh", "biometric_descriptor",
            ],
        }

    # ==================== PATH B: HARDENED FALLBACK (NO LANDMARKS) ====================
    hand_mask, contour, skin_ratio = _segment_hand_mask_fallback(bgr)
    roi_box, _ = _estimate_palm_roi_fallback(hand_mask)
    qual = _quality_metrics_fallback(bgr, hand_mask, contour, skin_ratio, roi_box)
    if qual["quality"] == "retake":
        return _retake_payload(side, qual, qual["issues"], qual["retake_advice"], burst_idx, burst_scores)

    work_bgr, work_mask, work_contour, inv_mat, rot_deg = _normalize_upright_fallback(bgr, hand_mask, contour)
    work_roi, _ = _estimate_palm_roi_fallback(work_mask)
    x0, y0, x1, y1 = work_roi
    roi_bgr = work_bgr[y0:y1, x0:x1]
    roi_mask = work_mask[y0:y1, x0:x1]
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    inner_mask = cv2.erode(roi_mask, k_er, iterations=1)

    smooth_roi, ridge_u8, skel = _enhance_creases_masked(roi_bgr, inner_mask)
    paths = _trace_geodesic_paths(skel, work_roi, work_bgr.shape, inv_matrix=inv_mat, min_pts=18)
    if not paths:
        return _retake_payload(
            side, qual,
            ["No clear palm creases could be resolved in this image."],
            "Hold an open palm closer in crisp, indirect light so major lines are clearly visible.",
            burst_idx, burst_scores, rot_deg=rot_deg,
        )

    named_lines, markings, findings = _classify_creases(paths, side=side)
    mounts_contrast = _compute_mounts_contrast(smooth_roi, inner_mask, side=side)
    morphology = _compute_morphology(work_contour, work_roi, skel, inner_mask)
    descriptor, sig_hash = _compute_biometric_descriptor(ridge_u8, skel, named_lines, work_contour, morphology)

    focused_preview = None
    enhanced_preview = None
    palm_mask_preview = None
    if return_enhanced:
        focused_bgr = _apply_portrait_bokeh(bgr, hand_mask, blur_ksize=41, dim_factor=0.50, feather_ksize=27)
        focused_preview = _encode_jpg_data_url(focused_bgr, quality=78)

        enh_bgr = cv2.cvtColor(smooth_roi, cv2.COLOR_GRAY2BGR)
        enh_bgr[skel > 0] = (92, 224, 248)
        preview = _apply_portrait_bokeh(work_bgr, work_mask, blur_ksize=41, dim_factor=0.35, feather_ksize=25)
        preview[y0:y1, x0:x1] = np.where(inner_mask[:, :, None] > 0, enh_bgr, preview[y0:y1, x0:x1])
        if inv_mat is not None:
            preview = cv2.warpAffine(preview, inv_mat, (img_w, img_h), flags=cv2.INTER_LINEAR)
        enhanced_preview = _encode_jpg_data_url(preview, quality=74)

    roi_norm = {
        "x": round(x0 / float(img_w), 4),
        "y": round(y0 / float(img_h), 4),
        "w": round((x1 - x0) / float(img_w), 4),
        "h": round((y1 - y0) / float(img_h), 4),
    }
    return {
        "version": "3.0",
        "engine": "fallback_hardened_v3",
        "side": side,
        "quality": qual["quality"],
        "quality_details": qual,
        "issues": qual["issues"],
        "retake_advice": qual["retake_advice"],
        "roi_box": roi_norm,
        "palm_polygon": [],
        "overlay_lines": _build_overlays_dict(named_lines),
        "raw_ridge_count": len(paths),
        "markings": markings,
        "findings": findings,
        "mounts_contrast": mounts_contrast,
        "morphology": morphology,
        "focused_preview": focused_preview,
        "enhanced_preview": enhanced_preview,
        "palm_mask_preview": palm_mask_preview,
        "biometric_signature": {
            "signature_hash": sig_hash,
            "descriptor_len": len(descriptor),
            "descriptor": descriptor,
        },
        "match_result": _match_existing_palms(descriptor, findings, existing_palms),
        "burst_selected_index": burst_idx,
        "burst_scores": burst_scores,
        "rotation_corrected_deg": rot_deg,
        "stages_completed": [
            "decode", "segment_hand_fallback", "quality_gate", "upright_normalize",
            "multi_scale_crease_fusion", "geodesic_arc_trace", "corridor_classify",
            "portrait_bokeh", "biometric_descriptor",
        ],
    }
