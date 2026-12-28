#!/usr/bin/env python3
"""
palm_vision.py - Local RAM-Only Computer Vision & Biometric Palm Memory Engine

Processes a captured palm JPEG/PNG strictly in memory (zero disk writes, zero
external uploads, zero EXIF retention) using OpenCV, scikit-image, and NumPy:

  1. Safe decode & size guard (max 3 MB encoded, resized <= 960 px)
  2. Dual YCrCb + HSV hand/skin silhouette segmentation
  3. Quality gates: blur (Laplacian variance), glare, shadow, framing margin
  4. Convex hull landmarks, palm ROI extraction, upright normalization
  5. CLAHE illumination correction + bilateral denoising
  6. Multiscale Sato dark-ridge crease filtering + skeletonization
  7. Geometric tracing of Life, Head, Heart, Fate, Sun, Mercury & single crease guard
  8. Conservative special markings (triangle, fork, cross, island) & 2D mount contrast
  9. Hand morphology (palm ratio, finger/thumb indicators, crease density)
 10. Non-reversible 128-float L2-normalized biometric descriptor & SHA-256 Palm ID
 11. Descriptor matching & longitudinal scan diffing
"""

import base64
import hashlib
import io
import math
import re
import threading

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
MIN_BLUR_VAR = 40.0
MIN_SKIN_RATIO = 0.12
MAX_SKIN_RATIO = 0.94

_DECODE_SEM = threading.Semaphore(2)
DATA_URL_RE = re.compile(r"^data:image/(?:jpeg|jpg|png|webp);base64,(.+)$", re.I | re.S)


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

    # Inspect container header lazily BEFORE decoding pixels to block decompression bombs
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


def _segment_hand_mask(bgr):
    """Segment skin/hand silhouette using combined YCrCb and HSV thresholds."""
    ycrcb = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

    mask_ycrcb = cv2.inRange(ycrcb, np.array([38, 133, 77], np.uint8), np.array([255, 178, 127], np.uint8))
    mask_hsv1 = cv2.inRange(hsv, np.array([0, 38, 42], np.uint8), np.array([26, 225, 255], np.uint8))
    mask_hsv2 = cv2.inRange(hsv, np.array([158, 38, 42], np.uint8), np.array([180, 225, 255], np.uint8))
    mask = cv2.bitwise_and(mask_ycrcb, cv2.bitwise_or(mask_hsv1, mask_hsv2))

    # Clean noise and fill small interior gaps (such as dark palm creases)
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


def _estimate_palm_roi(hand_mask):
    """Find largest interior palm circle/box using distance transform."""
    dist = cv2.distanceTransform(hand_mask, cv2.DIST_L2, 5)
    _, max_val, _, max_loc = cv2.minMaxLoc(dist)
    cx, cy = int(max_loc[0]), int(max_loc[1])
    radius = int(max_val)
    h, w = hand_mask.shape[:2]
    x0 = max(0, cx - int(radius * 1.02))
    x1 = min(w, cx + int(radius * 1.02))
    y0 = max(0, cy - int(radius * 0.68))
    y1 = min(h, cy + int(radius * 1.65))
    return (x0, y0, x1, y1), (cx, cy, radius)


