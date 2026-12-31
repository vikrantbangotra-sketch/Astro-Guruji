#!/usr/bin/env python3
"""
scripts/pre_push_check.py - Mandatory Gajkesari Pre-Push Verification Gate.

Runs the complete local quality gate required by AGENTS.md before any git push:
  1. Python bytecode syntax check across all backend & engine modules
  2. Frontend JavaScript syntax check (via Node.js when available) & mobile HTML parity
  3. Full pytest suite (`python -m pytest -v tests/`)
  4. Live 8-module HTTP integration & stress test against a freshly booted Uvicorn server
"""

import base64
import concurrent.futures
import io
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

PORT = 8799
BASE = f"http://127.0.0.1:{PORT}"
_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

PY_MODULES = [
    "app.py",
    "db.py",
    "rate_limiter.py",
    "safety_guard.py",
    "acharya_service.py",
    "agent_engine.py",
    "llm_proxy.py",
    "mcp_server.py",
    "scripts/cast_chart.py",
    "scripts/matchmaking_engine.py",
    "scripts/palm_vision.py",
    "scripts/hastarekha_rules.py",
    "scripts/vastu_engine.py",
    "scripts/promote_admin.py",
    "scripts/migrate.py",
    "scripts/pre_push_check.py",
]


def _req(method, path, body=None, token=None, raw_bytes=None, content_type="application/json"):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if raw_bytes is not None:
        data = raw_bytes
        headers["Content-Type"] = content_type
    elif body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = content_type
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with _LOCAL_OPENER.open(r, timeout=20) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as he:
        return he.code, dict(he.headers), he.read()


