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

    for fname in ("website.html", "index.html", "acharya.html", "legal.html"):
        html = open(os.path.join(ROOT, "static", fname), "r", encoding="utf-8").read()
        assert "/static/css/accessibility.css" in html, f"Missing accessibility.css link in {fname}"
        assert "Palatino Linotype" in html, f"Unified serif font missing in {fname}"

    # Verify /gajkesari.html route still serves canonical static/index.html cleanly
    assert client.get("/gajkesari.html").status_code == 200