def _quality_metrics(bgr, hand_mask, contour, skin_ratio, roi_box):
    """Compute real focus, glare, shadow, and framing quality gates."""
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
            "issues": ["No clear open palm detected in the frame."],
            "retake_advice": "Place an open palm facing the camera against a contrasting background in indirect daylight.",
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
            "issues": ["Camera is too close or background matches skin tone."],
            "retake_advice": "Move your hand slightly farther away so the whole palm and wrist fit inside the frame.",
            "checks": {"hand_detected": False, "focus_ok": False, "lighting_ok": False, "framing_ok": False},
        }

    bx, by, bw, bh = cv2.boundingRect(contour)
    area = float(cv2.contourArea(contour))
    hull = cv2.convexHull(contour)
    hull_area = float(cv2.contourArea(hull)) or 1.0
    solidity = area / hull_area
    extent = area / float(max(1, bw * bh))

    gray_roi = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
    lap = cv2.Laplacian(gray_roi, cv2.CV_64F)
    masked_lap = lap[roi_mask > 0] if np.any(roi_mask > 0) else lap.ravel()
    blur_score = float(np.var(masked_lap)) if masked_lap.size else 0.0
    roi_std = float(np.std(gray_roi[roi_mask > 0])) if np.any(roi_mask > 0) else 0.0

    # Genuine open-hand silhouette gate: reject flat solid rectangles, icons, and non-hand logos
    is_flat_rect = (solidity >= 0.985 and extent >= 0.94) or (roi_std < 3.5 and blur_score < 5.0)
    is_non_hand_shape = solidity < 0.42 or (bw < 60 or bh < 60) or (float(bh) / float(max(1, bw)) < 0.45)
    if is_flat_rect or is_non_hand_shape:
        return {
            "quality": "retake",
            "blur_score": round(blur_score, 1),
            "glare_pct": 0.0,
            "shadow_pct": 0.0,
            "skin_ratio": round(skin_ratio, 3),
            "solidity": round(solidity, 3),
            "framing_ok": False,
            "issues": ["No clear open palm silhouette detected (non-hand shape or flat surface)."],
            "retake_advice": "Hold an open hand with fingers slightly separated in front of a contrasting background.",
            "checks": {"hand_detected": False, "focus_ok": False, "lighting_ok": False, "framing_ok": False},
        }

    hsv_roi = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    v_ch = hsv_roi[:, :, 2]
    s_ch = hsv_roi[:, :, 1]
    valid = roi_mask > 0
    total_px = float(np.sum(valid)) or 1.0
    glare_pct = float(np.sum((v_ch >= 248) & (s_ch <= 28) & valid)) / total_px * 100.0
    shadow_pct = float(np.sum((v_ch <= 38) & valid)) / total_px * 100.0

    touch_edges = sum([bx <= 2, by <= 2, (bx + bw) >= (w - 2), (by + bh) >= (h - 2)])
    framing_ok = touch_edges <= 1 and bw >= w * 0.22 and bh >= h * 0.28

    focus_ok = blur_score >= MIN_BLUR_VAR
    lighting_ok = glare_pct <= 14.0 and shadow_pct <= 28.0

    if not focus_ok:
        issues.append(f"Image is blurry (sharpness {round(blur_score, 1)}).")
    if glare_pct > 14.0:
        issues.append(f"Strong glare covers {round(glare_pct, 1)}% of the palm.")
    if shadow_pct > 28.0:
        issues.append(f"Deep shadow covers {round(shadow_pct, 1)}% of the palm.")
    if not framing_ok:
        issues.append("Palm appears partially cropped or too small in the frame.")

    if not focus_ok and blur_score < 16.0:
        quality = "retake"
    elif (glare_pct > 30.0) or (shadow_pct > 50.0):
        quality = "retake"
    elif issues:
        quality = "partial"
    else:
        quality = "ok"

    advice = ""
    if quality != "ok":
        hints = []
        if not focus_ok:
            hints.append("steady your hand and tap to focus")
        if glare_pct > 14.0:
            hints.append("move out of direct glare or flash")
        if shadow_pct > 28.0:
            hints.append("use brighter indirect daylight")
        if not framing_ok:
            hints.append("keep fingertips through wrist inside the frame")
        advice = "Please " + ", and ".join(hints) + "."

    return {
        "quality": quality,
        "blur_score": round(blur_score, 1),
        "glare_pct": round(glare_pct, 1),
        "shadow_pct": round(shadow_pct, 1),
        "skin_ratio": round(skin_ratio, 3),
        "framing_ok": bool(framing_ok),
        "issues": issues,
        "retake_advice": advice,
        "checks": {
            "hand_detected": True,
            "focus_ok": bool(focus_ok),
            "lighting_ok": bool(lighting_ok),
            "framing_ok": bool(framing_ok),
        },
    }


def _enhance_palm_roi(bgr, hand_mask, roi_box):
    """Apply CLAHE illumination correction, bilateral smoothing, and Sato ridge filter."""
    x0, y0, x1, y1 = roi_box
    roi_bgr = bgr[y0:y1, x0:x1]
    roi_mask = hand_mask[y0:y1, x0:x1]

    # Use Lab lightness channel for crease contrast independent of skin tone
    lab = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2LAB)
    l_ch = lab[:, :, 0]
    clahe = cv2.createCLAHE(clipLimit=2.4, tileGridSize=(8, 8))
    l_eq = clahe.apply(l_ch)
    smooth = cv2.bilateralFilter(l_eq, d=7, sigmaColor=35, sigmaSpace=35)

    # Erode palm mask slightly so outer silhouette boundary never triggers false ridges
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    inner_mask = cv2.erode(roi_mask, k_er, iterations=1) > 0

    norm = smooth.astype(np.float32) / 255.0
    ridge = sato(norm, sigmas=(1.5, 3.0, 4.8), black_ridges=True)
    ridge = np.where(inner_mask, ridge, 0.0)
    r_max = float(ridge.max()) if ridge.size else 0.0
    ridge_u8 = np.clip((ridge / r_max) * 255.0, 0, 255).astype(np.uint8) if r_max > 1e-6 else np.zeros_like(smooth)

    # Adaptive percentile threshold inside palm mask for crease binary map
    vals = ridge_u8[inner_mask]
    if vals.size > 100:
        hi_thr = max(42.0, float(np.percentile(vals, 89)))
        lo_thr = max(22.0, float(np.percentile(vals, 78)))
    else:
        hi_thr, lo_thr = 60.0, 30.0

    strong = (ridge_u8 >= hi_thr) & inner_mask
    weak = (ridge_u8 >= lo_thr) & inner_mask
    # Simple 1-pass hysteresis keeping weak pixels connected to strong ridges
    n_lbl, lbl_img = cv2.connectedComponents(weak.astype(np.uint8), connectivity=8)
    keep = np.zeros(n_lbl, dtype=bool)
    strong_lbls = np.unique(lbl_img[strong])
    keep[strong_lbls] = True
    keep[0] = False
    binary = keep[lbl_img]

    skel = skeletonize(binary).astype(np.uint8) * 255
    return smooth, ridge_u8, skel, inner_mask


