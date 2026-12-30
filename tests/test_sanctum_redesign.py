"""Automated tests for Cosmic Vedic Sanctum assets, routes, and dual-surface wiring."""

import os

from fastapi.testclient import TestClient

import app as app_mod

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EXPECTED_SANCTUM_ART = (
    "guruji_meditating.webp",
    "guruji_walking.webp",
    "graha_sun.webp",
    "graha_moon.webp",
    "graha_mars.webp",
    "graha_mercury.webp",
    "graha_jupiter.webp",
    "graha_venus.webp",
    "graha_saturn.webp",
    "graha_rahu.webp",
    "graha_ketu.webp",
)


def test_sanctum_static_assets_and_security():
    client = TestClient(app_mod.api)

    r_css = client.get("/static/css/sanctum.css")
    assert r_css.status_code == 200
    assert "text/css" in r_css.headers.get("content-type", "")
    assert 'data-sanctum-theme="dawn"' in r_css.text
    assert 'data-motion="calm"' in r_css.text

    r_js = client.get("/static/vendor/cosmic_canvas.js")
    assert r_js.status_code == 200
    assert "javascript" in r_js.headers.get("content-type", "")
    assert "GajkesariSanctum" in r_js.text

    for fname in EXPECTED_SANCTUM_ART:
        r = client.get(f"/static/assets/sanctum/{fname}")
        assert r.status_code == 200, f"Expected 200 for {fname}, got {r.status_code}"
        assert r.headers.get("content-type") == "image/webp"
        assert r.content[:4] == b"RIFF"
        assert len(r.content) < 120_000, f"{fname} exceeds 120KB budget"

    # Security: reject disallowed extensions and path traversal attempts
    assert client.get("/static/assets/sanctum/app.py").status_code == 404
    assert client.get("/static/assets/sanctum/website.html").status_code == 404
    assert client.get("/static/assets/sanctum/..%2F..%2Fapp.py").status_code == 404
    assert client.get("/static/assets/sanctum/nonexistent.webp").status_code == 404


def test_sanctum_wired_in_desktop_and_mobile():
    for fname in ("website.html", "index.html"):
        with open(os.path.join(ROOT, "static", fname), encoding="utf-8") as fh:
            html = fh.read()
        assert "/static/css/sanctum.css" in html
        assert "/static/vendor/cosmic_canvas.js" in html
        assert 'id="sanctumStarCanvas"' in html
        assert "guruji_meditating.webp" in html
        assert "graha_sun.webp" in html
        assert "data-sanctum-theme-toggle" in html
        assert "data-sanctum-motion-toggle" in html
        assert "fonts.googleapis.com" not in html
