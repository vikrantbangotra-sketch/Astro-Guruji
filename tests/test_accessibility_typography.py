import os
import sys

from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import app as app_mod  # noqa: E402


def test_accessibility_css_served_and_wired_across_all_pages():
    client = TestClient(app_mod.api)
    r = client.get("/static/css/accessibility.css")
    assert r.status_code == 200
    assert "text/css" in r.headers.get("content-type", "")
    css = r.text
    assert "font-size: 1rem !important;" in css
    assert "focus-visible" in css
    assert "color-scheme: dark;" in css
    assert 'data-text-scale="comfort"' in css
    assert 'data-text-scale="large"' in css

    for fname in ("website.html", "index.html", "gajkesari.html", "acharya.html", "legal.html"):
        html = open(os.path.join(ROOT, "static", fname), "r", encoding="utf-8").read()
        assert "/static/css/accessibility.css" in html, f"Missing accessibility.css link in {fname}"
        assert "Palatino Linotype" in html, f"Unified serif font missing in {fname}"

    idx_b = open(os.path.join(ROOT, "static", "index.html"), "rb").read()
    gaj_b = open(os.path.join(ROOT, "static", "gajkesari.html"), "rb").read()
    assert idx_b == gaj_b