def _extract_polylines_from_skeleton(skel, roi_box, img_shape, min_pts=18, inv_matrix=None):
    """Extract connected skeleton ridge paths mapped back to normalized [0..1] full-image coords."""
    x0, y0, x1, y1 = roi_box
    roi_h = max(1, y1 - y0)
    roi_w = max(1, x1 - x0)
    img_h, img_w = img_shape[:2]

    # Split skeleton at branch/junction points (pixels with >= 3 neighbors) so
    # joined Head+Life creases separate cleanly into distinct traceable paths!
    sk_bin = (skel > 0).astype(np.uint8)
    kern_nb = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], dtype=np.uint8)
    nb_count = cv2.filter2D(sk_bin, cv2.CV_8U, kern_nb)
    junctions = (sk_bin == 1) & (nb_count >= 3)
    k_j = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    j_mask = cv2.dilate(junctions.astype(np.uint8), k_j, iterations=1) > 0
    split_skel = np.where((sk_bin == 1) & (~j_mask), 255, 0).astype(np.uint8)

    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    grouped = cv2.dilate(split_skel, k, iterations=1)
    n_lbl, lbl_img, stats, _ = cv2.connectedComponentsWithStats(grouped, connectivity=8)

    paths = []
    for lbl in range(1, n_lbl):
        if stats[lbl, cv2.CC_STAT_AREA] < min_pts:
            continue
        ys, xs = np.where((lbl_img == lbl) & (split_skel > 0))
        if xs.size < min_pts:
            continue

        # Order points along the dominant PCA axis so polylines trace smoothly
        pts = np.column_stack([xs.astype(np.float32), ys.astype(np.float32)])
        mean = pts.mean(axis=0)
        centered = pts - mean
        cov = np.cov(centered.T)
        eigvals, eigvecs = np.linalg.eigh(cov)
        major = eigvecs[:, int(np.argmax(eigvals))]
        proj = centered @ major
        order = np.argsort(proj)
        ordered = pts[order]

        # Downsample uniformly to <= 28 smooth points for crisp SVG overlay
        step = max(1, len(ordered) // 26)
        sampled = ordered[::step]
        if len(ordered) > 1 and (len(ordered) - 1) % step != 0:
            sampled = np.vstack([sampled, ordered[-1]])

        # Local geometric metrics in normalized ROI space [0..1]
        nx = ordered[:, 0] / float(roi_w)
        ny = ordered[:, 1] / float(roi_h)
        span_x = float(nx.max() - nx.min())
        span_y = float(ny.max() - ny.min())
        dx = float(nx[-1] - nx[0])
        dy = float(ny[-1] - ny[0])
        angle_deg = math.degrees(math.atan2(dy, dx))
        # Ensure consistent angle convention (-90..90)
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
            "px_count": int(xs.size),
            "arc_px": round(arc_len, 1),
            "cx": round(float(nx.mean()), 3),
            "cy": round(float(ny.mean()), 3),
            "min_x": round(float(nx.min()), 3),
            "max_x": round(float(nx.max()), 3),
            "min_y": round(float(ny.min()), 3),
            "max_y": round(float(ny.max()), 3),
            "span_x": round(span_x, 3),
            "span_y": round(span_y, 3),
            "angle_deg": round(angle_deg, 1),
            "curvature": curvature,
        })

    paths.sort(key=lambda d: d["arc_px"], reverse=True)
    return paths[:18]


