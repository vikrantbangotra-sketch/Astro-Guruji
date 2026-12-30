"""Logout must reset real on-screen elements. The earlier cleanup looked up ids that did not exist,
so every guard silently skipped and the previous person's answer and chart stayed visible."""

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _function_body(html, name):
    start = html.index(f"function {name}(")
    brace = html.index("{", html.index(")", start))
    depth = 0
    for i in range(brace, len(html)):
        if html[i] == "{":
            depth += 1
        elif html[i] == "}":
            depth -= 1
            if depth == 0:
                return html[brace : i + 1]
    raise AssertionError(f"unterminated function {name}")


def _read(name):
    with open(os.path.join(ROOT, "static", name), encoding="utf-8") as fp:
        return fp.read()


def test_website_logout_targets_existing_elements_and_resets_muhurat():
    html = _read("website.html")
    body = _function_body(html, "clearAllPersonalLocalData")
    ids = set(re.findall(r'getElementById\("([^"]+)"\)', body)) | set(re.findall(r'resetTo\("([^"]+)"', body))
    for required in ("wgAnswerBox", "rrChatLog", "wkChartSvg", "wkYogaList", "wkHousePanel"):
        assert required in ids, f"logout does not reset #{required}"
    for el_id in ids:
        assert f'id="{el_id}"' in html, f"logout references #{el_id}, which is not in website.html"
    assert "LAST_WEB_MUHURAT = null" in body and "fetchMuhurat()" in body


def test_mobile_logout_clears_last_answer_and_rerenders():
    html = _read("index.html")
    body = _function_body(html, "clearAllMobileLocalData")
    for el_id in re.findall(r'getElementById\("([^"]+)"\)', body):
        assert f'id="{el_id}"' in html, f"logout references #{el_id}, which is not in index.html"
    for needed in ("LAST_AGENT_RESP = null", "LAST_MOBILE_MUHURAT = null", "renderAll()", "ACTIVE_CHART = null"):
        assert needed in body, needed
    # renderGuruJi must fall back to its placeholder when there is no last response
    guru = _function_body(html, "renderGuruJi")
    assert "if (!LAST_AGENT_RESP)" in guru