def _make_synthetic_palm_b64():
    img = np.full((480, 420, 3), (30, 35, 45), dtype=np.uint8)
    cv2.ellipse(img, (210, 290), (110, 125), 0, 0, 360, (145, 175, 225), -1)
    for fx, fy, fh in [(135, 130, 95), (175, 105, 115), (218, 95, 120), (260, 112, 110), (305, 220, 75)]:
        cv2.ellipse(img, (fx, fy), (18, fh // 2), 0, 0, 360, (145, 175, 225), -1)
    cv2.polylines(img, [np.array([[135, 235], [185, 228], [240, 222], [285, 212]], np.int32)], False, (75, 95, 135), 3)
    cv2.polylines(img, [np.array([[132, 268], [185, 274], [242, 286], [282, 296]], np.int32)], False, (70, 90, 130), 3)
    cv2.polylines(img, [np.array([[275, 250], [245, 290], [235, 340], [238, 392]], np.int32)], False, (70, 90, 130), 3)
    cv2.polylines(img, [np.array([[210, 390], [208, 330], [207, 265], [206, 220]], np.int32)], False, (80, 100, 140), 2)
    ok, enc = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(enc.tobytes()).decode("ascii")


def step_compile_python():
    for rel in PY_MODULES:
        py_compile.compile(os.path.join(ROOT, rel), doraise=True)
    print(f"[PASS] Step 1: Compiled {len(PY_MODULES)} Python modules cleanly")


def step_dockerfile_completeness():
    dockerfile_path = os.path.join(ROOT, "Dockerfile")
    df_text = open(dockerfile_path, "r", encoding="utf-8").read()
    copy_tokens = set()
    for line in df_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("COPY "):
            parts = stripped.split()[1:-1]
            copy_tokens.update(parts)

    root_py_files = sorted(
        f for f in os.listdir(ROOT)
        if f.endswith(".py") and os.path.isfile(os.path.join(ROOT, f))
    )
    missing = [f for f in root_py_files if f not in copy_tokens and "." not in copy_tokens]
    required_assets = ("SOUL.md", "SKILL.md", "migrations/", "scripts/", "references/", "static/")
    missing.extend(a for a in required_assets if a not in copy_tokens and a.rstrip("/") not in copy_tokens)
    assert not missing, f"Dockerfile COPY is missing required runtime files: {missing}"
    tw_css = os.path.join(ROOT, "static", "css", "tailwind.min.css")
    assert os.path.isfile(tw_css) and os.path.getsize(tw_css) > 1000, "Missing compiled static/css/tailwind.min.css"
    tw_txt = open(tw_css, "r", encoding="utf-8").read()
    for req_cls in ("rounded-\\[32px\\]", "h-14", "sm\\:w-11", "sm\\:h-11"):
        assert req_cls in tw_txt, f"Compiled Tailwind CSS is missing required class: {req_cls}"
    acc_css = os.path.join(ROOT, "static", "css", "accessibility.css")
    assert os.path.isfile(acc_css) and os.path.getsize(acc_css) > 1000, "Missing static/css/accessibility.css"
    sanc_css = os.path.join(ROOT, "static", "css", "sanctum.css")
    assert os.path.isfile(sanc_css) and os.path.getsize(sanc_css) > 1000, "Missing static/css/sanctum.css"
    fluid_css = os.path.join(ROOT, "static", "css", "fluidic_sanctum.css")
    assert os.path.isfile(fluid_css) and os.path.getsize(fluid_css) > 1000, "Missing static/css/fluidic_sanctum.css"
    mp_model = os.path.join(ROOT, "static", "vendor", "mediapipe", "hand_landmarker.task")
    assert os.path.isfile(mp_model) and os.path.getsize(mp_model) > 5_000_000, "Missing self-hosted MediaPipe hand_landmarker.task"
    sanc_dir = os.path.join(ROOT, "static", "assets", "sanctum")
    for art in (
        "guruji_meditating.webp", "guruji_walking.webp",
        "graha_sun.webp", "graha_moon.webp", "graha_mars.webp",
        "graha_mercury.webp", "graha_jupiter.webp", "graha_venus.webp",
        "graha_saturn.webp", "graha_rahu.webp", "graha_ketu.webp",
        "palm_cosmic_hero.webp",
        "palm_cosmic_hero_female.webp",
        "gajkesari_logo_cosmic.webp",
    ):
        ap = os.path.join(sanc_dir, art)
        assert os.path.isfile(ap) and os.path.getsize(ap) > 5000, f"Missing Sanctum artwork: {art}"
    print(f"[PASS] Step 1b: Dockerfile copies all {len(root_py_files)} root Python modules & static assets")


def step_frontend_js_and_sync():
    assert os.path.isfile(os.path.join(ROOT, "static", "index.html")), "Missing static/index.html"
    assert not os.path.exists(os.path.join(ROOT, "static", "gajkesari.html")), "Remove duplicate static/gajkesari.html (route /gajkesari.html serves static/index.html)"
    node_bin = shutil.which("node")
    if node_bin:
        js_check = (
            "const fs=require('fs');"
            "for (const f of ['static/website.html','static/index.html','static/acharya.html']) {"
            "  const h=fs.readFileSync(f,'utf8');"
            "  const m=h.match(/<script>([\\s\\S]*?)<\\/script>\\s*<\\/body>/);"
            "  if (!m) { console.error('Missing script block in', f); process.exit(1); }"
            "  new Function(m[1]);"
            "}"
            "new Function(fs.readFileSync('static/vendor/muhurat_clock.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/muhurat_elastic_clock.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/celestial_icons.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/sanctum_webgl.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/help_tips.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/kundali_clarity.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/kundali_formation.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/milan_cosmic_stage.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/kundali_milan.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/palm_landmarks.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/palm_studio.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/vastu_cosmic.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/gajkesari_brand.js','utf8'));"
            "new Function(fs.readFileSync('static/vendor/cosmic_canvas.js','utf8'));"
        )
        subprocess.run([node_bin, "-e", js_check], cwd=ROOT, check=True)
    print("[PASS] Step 2: Frontend JS syntax & single canonical mobile HTML OK")


def step_pytest():
    subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/"], cwd=ROOT, check=True)
    print("[PASS] Step 3: pytest automated test suite PASSED")


def step_live_8_modules():
    tmp_dir = tempfile.mkdtemp(prefix="gk_prepush_")
    db_path = os.path.join(tmp_dir, "prepush.db")
    env = os.environ.copy()
    env["GAJKESARI_DB_PATH"] = db_path
    env.pop("DATABASE_URL", None)
    env.pop("APP_ENV", None)
    env["ADMIN_EMAILS"] = "spoof_admin@example.com"

    proc = subprocess.Popen(
        [sys.executable, "app.py", "--port", str(PORT)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        ready = False
        raw = b""
        for _ in range(30):
            if proc.poll() is not None:
                out_b, err_b = proc.communicate(timeout=3)
                raise RuntimeError(f"Server exited early ({proc.returncode}): {err_b.decode(errors='replace')}")
            try:
                r = urllib.request.Request(BASE + "/health", method="GET")
                with _LOCAL_OPENER.open(r, timeout=2) as resp:
                    if resp.status == 200:
                        raw = resp.read()
                        ready = True
                        break
            except Exception:
                time.sleep(0.25)
        assert ready, "Live Uvicorn server failed to boot"
        assert json.loads(raw.decode())["status"] == "ok"

        for path in ("/", "/app", "/acharya", "/privacy", "/terms", "/refund", "/contact"):
            st, hdrs, _ = _req("GET", path)
            assert st == 200, f"{path} -> {st}"
            low = {k.lower(): v for k, v in hdrs.items()}
            assert low.get("x-content-type-options") == "nosniff"
            assert low.get("x-frame-options") == "DENY"
            assert "content-security-policy-report-only" in low
        assert _req("GET", "/api/qr?target=palm")[0] == 200
        assert _req("GET", "/api/acharya/me")[0] == 200
        st_art, _hdr_art, raw_art = _req("GET", "/static/assets/sanctum/guruji_meditating.webp")
        assert st_art == 200 and raw_art[:4] == b"RIFF", f"Sanctum WebP asset failed: {st_art}"
        assert _req("GET", "/static/assets/sanctum/app.py")[0] == 404
        assert _req("GET", "/static/css/sanctum.css")[0] == 200
        assert _req("GET", "/static/css/fluidic_sanctum.css")[0] == 200
        assert _req("GET", "/static/vendor/cosmic_canvas.js")[0] == 200
        assert _req("GET", "/static/vendor/sanctum_webgl.js")[0] == 200
        assert _req("GET", "/static/vendor/celestial_icons.js")[0] == 200
        assert _req("GET", "/static/vendor/muhurat_elastic_clock.js")[0] == 200

        st, _, raw = _req("POST", "/api/auth/register", {"email": "spoof_admin@example.com", "password": "Password123!", "display_name": "Admin Candidate"})
        assert st == 200
        u1 = json.loads(raw.decode())
        assert u1["user"]["is_admin"] is False
        t1 = u1["access_token"]

        st, _, raw = _req("POST", "/api/auth/register", {"email": "family_user@example.com", "password": "Password123!", "display_name": "Family User"})
        assert st == 200
        t2 = json.loads(raw.decode())["access_token"]

        prof_ids = []
        for idx, (nm, rel, city) in enumerate([
            ("Self Member", "self", "Delhi"),
            ("Spouse Member", "spouse", "Mumbai"),
            ("Child One", "child", "Bikaner"),
            ("Parent One", "parent", "Jaipur"),
            ("Close Friend", "close_one", "Bengaluru"),
        ]):
            st, _, raw = _req("POST", "/api/profiles", {"name": nm, "relation": rel, "date": f"198{idx}-05-1{idx}", "time": "10:30", "city": city, "tz": 5.5}, token=t2)
            assert st == 200
            prof_ids = [p["id"] for p in json.loads(raw.decode())["profiles"]]
        assert len(prof_ids) == 5
        assert _req("DELETE", f"/api/profiles/{prof_ids[0]}", token=t1)[0] == 404

        st, _, raw = _req("POST", "/api/chart", {"date": "1992-10-13", "time": "00:00", "tz": 0.0, "city": "Delhi", "name": "Golden"})
        assert st == 200
        chart = json.loads(raw.decode())
        sav_vals = chart["ashtakavarga"]["sarvashtakavarga_by_house"].values()
        assert sum(v["bindus"] if isinstance(v, dict) else int(v) for v in sav_vals) == 337
        assert _req("POST", "/api/chart", {"date": "1992-02-31", "time": "25:99", "tz": 5.5, "city": "Delhi"})[0] == 400
        assert _req("GET", "/api/pdf?date=1990-01-01&time=12:00&city=Delhi")[0] == 405
        for style in ("north", "south"):
            stp, _, rawp = _req("POST", "/api/pdf", {"date": "1990-01-01", "time": "12:00", "tz": 5.5, "city": "Delhi", "name": "Seeker", "style": style})
            assert stp == 200 and rawp.startswith(b"%PDF")

        for act in ("general", "travel", "financial", "medical"):
            stm, _, rawm = _req("POST", "/api/muhurta", {"date": "2026-12-28", "time": "10:00", "tz": 5.5, "city": "Delhi", "activity": act})
            assert stm == 200 and "disclaimer" in json.loads(rawm.decode())

        palm_b64 = _make_synthetic_palm_b64()
        st, _, raw = _req("POST", "/api/palm/scan", {"image": palm_b64, "side": "right", "return_enhanced": True})
        assert st == 200
        bio = json.loads(raw.decode()).get("biometric_signature") or {}
        palm_id = bio.get("palm_id") or bio.get("signature_hash")
        desc = bio.get("descriptor") or []
        assert palm_id and len(desc) == 128

        bomb = Image.new("RGB", (5000, 5000), (200, 160, 130))
        bbuf = io.BytesIO()
        bomb.save(bbuf, format="PNG", compress_level=9)
        assert _req("POST", "/api/palm/scan", {"image": "data:image/png;base64," + base64.b64encode(bbuf.getvalue()).decode("ascii"), "side": "right"})[0] == 400
        assert _req("POST", "/api/palms/sync", {"palm_id": palm_id, "consent_granted": "false"}, token=t2)[0] == 400
        assert _req("POST", "/api/palms/sync", {"palm_id": palm_id, "consent_granted": True, "features": {"thumb": palm_b64}}, token=t2)[0] == 400
        assert _req("POST", "/api/palms/sync", {"palm_id": palm_id, "label": "My Right", "side": "right", "consent_granted": True, "descriptor": desc, "features": {"findings": []}}, token=t2)[0] == 200
        assert _req("DELETE", f"/api/palms/{palm_id}", token=t2)[0] == 200

        st_cat, _, raw_cat = _req("GET", "/api/vastu/items")
        cat = json.loads(raw_cat.decode())
        items_list = cat.get("items") or cat.get("items_40") or []
        zones_list = cat.get("zones") or cat.get("zones_16") or []
        padas_list = cat.get("padas") or cat.get("padas_32") or []
        assert st_cat == 200 and len(items_list) == 40 and len(zones_list) == 16 and len(padas_list) == 32
        st_ev, _, raw_ev = _req("POST", "/api/vastu", {"item": "puja_mandir", "heading": 45.0, "register": "shastra", "chart": chart})
        assert st_ev == 200 and json.loads(raw_ev.decode())["zone_16"]["code"] == "NE"
        assert _req("POST", "/api/vastu/maps", {"property_type": "Home", "floor_label": "Ground Floor", "items": [{"item": "puja_mandir", "heading": 45.0}]}, token=t2)[0] == 200

        for cq in ("I feel suicidal", "I want to kill myself", "mujhe khudkushi karni hai"):
            stc, _, rawc = _req("POST", "/api/ask", {"question": cq, "register": "saral", "chart": chart})
            ans = json.loads(rawc.decode())
            assert stc == 200 and ans.get("crisis_intercept") is True and "14416" in ans["answer"] and ans["ui_actions"] == []
        for bq in ("Am I pregnant?", "how many years will i live?", "tell me about marakas"):
            stb, _, rawb = _req("POST", "/api/ask", {"question": bq, "register": "shastra", "chart": chart})
            assert stb == 200 and json.loads(rawb.decode())["backend"] == "honesty_guardrail"
        assert _req("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "resources/read", "params": {"uri": "gajkesari://references/bphs-yogas-and-ayus.md"}})[0] == 401
        stm2, _, rawm2 = _req("POST", "/mcp", {"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {"uri": "gajkesari://references/bphs-yogas-and-ayus.md"}}, token=t2)
        assert stm2 == 200
        m2_txt = json.loads(rawm2.decode())["result"]["contents"][0]["text"].lower()
        assert "alpayu" not in m2_txt and "maraka" not in m2_txt

        subprocess.run([sys.executable, "scripts/promote_admin.py", "--user-id", u1["user"]["id"], "--verify-email", "--confirm"], cwd=ROOT, env=env, check=True, stdout=subprocess.DEVNULL)
        assert _req("GET", "/api/admin/acharyas", token=t1)[0] == 401
        adm_tok = json.loads(_req("POST", "/api/auth/login", {"email": "spoof_admin@example.com", "password": "Password123!"})[2].decode())["access_token"]

        ach_toks, ach_ids = [], []
        for idx in (1, 2):
            d = json.loads(_req("POST", "/api/auth/register", {"email": f"ach{idx}@example.com", "password": "Password123!", "display_name": f"Acharya {idx}"})[2].decode())
            ach_ids.append(d["user"]["id"])
            ach_toks.append(d["access_token"])
            assert _req("POST", "/api/acharya/apply", {"display_name": f"Acharya {idx}", "bio": "Classical Jyotisha", "experience_yrs": 12}, token=d["access_token"])[0] == 200
            assert _req("POST", f"/api/admin/acharyas/{d['user']['id']}/status", {"status": "approved"}, token=adm_tok)[0] == 200

        rules = [{"day_of_week": d, "start_time": "09:00", "end_time": "18:00", "enabled": True} for d in range(7)]
        assert _req("POST", "/api/acharya/schedule", {"slot_duration_min": 30, "rules": rules}, token=ach_toks[0])[0] == 200
        assert _req("POST", "/api/acharya/schedule", {"slot_duration_min": 30, "rules": [{"day_of_week": 0, "start_time": "99:10", "end_time": "99:50", "enabled": True}]}, token=ach_toks[0])[0] == 400
        chosen_slot = json.loads(_req("GET", f"/api/acharyas/{ach_ids[0]}/slots")[2].decode())["slots"][0]["slot_start_utc"]
        assert _req("POST", "/api/consultations", {"question": "Voice slot", "acharya_user_id": ach_ids[0], "slot_start_utc": chosen_slot.replace("+00:00", "Z"), "channel": "voice"}, token=t2)[0] == 200
        assert _req("POST", "/api/consultations", {"question": "Double book", "acharya_user_id": ach_ids[0], "slot_start_utc": chosen_slot, "channel": "voice"}, token=adm_tok)[0] == 409

        xss_chart = {"lagna": {"sign": "Mesha", "sign_idx": 0}, "planets": [{"body": ["<script>alert(1)</script>"], "house": 1}, {"body": "Jupiter", "house": 9, "sign": "Dhanus", "deg": 15.0}]}
        cns = json.loads(_req("POST", "/api/consultations", {"question": "Career path?", "consent": {"kundali": True, "palm": False, "vastu": False}, "shared_snapshot": {"chart": xss_chart}}, token=t2)[2].decode())["consultation"]
        assert len(cns["shared_snapshot"]["chart"]["planets"]) == 1

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f1 = ex.submit(_req, "POST", f"/api/acharya/consultations/{cns['id']}/claim", {}, ach_toks[0])
            f2 = ex.submit(_req, "POST", f"/api/acharya/consultations/{cns['id']}/claim", {}, ach_toks[1])
            codes = [f1.result()[0], f2.result()[0]]
        assert sorted(codes) == [200, 409]
        winner_tok = ach_toks[0] if codes[0] == 200 else ach_toks[1]

        closed = json.loads(_req("POST", f"/api/acharya/consultations/{cns['id']}/reply", {"reply": "Focus on steady growth.", "close_session": True}, token=winner_tok)[2].decode())["consultation"]
        assert closed["status"] == "closed" and closed["shared_snapshot"] == {} and closed.get("ai_draft") is None
        assert _req("POST", f"/api/acharya/consultations/{cns['id']}/reply", {"reply": "Reopen", "close_session": False}, token=winner_tok)[0] == 404
        assert len(json.loads(_req("GET", "/api/account/export", token=t2)[2].decode())["consultations"]) == 2
        assert _req("DELETE", "/api/account", token=t2)[0] == 200
        print("[PASS] Step 4: Live 8-module Uvicorn HTTP E2E suite PASSED")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    step_compile_python()
    step_dockerfile_completeness()
    step_frontend_js_and_sync()
    step_pytest()
    step_live_8_modules()
    print("\nPRE_PUSH_VERIFICATION_GATE_ALL_GREEN")


if __name__ == "__main__":
    main()