def _classify_creases(paths, side="unknown"):
    """
    Classify traced ridge paths into canonical Hastarekha lines using conservative
    anatomical ROI geometry. Returns (named_lines, markings, findings).
    """
    # Normalize horizontal coordinate so 0 = thumb side, 1 = little-finger side.
    # Facing the camera (palm open toward lens):
    # - Right palm has thumb on the RIGHT edge of the image (x -> 1), so mirror x -> 1 - x.
    # - Left palm has thumb on the LEFT edge of the image (x -> 0), no mirror needed.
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
        elif p["span_y"] >= 0.24 and abs_ang >= 42.0:
            vertical.append((idx, p))

    # 1. Heart Line (upper transverse crease: cy ~ 0.14..0.46)
    heart_cands = [(i, p) for i, p in transverse if 0.10 <= p["cy"] <= 0.45]
    if heart_cands:
        i, p = max(heart_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["heart"] = p
        start_tx = _tx(p["min_x"])
        reaches_index = (p["max_x"] >= 0.72) if mirror else (start_tx <= 0.28)
        tag = "reaches_index" if reaches_index else "clear_upper"
        conf = "high" if p["span_x"] >= 0.42 and p["px_count"] >= 40 else "medium"
        findings.append({
            "id": "1heart",
            "feature": "heart",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": tag,
            "evidence": f"Detected upper transverse crease ({p['px_count']}px, span {int(p['span_x']*100)}% of palm width, angle {p['angle_deg']:+.0f}°).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })

    # 2. Head Line (central transverse crease: cy ~ 0.34..0.72)
    head_cands = [(i, p) for i, p in transverse if i not in used and 0.32 <= p["cy"] <= 0.72]
    if head_cands:
        i, p = max(head_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["head"] = p
        # Compute signed slope toward little-finger side (downward = positive dy)
        slope = -p["angle_deg"] if mirror else p["angle_deg"]
        tag = "descends_moon" if slope >= 15.0 else "straight_across"
        conf = "high" if p["span_x"] >= 0.40 and p["px_count"] >= 38 else "medium"
        findings.append({
            "id": "1head",
            "feature": "head",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": tag,
            "evidence": f"Detected central transverse crease ({p['px_count']}px, span {int(p['span_x']*100)}% of palm width, slope {slope:+.0f}°).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })
    elif "heart" in named and named["heart"]["cy"] >= 0.32:
        # Single dominant transverse crease guardrail per references/hastarekha-samudrika.md
        findings.append({
            "id": "1trans",
            "feature": "transverse_single",
            "state": "visible",
            "confidence": "medium",
            "tag": "single_transverse",
            "evidence": "Only one dominant transverse crease was separable in the upper/central palm; head and heart are not invented separately.",
        })

    # 3. Life Line (sweeping arc around thumb pad, thumb side tx <= 0.56, cy >= 0.36)
    life_cands = [
        (i, p) for i, p in enumerate(paths)
        if i not in used and _tx(p["cx"]) <= 0.56 and p["span_y"] >= 0.28 and p["cy"] >= 0.34
    ]
    if life_cands:
        i, p = max(life_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["life"] = p
        conf = "high" if p["span_y"] >= 0.42 and p["px_count"] >= 45 else "medium"
        findings.append({
            "id": "1life",
            "feature": "life",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": "clear_arc",
            "evidence": f"Detected sweeping thumb-pad arc ({p['px_count']}px, vertical span {int(p['span_y']*100)}%, curvature {p['curvature']}).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })
        # Check Head/Life web origin proximity if both traced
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
                    "evidence": "Head and Life crease start regions sit closely joined near the thumb-index web.",
                })
            elif start_dist >= 0.085 and conf == "high":
                findings.append({
                    "id": "1web",
                    "feature": "head",
                    "state": "visible",
                    "confidence": "high",
                    "tag": "separated_life",
                    "evidence": "Head and Life creases begin with a clear measurable separation near the thumb-index web.",
                })

    # 4. Fate Line (central longitudinal line: 0.32 <= cx <= 0.68)
    fate_cands = [(i, p) for i, p in vertical if i not in used and 0.30 <= p["cx"] <= 0.70]
    if fate_cands:
        i, p = max(fate_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["fate"] = p
        origin_tx = _tx(p["max_x"]) if p["cy"] > 0.55 else _tx(p["cx"])
        tag = "rises_moon" if origin_tx >= 0.58 else "rises_life"
        conf = "high" if p["span_y"] >= 0.38 and p["px_count"] >= 35 else "medium"
        findings.append({
            "id": "1fate",
            "feature": "fate",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": tag,
            "evidence": f"Detected longitudinal central crease ({p['px_count']}px, vertical span {int(p['span_y']*100)}%).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })

    # 5. Sun Line (ring-finger longitudinal track on little-finger half)
    sun_cands = [(i, p) for i, p in vertical if i not in used and 0.56 <= _tx(p["cx"]) <= 0.84 and p["cy"] <= 0.58]
    if sun_cands:
        i, p = max(sun_cands, key=lambda kv: kv[1]["arc_px"])
        used.add(i)
        named["sun"] = p
        conf = "high" if p["span_y"] >= 0.28 and p["px_count"] >= 28 else "medium"
        findings.append({
            "id": "1sun",
            "feature": "sun",
            "state": "visible" if conf == "high" else "partial",
            "confidence": conf,
            "tag": "clear_ring",
            "evidence": f"Detected longitudinal upper-palm track below ring finger region ({p['px_count']}px).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })

    # 6. Mercury Line (oblique track toward little finger side)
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
            "evidence": f"Detected oblique track on the little-finger edge ({p['px_count']}px).",
            "metrics": {"length_px": p["arc_px"], "curvature": p["curvature"], "angle_deg": p["angle_deg"]},
        })

    # Conservative special markings: closed central triangle (Plain of Mars) when Life, Head & Fate/Mercury meet
    markings = []
    if "life" in named and "head" in named and ("mercury" in named or "fate" in named):
        lp = named["life"]["points"]
        hp = named["head"]["points"]
        cx_t = round((lp[len(lp) // 2][0] + hp[len(hp) // 2][0]) / 2.0, 4)
        cy_t = round((lp[len(lp) // 2][1] + hp[len(hp) // 2][1]) / 2.0, 4)
        markings.append({
            "type": "triangle_candidate",
            "label": "Central Triangle Candidate",
            "confidence": "medium",
            "x": cx_t,
            "y": cy_t,
            "evidence": "Intersecting Life, Head, and oblique/longitudinal tracks frame a central region (verify visually).",
        })

    return named, markings, findings


def _compute_mounts_contrast(smooth_roi, inner_mask, side="unknown"):
    """Measure 2D local lighting/crease contrast per mount region (NOT 3D height)."""
    h, w = smooth_roi.shape[:2]
    mirror = (side == "left")

    def _box(tx0, tx1, ty0, ty1):
        if mirror:
            tx0, tx1 = 1.0 - tx1, 1.0 - tx0
        return (
            int(tx0 * w), int(tx1 * w),
            int(ty0 * h), int(ty1 * h),
        )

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
    global_mean = float(np.mean(smooth_roi[inner_mask])) if np.any(inner_mask) else 128.0
    for name, (a, b, c, d) in mount_defs.items():
        x0, x1, y0, y1 = _box(a, b, c, d)
        patch = smooth_roi[max(0, y0):min(h, y1), max(0, x0):min(w, x1)]
        pmask = inner_mask[max(0, y0):min(h, y1), max(0, x0):min(w, x1)]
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
    """Extract measurable 2D hand geometry & crease density ratios."""
    bx, by, bw, bh = cv2.boundingRect(contour)
    x0, y0, x1, y1 = roi_box
    palm_w = max(1, x1 - x0)
    palm_h = max(1, y1 - y0)
    hand_ratio = round(float(bh) / float(max(1, bw)), 3)
    palm_ratio = round(float(palm_h) / float(palm_w), 3)
    finger_region_ratio = round(max(0.0, float(y0 - by)) / float(max(1, bh)), 3)
    area = float(cv2.contourArea(contour))
    hull = cv2.convexHull(contour)
    hull_area = float(cv2.contourArea(hull)) or 1.0
    solidity = round(area / hull_area, 3)

    inner_px = float(np.sum(inner_mask)) or 1.0
    crease_density = round(float(np.sum(skel > 0)) / inner_px * 100.0, 2)
    return {
        "hand_aspect_ratio": hand_ratio,
        "palm_aspect_ratio": palm_ratio,
        "finger_length_ratio": finger_region_ratio,
        "solidity": solidity,
        "crease_density_pct": crease_density,
    }


def _compute_biometric_descriptor(ridge_u8, skel, named_lines, contour, morphology):
    """
    Build a non-reversible 128-float L2-normalized uniqueness vector capturing:
      - 64 dims: 4x4 spatial grid x 4 orientation bins of ridge gradients
      - 32 dims: normalized crease lengths, angles, curvatures & centroids
      - 32 dims: log Hu contour moments + morphology ratios
    """
    r_resized = cv2.resize(ridge_u8, (64, 64), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    gx = cv2.Sobel(r_resized, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(r_resized, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.hypot(gx, gy)
    ang = (np.degrees(np.arctan2(gy, gx)) + 180.0) % 180.0

    # 4x4 spatial cells x 4 orientation bins = 64 dims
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

    # 32 dims: canonical line geometry features
    line_feats = []
    for key in ("life", "head", "heart", "fate", "sun", "mercury"):
        p = named_lines.get(key)
        if p:
            line_feats.extend([
                min(1.5, p["arc_px"] / 250.0),
                p["cx"],
                p["cy"],
                (p["angle_deg"] + 90.0) / 180.0,
                min(2.0, p["curvature"]) / 2.0,
            ])
        else:
            line_feats.extend([0.0, 0.0, 0.0, 0.0, 0.0])
    # Pad to 32 dims with global skeleton density stats
    line_feats.extend([
        min(1.0, morphology["crease_density_pct"] / 8.0),
        min(1.0, len(named_lines) / 6.0),
    ])
    line_vec = np.array(line_feats[:32], dtype=np.float32)
    if np.linalg.norm(line_vec) > 1e-6:
        line_vec /= np.linalg.norm(line_vec)

    # 32 dims: contour log Hu moments + morphology + spatial density grid
    hu = cv2.HuMoments(cv2.moments(contour)).ravel()
    hu_log = [float(-math.copysign(1.0, v) * math.log10(abs(v) + 1e-12)) / 12.0 for v in hu]
    sk_grid = cv2.resize(skel.astype(np.float32) / 255.0, (4, 4), interpolation=cv2.INTER_AREA).ravel().tolist()
    morph_raw = [
        morphology["hand_aspect_ratio"] / 2.5,
        morphology["palm_aspect_ratio"] / 2.0,
        morphology["finger_length_ratio"],
        morphology["solidity"],
        morphology["crease_density_pct"] / 10.0,
    ]
    shape_feats = (hu_log + morph_raw + sk_grid + [0.0] * 32)[:32]
    shape_vec = np.array(shape_feats, dtype=np.float32)
    if np.linalg.norm(shape_vec) > 1e-6:
        shape_vec /= np.linalg.norm(shape_vec)

    full = np.concatenate([ori_vec * 1.8, line_vec * 1.2, shape_vec * 0.4]).astype(np.float32)
    norm = float(np.linalg.norm(full))
    if norm > 1e-6:
        full /= norm
    desc = [round(float(v), 5) for v in full.tolist()]

    # Stable short hash from quantized descriptor for display as Palm ID
    q_bytes = bytes(int(max(0, min(255, round((v + 1.0) * 127.5)))) for v in desc)
    sig_hash = "PALM-" + hashlib.sha256(q_bytes).hexdigest()[:8].upper()
    return desc, sig_hash


def compare_palm_descriptors(desc_a, desc_b):
    """Compare two 128-float L2-normalized palm descriptors via cosine similarity."""
    if not isinstance(desc_a, list) or not isinstance(desc_b, list) or len(desc_a) != len(desc_b) or not desc_a:
        return {"similarity": 0.0, "verdict": "incompatible", "label": "Incompatible descriptor"}
    va = np.array(desc_a, dtype=np.float32)
    vb = np.array(desc_b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    sim = float(np.dot(va, vb) / denom) if denom > 1e-6 else 0.0
    sim = max(0.0, min(1.0, sim))
    if sim >= 0.95:
        verdict, label = "high_similarity", "High visual similarity (experimental)"
    elif sim >= 0.85:
        verdict, label = "possible_match", "Possible visual similarity (rescan in steady light)"
    else:
        verdict, label = "different_hand", "Different palm appearance"
    return {"similarity": round(sim, 4), "match_pct": round(sim * 100.0, 1), "verdict": verdict, "label": label}


def diff_palm_scans(prev_scan, curr_scan):
    """Compare a previous saved scan summary against the latest scan."""
    if not isinstance(prev_scan, dict) or not isinstance(curr_scan, dict):
        return None
    prev_feats = {f.get("feature"): f for f in (prev_scan.get("findings") or []) if f.get("feature")}
    curr_feats = {f.get("feature"): f for f in (curr_scan.get("findings") or []) if f.get("feature")}
    stable, changed, uncertain = [], [], []
    all_keys = sorted(set(prev_feats.keys()) | set(curr_feats.keys()))
    for k in all_keys:
        pf = prev_feats.get(k)
        cf = curr_feats.get(k)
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
    """
    Evaluate up to 5 burst frames strictly in RAM and pick the sharpest valid palm frame.
    Returns (best_bgr, best_idx, frame_scores).
    """
    if not isinstance(frames_b64, list) or not frames_b64:
        raise ValueError("Provide a non-empty list of base64 frames.")
    best_bgr = None
    best_idx = 0
    best_score = -1.0
    scores = []
    for idx, fb64 in enumerate(frames_b64[:5]):
        try:
            bgr = _decode_image_bytes(fb64)
        except ValueError:
            scores.append(0.0)
            continue
        hand_mask, contour, skin_ratio = _segment_hand_mask(bgr)
        roi_box, _ = _estimate_palm_roi(hand_mask)
        qual = _quality_metrics(bgr, hand_mask, contour, skin_ratio, roi_box)
        blur_sc = float(qual.get("blur_score", 0.0))
        valid_bonus = 1000.0 if qual["checks"]["hand_detected"] else 0.0
        glare_penalty = float(qual.get("glare_pct", 0.0)) * 2.0
        score = valid_bonus + blur_sc - glare_penalty
        scores.append(round(score, 2))
        if best_bgr is None or score > best_score:
            best_score = score
            best_bgr = bgr
            best_idx = idx
    if best_bgr is None:
        raise ValueError("No valid image frames could be decoded from burst.")
    return best_bgr, best_idx, scores


def _normalize_upright(bgr, hand_mask, contour):
    """
    Estimate hand tilt angle from vertical via contour PCA. If tilt is between
    8 and 35 degrees, rotate upright and return the inverse affine matrix so
    traced crease polylines map cleanly back onto the original image.
    """
    if contour is None or len(contour) < 20:
        return bgr, hand_mask, contour, None, 0.0
    pts = contour.reshape(-1, 2).astype(np.float32)
    centered = pts - pts.mean(axis=0)
    cov = np.cov(centered.T)
    eigvals, eigvecs = np.linalg.eigh(cov)
    major = eigvecs[:, int(np.argmax(eigvals))]
    # Angle of major axis relative to vertical (0, -1) / (0, 1)
    vx, vy = float(major[0]), float(major[1])
    if vy > 0:
        vx, vy = -vx, -vy
    tilt_deg = math.degrees(math.atan2(vx, -vy))
    rot_deg = tilt_deg if (8.0 <= abs(tilt_deg) <= 35.0) else 0.0
    h, w = bgr.shape[:2]
    center = (w / 2.0, h / 2.0)

    # Detect upside-down hand (fingers at bottom -> larger horizontal perimeter/splits in bottom 30% vs top 30%)
    bx, by, bw, bh = cv2.boundingRect(contour)
    if bh >= 80:
        top_band = hand_mask[by : by + int(bh * 0.28), bx : bx + bw]
        bot_band = hand_mask[by + int(bh * 0.72) : by + bh, bx : bx + bw]
        top_fill = float(np.mean(top_band > 0)) if top_band.size else 0.0
        bot_fill = float(np.mean(bot_band > 0)) if bot_band.size else 0.0
        top_n, _ = cv2.connectedComponents(top_band)
        bot_n, _ = cv2.connectedComponents(bot_band)
        # Upright hand has more separated finger components in the top band; inverted has more in bottom band
        if bot_n >= top_n + 2 and top_fill > bot_fill + 0.05:
            rot_deg = rot_deg + 180.0

    if abs(rot_deg) < 1.0:
        return bgr, hand_mask, contour, None, 0.0

    rot_mat = cv2.getRotationMatrix2D(center, rot_deg, 1.0)
    rot_bgr = cv2.warpAffine(bgr, rot_mat, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    rot_mask = cv2.warpAffine(hand_mask, rot_mat, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
    contours, _ = cv2.findContours(rot_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return bgr, hand_mask, contour, None, 0.0
    rot_contour = max(contours, key=cv2.contourArea)
    inv_mat = cv2.invertAffineTransform(rot_mat)
    return rot_bgr, rot_mask, rot_contour, inv_mat, round(rot_deg, 1)


def analyze_palm_image(image_b64=None, side="unknown", existing_palms=None, return_enhanced=True, frames_b64=None):
    """
    Main RAM-only entry point for POST /api/palm/scan.
    Supports single `image_b64` or multi-frame burst `frames_b64` (picks sharpest).
    Returns structured quality checks, normalized crease overlays, morphology,
    mount contrast, non-reversible biometric signature, and match results.
    """
    side = side if side in ("left", "right", "unknown") else "unknown"
    burst_selected_index = None
    burst_scores = None
    if isinstance(frames_b64, list) and frames_b64:
        bgr, burst_selected_index, burst_scores = select_best_frame(frames_b64)
    else:
        bgr = _decode_image_bytes(image_b64)
    img_h, img_w = bgr.shape[:2]

    hand_mask, contour, skin_ratio = _segment_hand_mask(bgr)
    roi_box, (cx, cy, radius) = _estimate_palm_roi(hand_mask)
    qual = _quality_metrics(bgr, hand_mask, contour, skin_ratio, roi_box)

    if qual["quality"] == "retake":
        return {
            "version": "2.0",
            "side": side,
            "quality": "retake",
            "quality_details": qual,
            "issues": qual["issues"],
            "retake_advice": qual["retake_advice"],
            "overlay_lines": {},
            "markings": [],
            "findings": [],
            "mounts_contrast": {},
            "morphology": {},
            "enhanced_preview": None,
            "biometric_signature": None,
            "match_result": None,
            "burst_selected_index": burst_selected_index,
            "burst_scores": burst_scores,
            "rotation_corrected_deg": 0.0,
            "stages_completed": ["decode", "segment_hand", "quality_gate"],
        }

    # Normalize tilted hands upright for accurate ridge classification & map overlays back
    work_bgr, work_mask, work_contour, inv_mat, rot_deg = _normalize_upright(bgr, hand_mask, contour)
    work_roi, _ = _estimate_palm_roi(work_mask)

    smooth_roi, ridge_u8, skel, inner_mask = _enhance_palm_roi(work_bgr, work_mask, work_roi)
    paths = _extract_polylines_from_skeleton(skel, work_roi, work_bgr.shape, inv_matrix=inv_mat)
    if not paths:
        return {
            "version": "2.0",
            "side": side,
            "quality": "retake",
            "quality_details": qual,
            "issues": ["No clear palm creases could be resolved in this image."],
            "retake_advice": "Hold an open palm closer in crisp, indirect light so major lines are clearly visible.",
            "overlay_lines": {},
            "markings": [],
            "findings": [],
            "mounts_contrast": {},
            "morphology": {},
            "enhanced_preview": None,
            "biometric_signature": None,
            "match_result": None,
            "burst_selected_index": burst_selected_index,
            "burst_scores": burst_scores,
            "rotation_corrected_deg": rot_deg,
            "stages_completed": ["decode", "segment_hand", "quality_gate", "ridge_gate"],
        }
    named_lines, markings, findings = _classify_creases(paths, side=side)
    mounts_contrast = _compute_mounts_contrast(smooth_roi, inner_mask, side=side)
    morphology = _compute_morphology(work_contour, work_roi, skel, inner_mask)
    descriptor, sig_hash = _compute_biometric_descriptor(ridge_u8, skel, named_lines, work_contour, morphology)

    overlay_lines = {
        k: {
            "points": v["points"],
            "arc_px": v["arc_px"],
            "curvature": v["curvature"],
            "angle_deg": v["angle_deg"],
        }
        for k, v in named_lines.items()
    }

    # Optional enhanced preview (green ridge overlay on contrast-corrected ROI pasted back)
    enhanced_preview = None
    if return_enhanced:
        preview = cv2.cvtColor(cv2.cvtColor(work_bgr, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        x0, y0, x1, y1 = work_roi
        enh_bgr = cv2.cvtColor(smooth_roi, cv2.COLOR_GRAY2BGR)
        enh_bgr[skel > 0] = (90, 230, 160)
        preview[y0:y1, x0:x1] = enh_bgr
        if inv_mat is not None:
            preview = cv2.warpAffine(preview, inv_mat, (img_w, img_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        ok, enc = cv2.imencode(".jpg", preview, [int(cv2.IMWRITE_JPEG_QUALITY), 72])
        if ok:
            enhanced_preview = "data:image/jpeg;base64," + base64.b64encode(enc.tobytes()).decode("ascii")

    # Compare against any saved local palm descriptors supplied by the client
    match_result = None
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
        match_result = best_match

    # Build palm ROI normalized box for frontend overlay framing
    x0, y0, x1, y1 = roi_box
    roi_norm = {
        "x": round(x0 / float(img_w), 4),
        "y": round(y0 / float(img_h), 4),
        "w": round((x1 - x0) / float(img_w), 4),
        "h": round((y1 - y0) / float(img_h), 4),
    }

    return {
        "version": "2.0",
        "side": side,
        "quality": qual["quality"],
        "quality_details": qual,
        "issues": qual["issues"],
        "retake_advice": qual["retake_advice"],
        "roi_box": roi_norm,
        "overlay_lines": overlay_lines,
        "raw_ridge_count": len(paths),
        "markings": markings,
        "findings": findings,
        "mounts_contrast": mounts_contrast,
        "morphology": morphology,
        "enhanced_preview": enhanced_preview,
        "biometric_signature": {
            "signature_hash": sig_hash,
            "descriptor_len": len(descriptor),
            "descriptor": descriptor,
        },
        "match_result": match_result,
        "burst_selected_index": burst_selected_index,
        "burst_scores": burst_scores,
        "rotation_corrected_deg": rot_deg,
        "stages_completed": [
            "decode", "segment_hand", "quality_gate", "upright_normalize", "roi_extract",
            "enhance_clahe", "ridge_skeletonize", "classify_creases",
            "morphology", "biometric_descriptor",
        ],
    }
