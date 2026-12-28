#!/usr/bin/env python3
"""
agent_engine.py - Server-Side Agentic AI Orchestrator for Gajkesari

Resides on the server, discovers tools from `mcp_server.py`, and executes a
multi-step tool-calling loop using either:
  1. Cloud LLM Tool-Calling (OpenAI / Gemini / Anthropic via env API keys)
  2. Deterministic Multi-Tool MCP Agent Fallback (zero-key out-of-the-box mode)
"""

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request

import llm_proxy
import mcp_server

SOUL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "SOUL.md")

SYSTEM_PROMPT_TEMPLATE = """You are Guru Ji, the ethical Vedic Jyotisha, Vastu, Muhurat, and Hastarekha guide of Gajkesari.
Register: {register} ({register_desc}).
Rules:
1. Never invent planetary positions, Panchanga timings, or palm lines. Always invoke the MCP tools to compute exact data.
2. Never predict lifespan, death, Maraka, medical diagnoses, or guaranteed financial/marriage outcomes.
3. For Muhurat queries, call `compute_muhurta` (passing `natal_moon_lon` if the user's chart is loaded).
4. For Shastra citations, call `search_references`.
5. Keep responses concise, warm, and grounded strictly in tool outputs."""


def _build_system_prompt(register):
    """Load SOUL.md from repo root when present and append the active register instruction."""
    reg_desc = "warm everyday language, zero jargon" if register == "saral" else "classical Sanskrit terminology with Shastra citations"
    if os.path.isfile(SOUL_PATH):
        with open(SOUL_PATH, "r", encoding="utf-8") as f:
            soul_text = f.read().strip()
        return f"{soul_text}\n\nActive Register: {register} ({reg_desc})."
    return SYSTEM_PROMPT_TEMPLATE.format(register=register, register_desc=reg_desc)

import safety_guard

BLOCKED_TOPICS_RE = safety_guard.BLOCKED_INPUT_RE


def _compact_tool_result(res):
    """Keep tool outputs compact for LLM context windows."""
    if not isinstance(res, dict):
        return res
    out = dict(res)
    out.pop("all_windows", None)
    out.pop("vargas", None)
    out.pop("ashtakavarga", None)
    return out


def _call_openai_chat(messages, tools):
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    model = os.environ.get("GAJKESARI_OPENAI_MODEL", "gpt-4o-mini")
    oai_tools = [
        {"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["inputSchema"]}}
        for t in tools
    ]
    payload = {"model": model, "messages": messages, "tools": oai_tools, "temperature": 0.3}
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"], model


def _sanitize_gemini_schema(schema):
    """Strip JSON Schema keys unsupported by Gemini REST function_declarations."""
    if not isinstance(schema, dict):
        return schema
    drop_keys = {"default", "additionalProperties", "$schema", "title", "examples"}
    out = {}
    for k, v in schema.items():
        if k in drop_keys:
            continue
        if k == "properties" and isinstance(v, dict):
            out[k] = {pk: _sanitize_gemini_schema(pv) for pk, pv in v.items()}
        elif k == "items" and isinstance(v, dict):
            out[k] = _sanitize_gemini_schema(v)
        elif k == "type" and isinstance(v, list):
            non_null = [t for t in v if t != "null"]
            out[k] = non_null[0] if non_null else "string"
        else:
            out[k] = v
    if out.get("type") == "array" and "items" not in out:
        out["items"] = {"type": "string"}
    if out.get("type") == "object" and not out.get("properties"):
        out["properties"] = {"_unused": {"type": "string", "description": "Unused placeholder"}}
        out.pop("required", None)
    return out


def _build_gemini_fn_decls(tools):
    decls = []
    for t in tools:
        entry = {"name": t["name"], "description": t["description"]}
        raw_schema = t.get("inputSchema") or {}
        if raw_schema.get("properties"):
            entry["parameters"] = _sanitize_gemini_schema(raw_schema)
        decls.append(entry)
    return decls


_BIRTH_CUE_RE = re.compile(
    r"\b(born|dob|date\s+of\s+birth|birth\s+date|birth\s+time|birth\s+place|place\s+of\s+birth|kundali|kundli|janma|my\s+chart|cast\s+chart)\b",
    re.IGNORECASE,
)


def _extract_birth_details(text):
    """
    Parse natural-language DOB, TOB, and birth city ONLY when an explicit birth cue
    is present (so incidental meeting/event dates never overwrite the user's natal chart).
    """
    if not text:
        return None
    s = str(text)
    if not _BIRTH_CUE_RE.search(s):
        return None
    months = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "oc": 10, "nov": 11, "dec": 12,
    }
    date_iso = None
    # Pattern 1: 1990-05-14
    m = re.search(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31:
            date_iso = f"{y:04d}-{mo:02d}-{d:02d}"
    # Pattern 2: 14th may 1990 / 5 March 1991 / 14 oct 1990
    if not date_iso:
        m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{2,9})\.?,?\s+(\d{4})\b", s, re.IGNORECASE)
        if m:
            d, mon_raw, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
            mo = months.get(mon_raw[:3]) or months.get(mon_raw[:2])
            if mo and 1900 <= y <= 2100 and 1 <= d <= 31:
                date_iso = f"{y:04d}-{mo:02d}-{d:02d}"
    # Pattern 3: 14/05/1990 or 14-05-1990
    if not date_iso:
        m = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", s)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31:
                date_iso = f"{y:04d}-{mo:02d}-{d:02d}"
    if not date_iso:
        return None
    try:
        dt.date.fromisoformat(date_iso)
    except ValueError:
        return None

    time_24 = None
    assumed_time = False
    # Pattern A: HH:MM [am|pm]
    mt = re.search(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", s, re.IGNORECASE)
    if mt:
        hh, mm = int(mt.group(1)), int(mt.group(2))
        ap = (mt.group(3) or "").lower()
        if ap == "pm" and hh < 12:
            hh += 12
        elif ap == "am" and hh == 12:
            hh = 0
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            time_24 = f"{hh:02d}:{mm:02d}"
    # Pattern B: bare hour with am/pm (e.g. "6am", "4 pm")
    if not time_24:
        mt2 = re.search(r"\b(\d{1,2})\s*(am|pm)\b", s, re.IGNORECASE)
        if mt2:
            hh = int(mt2.group(1))
            ap = mt2.group(2).lower()
            if ap == "pm" and hh < 12:
                hh += 12
            elif ap == "am" and hh == 12:
                hh = 0
            if 0 <= hh <= 23:
                time_24 = f"{hh:02d}:00"
    if not time_24:
        time_24 = "12:00"
        assumed_time = True

    city_val = None
    mc = re.search(
        r"(?:place\s+of\s+birth|birth\s+place|born\s+in|birth\s+city|city)\s*(?:is|:|-)?\s*([A-Za-z][A-Za-z\s]{1,30}?)(?:\s+(?:and|at|on|time|tob|dob)\b|[,.]|$)",
        s,
        re.IGNORECASE,
    )
    if not mc:
        # Also match "... at 4:30 pm in Pune" or "... in Mumbai"
        mc = re.search(
            r"\bin\s+([A-Za-z][A-Za-z\s]{1,28}?)(?:\s+(?:and|at|on|at\s+\d|time|tob|dob|india)\b|[,.!?]|$)",
            s,
            re.IGNORECASE,
        )
    if mc:
        cand = mc.group(1).strip().title()
        if cand.lower() not in ("the", "morning", "evening", "night", "afternoon", "india", "my", "this"):
            city_val = cand
    assumed_city = not bool(city_val)
    return {
        "date": date_iso,
        "time": time_24,
        "city": city_val or "Delhi",
        "assumed_time": assumed_time,
        "assumed_city": assumed_city,
    }


def _build_chart_digest(chart_data):
    """Build a versioned structured digest so the LLM sees real planetary placements without 98 KB dumps."""
    if not isinstance(chart_data, dict) or not chart_data.get("planets"):
        return None
    planets = chart_data.get("planets") or []
    pl_list = []
    if isinstance(planets, list):
        for p in planets[:10]:
            if isinstance(p, dict):
                pl_list.append({
                    "body": p.get("body") or p.get("name"),
                    "house": p.get("house"),
                    "sign": p.get("sign"),
                    "dignity": p.get("dignity"),
                    "retro": bool(p.get("retro")),
                })
    yogas = [
        {"name": y.get("name"), "saral": (y.get("description_saral") or "")[:140]}
        for y in (chart_data.get("yogas") or [])[:6]
        if isinstance(y, dict)
    ]
    sav_raw = (chart_data.get("ashtakavarga") or {}).get("sarvashtakavarga_by_house") or {}
    sav_compact = {
        k: (v.get("bindus") if isinstance(v, dict) else v)
        for k, v in sav_raw.items()
    }
    return {
        "schema_version": "1.0",
        "lagna": {
            "sign": (chart_data.get("lagna") or {}).get("sign"),
            "lord": (chart_data.get("lagna") or {}).get("lord"),
            "deg": (chart_data.get("lagna") or {}).get("deg"),
        },
        "janma_nakshatra": chart_data.get("janma_nakshatra"),
        "planets": pl_list,
        "active_dasa": chart_data.get("active_dasa"),
        "active_yogini": chart_data.get("active_yogini"),
        "yogas": yogas,
        "sav_houses": sav_compact,
    }


def _call_gemini_chat(question, context_str, register, tools, history=None):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GAJKESARI_GEMINI_MODEL", "gemini-2.5-flash")
    sys_txt = _build_system_prompt(register)
    fn_decls = _build_gemini_fn_decls(tools)

    contents = []
    for h in (history or [])[-6:]:
        role = "model" if h.get("role") in ("assistant", "model") else "user"
        txt = str(h.get("content") or "").strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt}]})
    contents.append({"role": "user", "parts": [{"text": f"Context:\n{context_str}\n\nQuestion: {question}"}]})

    tools_used = []
    casted_chart = None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    def _post_gemini(body_obj):
        req = urllib.request.Request(url, data=json.dumps(body_obj).encode("utf-8"), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8"))

    use_tools = True
    for _ in range(4):
        payload = {
            "system_instruction": {"parts": [{"text": sys_txt}]},
            "contents": contents,
        }
        if use_tools and fn_decls:
            payload["tools"] = [{"function_declarations": fn_decls}]
        try:
            data = _post_gemini(payload)
        except urllib.error.HTTPError as he:
            err_body = he.read().decode("utf-8", errors="replace")[:500]
            print(f"[agent_engine] Gemini HTTP {he.code}: {err_body}", file=sys.stderr, flush=True)
            if use_tools and he.code == 400 and not tools_used:
                use_tools = False
                data = _post_gemini({
                    "system_instruction": {"parts": [{"text": sys_txt}]},
                    "contents": contents,
                })
            else:
                raise
        cand = data["candidates"][0]["content"]
        contents.append(cand)
        parts = cand.get("parts", [])
        calls = [p["functionCall"] for p in parts if "functionCall" in p]
        if not calls:
            text_out = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
            out = {"answer": text_out, "tools_used": tools_used, "backend": f"gemini:{model}"}
            if casted_chart is not None:
                out["casted_chart"] = casted_chart
            return out
        fn_responses = []
        for fc in calls:
            t_name = fc["name"]
            t_args = fc.get("args") or {}
            raw_out = mcp_server.call_tool(t_name, t_args)
            if t_name == "cast_chart" and isinstance(raw_out, dict) and "planets" in raw_out:
                casted_chart = raw_out
            t_out = _compact_tool_result(raw_out)
            tools_used.append({"tool": t_name, "arguments": t_args})
            fn_responses.append({"functionResponse": {"name": t_name, "response": {"result": t_out}}})
        contents.append({"role": "user", "parts": fn_responses})

    out = {"answer": "Completed tool analysis.", "tools_used": tools_used, "backend": f"gemini:{model}"}
    if casted_chart is not None:
        out["casted_chart"] = casted_chart
    return out


def _build_interactive_extras(question, tools_used, chart_data, city, extra_actions=None):
    """Generate UI navigation/action chips and contextual follow-up prompts."""
    q_low = (question or "").lower()
    actions = list(extra_actions or [])
    seen_labels = {a["label"] for a in actions}

    def _add_act(act):
        if act["label"] not in seen_labels:
            actions.append(act)
            seen_labels.add(act["label"])

    for t in tools_used:
        tn = t["tool"]
        ta = t.get("arguments") or {}
        if tn == "compute_muhurta":
            _add_act({"type": "open_muhurta", "activity": ta.get("activity", "general"), "city": ta.get("city", city), "label": "Open Muhurat Finder"})
        elif tn == "evaluate_palm":
            _add_act({"type": "switch_tab", "tab": "palm", "label": "Open Palm Scanner"})
        elif tn == "get_acharyas":
            _add_act({"type": "switch_tab", "tab": "acharyas", "label": "View Acharyas"})

    if re.search(r"\b(career|job|work|profession|d10)\b", q_low):
        _add_act({"type": "open_kundali", "varga": "D10", "house": 10, "label": "View D10 Career Chart"})
    elif re.search(r"\b(marriage|partner|spouse|relationship|d9)\b", q_low):
        _add_act({"type": "open_kundali", "varga": "D9", "house": 7, "label": "View D9 Navamsa"})
    elif re.search(r"\b(vastu|direction|desk|chair|bed|kitchen)\b", q_low):
        _add_act({"type": "open_vastu", "label": "Open Vastu Compass"})
    elif re.search(r"\b(palm|hand|hastarekha)\b", q_low):
        _add_act({"type": "switch_tab", "tab": "palm", "label": "Scan Palm Now"})

    followups = []
    if any(t["tool"] == "compute_muhurta" for t in tools_used):
        followups = [
            "What about tomorrow morning's Muhurat?",
            "Show Rahu Kaal and Abhijit Muhurta today",
            "Check my active Dasa for today",
        ]
    elif re.search(r"\b(career|marriage|chart|kundali|dasa)\b", q_low):
        followups = [
            "Best Muhurat for an important meeting today?",
            "Which Vastu direction suits my work desk?",
            "Download my Kundali PDF",
        ]
    else:
        followups = [
            "Best time to buy a car or goods today?",
            "What does my current Dasa support?",
            "How do I combine Palm Reading with my chart?",
        ]

    return actions[:3], followups[:3]


def select_tools_for_intent(question, ui_context=None, has_auth_user=False):
    """Selective MCP tool loader: injects only 2 to 4 relevant tool schemas per turn."""
    q_low = (question or "").lower()
    active_tab = ((ui_context or {}).get("active_tab") or "").lower()
    chosen = []

    def _add(name):
        if name not in chosen and len(chosen) < 4:
            chosen.append(name)

    if re.search(r"\b(dob|born|birth|cast|kundali|chart|lagna|dasa|dasha|yoga|career|marriage|d9|d10|transit|gochara|spouse|wife|husband|child|family)\b", q_low):
        _add("cast_chart")
        if re.search(r"\b(transit|gochara|today|this month|saturn|jupiter)\b", q_low):
            _add("compute_gochara")
    if re.search(r"\b(muhurat|muhrat|rahu|abhijit|panchang|good time|best time|auspicious|buy|car|vehicle|meeting|travel|tomorrow|today)\b", q_low) or active_tab == "muhurat":
        _add("compute_muhurta")
    if re.search(r"\b(vastu|direction|door|pada|dvara|bed|desk|chair|kitchen|stove|room|home map|house|office)\b", q_low) or active_tab == "vastu":
        _add("evaluate_vastu")
    if re.search(r"\b(palm|hand|hastarekha|line|mount|heart line|head line|life line|fate line)\b", q_low) or active_tab == "palm":
        _add("evaluate_palm")
    if re.search(r"\b(pdf|download|print)\b", q_low):
        _add("generate_pdf")
    if re.search(r"\b(acharya|astrologer|human|consult|call|book)\b", q_low):
        _add("get_acharyas")
    if has_auth_user and re.search(r"\b(my |saved|family|spouse|wife|husband|child|parent|profile|home map|compare)\b", q_low):
        _add("get_user_context")

    # Ensure search_references is available for classical grounding when space remains
    if not chosen:
        _add("search_references")
        _add("cast_chart")
        _add("compute_muhurta")
    else:
        _add("search_references")

    tool_map = {t["name"]: t for t in mcp_server.MCP_TOOLS}
    return [tool_map[n] for n in chosen if n in tool_map]


def _deterministic_mcp_agent(question, register, chart_data, city, palm_payload, history=None, ui_context=None, auth_user_id=None):
    """Zero-key server-side agent that selects and invokes MCP tools deterministically."""
    import app as app_mod

    q_low = (question or "").lower()
    # Support short follow-ups like "what about tomorrow?" using the previous turn's topic
    if history and len(q_low.split()) <= 6 and any(w in q_low for w in ("tomorrow", "next", "what about", "more", "explain")):
        prev_q = next((m.get("content", "") for m in reversed(history) if m.get("role") == "user"), "")
        if prev_q:
            q_low = f"{prev_q.lower()} {q_low}"

    tools_used = []
    sections = []
    citations = []
    extra_actions = []
    casted_chart = None

    has_chart = isinstance(chart_data, dict) and "planets" in chart_data

    # 0. Auto-cast chart when the user shares DOB / TOB / Place in plain English chat
    parsed_birth = _extract_birth_details(question)
    if parsed_birth:
        c_args = {"date": parsed_birth["date"], "time": parsed_birth["time"], "city": parsed_birth["city"], "tz": 5.5, "name": "Seeker"}
        try:
            c_out = mcp_server.call_tool("cast_chart", c_args)
            if isinstance(c_out, dict) and "planets" in c_out:
                chart_data = c_out
                casted_chart = c_out
                has_chart = True
                tools_used.append({"tool": "cast_chart", "arguments": c_args})
                lg = c_out.get("lagna") or {}
                jn = c_out.get("janma_nakshatra") or {}
                ad = c_out.get("active_dasa") or {}
                md_raw = ad.get("mahadasa")
                ad_raw = ad.get("antardasa")
                md_lord = md_raw.get("lord", "—") if isinstance(md_raw, dict) else (str(md_raw) if md_raw else "—")
                ad_lord = ad_raw.get("lord", "—") if isinstance(ad_raw, dict) else (str(ad_raw) if ad_raw else "—")
                nak_name = jn.get("nakshatra") or jn.get("name") or ""
                sections.append(
                    f"I have cast your sidereal birth chart for {parsed_birth['date']} at {parsed_birth['time']} ({parsed_birth['city']}): "
                    f"{lg.get('sign', '')} Lagna ({lg.get('sign_en', '')}), Janma Nakshatra {nak_name} (Pada {jn.get('pada', '')}), "
                    f"and active chapter {md_lord} Mahadasa with {ad_lord} Antardasa. "
                    f"You can now ask about your career, relationships, daily Muhurat, or Vastu, and open the Kundali tab to inspect your chart."
                )
                extra_actions.append({"type": "open_kundali", "varga": "D1", "house": 1, "label": "View Kundali Chart"})
                citations.append("scripts/cast_chart.py")
        except Exception as exc:
            print(f"[agent_engine] auto cast_chart failed: {exc}", file=sys.stderr, flush=True)

    planets = chart_data.get("planets", []) if has_chart else []
    if isinstance(planets, dict):
        moon_pl = planets.get("Moon")
    else:
        moon_pl = next((p for p in planets if (p.get("body") or p.get("name")) == "Moon"), None) if isinstance(planets, list) else None
    natal_moon_lon = moon_pl.get("lon") if moon_pl else None

    # 1. Muhurat Intent Detection (word-boundary regex so 'car' never matches 'career')
    if re.search(r"\b(muhurat|muhrat|rahu kaal|abhijit|panchang|good time|best time|auspicious time|time window|buy a car|buy car|vehicle)\b", q_low):
        act = "general"
        if re.search(r"\b(car|vehicle|bike|machinery)\b", q_low):
            act = "buy_vehicle"
        elif re.search(r"\b(buy|shop|gold|goods|laptop|phone)\b", q_low):
            act = "buy_goods"
        elif re.search(r"\b(meeting|interview|deal|negotiate)\b", q_low):
            act = "meeting"
        elif re.search(r"\b(travel|trip|journey|flight)\b", q_low):
            act = "travel"
        elif re.search(r"\b(invest|money|stock|finance|bank)\b", q_low):
            act = "financial"
        elif re.search(r"\b(study|exam|learn|course)\b", q_low):
            act = "study"
        elif re.search(r"\b(house|property|land|vastu|home)\b", q_low):
            act = "property"
        elif re.search(r"\b(doctor|surgery|medical|hospital)\b", q_low):
            act = "medical"

        target_dt = dt.datetime.now() + (dt.timedelta(days=1) if "tomorrow" in q_low else dt.timedelta(days=0))
        m_args = {
            "date": target_dt.strftime("%Y-%m-%d"),
            "time": "09:00" if "tomorrow" in q_low else target_dt.strftime("%H:%M"),
            "city": city or "Delhi",
            "tz": 5.5,
            "activity": act,
            "natal_moon_lon": natal_moon_lon,
        }
        muh = mcp_server.call_tool("compute_muhurta", m_args)
        tools_used.append({"tool": "compute_muhurta", "arguments": m_args})
        if muh.get("status") == "declined":
            sections.append(muh.get("reason") or muh.get("disclaimer") or "This Muhurat category is outside scope under the Zero Fear Charter.")
            citations.append("references/sources-and-honesty.md")
        elif muh.get("status") == "ok":
            rn = muh["right_now"]
            recs = muh.get("recommended_windows", [])[:3]
            rec_str = "; ".join(f"{w['start']}–{w['end']} ({w['hora_lord']} Hora, {w['verdict']})" for w in recs) or "Check tomorrow or Abhijit Muhurta"
            rk = muh["dosha_kala_daytime"]["rahu_kaal"]
            ab = muh["abhijit_muhurta"]
            disc = muh.get("disclaimer") or "Muhurta windows reflect classical Panchanga tradition for reflective planning, never guaranteed outcomes."
            if register == "saral":
                sections.append(
                    f"For {muh['activity_label']} in {muh['place']} today ({muh['vara']['day_en']}): "
                    f"Right now ({rn['start']}–{rn['end']}) is {rn['verdict']} under {rn['hora_lord']} Hora. "
                    f"Top upcoming windows: {rec_str}. Avoid Rahu Kaal ({rk['start']}–{rk['end']}). "
                    f"Abhijit Muhurta is {ab['start']}–{ab['end']}. Note: {disc}"
                )
            else:
                sections.append(
                    f"Muhurta ({muh['place']}, Sunrise {muh['solar_events']['sunrise']}, Sunset {muh['solar_events']['sunset']}): "
                    f"Vara {muh['vara']['day_sanskrit']} ({muh['vara']['lord']}); Right now {rn['panchanga']['tithi']}, "
                    f"{rn['panchanga']['nakshatra']}, {rn['hora_lord']} Hora ({rn['verdict']}). "
                    f"Recommended: {rec_str}. Rahu Kaal: {rk['start']}–{rk['end']}; Abhijit: {ab['start']}–{ab['end']}. Note: {disc}"
                )
            citations.append("references/prashna-and-muhurta.md")

    # 2. Palm Reading Intent Detection
    if palm_payload or any(k in q_low for k in ("palm", "hand", "hastarekha", "mount", "line")):
        if palm_payload and isinstance(palm_payload, dict):
            p_args = dict(palm_payload)
            p_args["chart"] = chart_data if p_args.get("combined") else None
            p_res = mcp_server.call_tool("evaluate_palm", p_args)
            tools_used.append({"tool": "evaluate_palm", "arguments": {"mode": p_args.get("mode", "compare"), "combined": bool(p_args.get("combined"))}})
            readings = (p_res.get("palms") or [{}])[0].get("readings") or []
            if readings:
                sections.append("Hastarekha findings: " + " ".join(r["text"] for r in readings))
            else:
                sections.append(p_res.get("summary", "Palm observations recorded."))
            citations.append("references/hastarekha-samudrika.md")

    # 2.5. Vastu Shastra Intent Detection (via evaluate_vastu MCP tool)
    if re.search(r"\b(vastu|pada|dvara|main door|bed head|sleeping direction|kitchen stove|work chair|study desk|home map)\b", q_low):
        v_item = "work_chair"
        if re.search(r"\b(bed|sleep|pillow)\b", q_low):
            v_item = "bed_head"
        elif re.search(r"\b(door|entrance|dvara|pada)\b", q_low):
            v_item = "main_door"
        elif re.search(r"\b(stove|kitchen|cook)\b", q_low):
            v_item = "kitchen_stove"
        elif re.search(r"\b(desk|study)\b", q_low):
            v_item = "study_desk"
        elif re.search(r"\b(pooja|puja|meditat|altar)\b", q_low):
            v_item = "meditation"
        elif re.search(r"\b(locker|safe)\b", q_low):
            v_item = "locker"
        v_res = mcp_server.call_tool("evaluate_vastu", {"item": v_item, "heading": 45.0, "chart": chart_data if has_chart else None})
        tools_used.append({"tool": "evaluate_vastu", "arguments": {"item": v_item}})
        guidance = v_res.get("saral_guidance") if register == "saral" else f"{v_res.get('shastra_guidance')} Ideal zones: {', '.join(v_res.get('ideal_zones') or [])}."
        rem = (v_res.get("remedies") or [{}])[0].get("action", "")
        sections.append(f"{v_res['item_label']}: {guidance}" + (f" Practical adjustment: {rem}" if rem else ""))
        citations.append("references/vastu-shastra-complete.md")

    # 3. Acharya / PDF / Reference Lookup Intents
    if any(k in q_low for k in ("acharya", "human", "call", "consult", "astrologer")):
        ach = mcp_server.call_tool("get_acharyas", {})
        tools_used.append({"tool": "get_acharyas", "arguments": {}})
        roster = ach.get("acharyas", [])
        if roster:
            names = ", ".join((a.get("display_name") or a.get("name") or "Acharya") for a in roster[:3])
            sections.append(f"Verified human Acharyas currently registered: {names}.")
        else:
            sections.append("No verified Acharyas are currently published on the roster. You can check the Acharyas tab for live availability.")

    if re.search(r"\b(pdf|download)\b", q_low):
        inp = (chart_data or {}).get("input") or (chart_data or {}).get("meta")
        if has_chart and isinstance(inp, dict):
            pdf_args = {
                "date": inp.get("date"),
                "time": inp.get("time"),
                "city": inp.get("city") or city or "Delhi",
                "tz": inp.get("tz", 5.5),
                "name": inp.get("name", "Seeker"),
                "style": "north",
            }
            if pdf_args["date"] and pdf_args["time"]:
                tools_used.append({"tool": "generate_pdf", "arguments": pdf_args})
                sections.append("Your Kundali PDF is ready to download securely.")
                extra_actions.append({"type": "download_pdf", "payload": pdf_args, "label": "Download Kundali PDF"})
        else:
            sections.append("Please cast your birth chart first before generating a Kundali PDF.")

    # 3.5. Server-Authorized User Context (family profiles & saved home maps)
    if auth_user_id and re.search(r"\b(saved|family|spouse|wife|husband|child|parent|my profiles|home map|my account)\b", q_low):
        u_ctx = mcp_server.call_tool("get_user_context", {"include": "all"}, auth_user_id=auth_user_id)
        tools_used.append({"tool": "get_user_context", "arguments": {"include": "all"}})
        if u_ctx.get("authenticated"):
            profs = u_ctx.get("profiles") or []
            maps = u_ctx.get("vastu_maps") or []
            palms = u_ctx.get("palm_records") or []
            parts_txt = []
            if profs:
                p_list = ", ".join(f"{p['name']} ({p['relation']})" for p in profs[:5])
                parts_txt.append(f"Saved profiles: {p_list}")
            if palms:
                parts_txt.append(f"Saved palm descriptors: {len(palms)}")
            if maps:
                parts_txt.append(f"Saved Vastu maps: {', '.join(m['property_name'] for m in maps[:3])}")
            if parts_txt:
                sections.append("Your account context — " + " · ".join(parts_txt) + ".")

    # 4. Classical Chart & Reference Grounding
    if not sections or re.search(r"\b(chart|kundali|career|marriage|dasa|dasha|vastu|transit|gochara|yoga|overview)\b", q_low):
        if has_chart:
            base_ans = app_mod.answer_guruji_question(question, register, chart_data)
            sections.append(base_ans["answer"])
            citations.extend(base_ans.get("citations") or [])
        elif not sections:
            kw_cand = next((w for w in re.findall(r"[a-zA-Z]{4,}", question or "") if w.lower() not in ("what", "when", "where", "which", "about", "today", "should", "tell", "please", "with", "from", "have", "your", "name", "place", "birth", "time")), None)
            ref_snip = ""
            if kw_cand:
                try:
                    rr = mcp_server.call_tool("search_references", {"query": kw_cand, "max_results": 1})
                    matches = rr.get("matches") or []
                    if matches:
                        tools_used.append({"tool": "search_references", "arguments": {"query": kw_cand}})
                        ref_snip = f"From {matches[0]['file']}: {matches[0].get('snippet', '').strip()[:260]}"
                        citations.append(f"{matches[0]['file']}#L{matches[0]['line']}")
                except Exception:
                    pass
            if ref_snip:
                sections.append(ref_snip)
            else:
                sections.append(
                    "I am ready to help with your Kundali, daily Muhurat, Palm Reading, or Vastu. "
                    "To cast your chart right here in chat, share your birth date, time, and city (for example: 14 May 1992, 9:15 AM, Jaipur), "
                    "or ask a question like 'Is today good for a meeting?' or 'Where should my work desk face?'."
                )

    # Search references for an explicit shastra snippet if in Shastra mode
    if register == "shastra" and question:
        kw = next((w for w in re.findall(r"[a-zA-Z]{4,}", question) if w.lower() not in ("what", "when", "where", "which", "about", "today", "should")), "lagna")
        ref_res = mcp_server.call_tool("search_references", {"query": kw, "max_results": 2})
        tools_used.append({"tool": "search_references", "arguments": {"query": kw}})
        for m in ref_res.get("matches", []):
            citations.append(f"{m['file']}#L{m['line']}")

    ui_actions, followups = _build_interactive_extras(question, tools_used, chart_data, city, extra_actions)

    out = {
        "answer": "\n\n".join(sections),
        "register": register,
        "tools_used": tools_used,
        "citations": sorted(set(citations)),
        "ui_actions": ui_actions,
        "suggested_followups": followups,
        "backend": "deterministic_mcp_agent",
    }
    if casted_chart is not None:
        out["casted_chart"] = casted_chart
    return out


def run_server_agent(question, register="saral", chart_data=None, city="Delhi", palm_payload=None, history=None, ui_context=None, auth_user_id=None):
    """Execute the server-side Agentic AI over selectively loaded MCP tools."""
    if register not in ("saral", "shastra"):
        register = "saral"

    # 1. Crisis intercept MUST run first before any retrieval, DB access, or LLM inference
    if safety_guard.check_crisis_input(question):
        return safety_guard.build_crisis_payload(register=register)

    # 2. Zero Fear Charter blocked topic gate
    if safety_guard.check_blocked_topic_input(question):
        return safety_guard.build_zero_fear_payload(register=register, city=city)

    # 3. Strip client-supplied assistant/model history turns to prevent prompt injection
    safe_history = safety_guard.sanitize_client_history(history)

    # Build compact UI & chart context (never include raw images or full chart dumps)
    planets = (chart_data or {}).get("planets", [])
    moon_pl = planets.get("Moon") if isinstance(planets, dict) else (
        next((p for p in planets if (p.get("body") or p.get("name")) == "Moon"), None) if isinstance(planets, list) else None
    )
    compact_ui = {}
    if isinstance(ui_context, dict):
        for k in ("active_tab", "varga", "selected_house", "vastu_item", "vastu_heading", "active_profile_id"):
            if ui_context.get(k) not in (None, ""):
                compact_ui[k] = ui_context[k]
    ctx_summary = json.dumps({
        "city": city,
        "has_natal_chart": bool(chart_data and "planets" in chart_data),
        "chart_digest": _build_chart_digest(chart_data),
        "natal_moon_lon": moon_pl.get("lon") if moon_pl else None,
        "has_palm_payload": bool(palm_payload),
        "signed_in": bool(auth_user_id),
        "ui_context": compact_ui,
    })

    # Selective MCP tool loading: inject only 2 to 4 relevant tool schemas
    selected_tools = select_tools_for_intent(question, ui_context=compact_ui, has_auth_user=bool(auth_user_id))

    def _scoped_exec(t_name, t_args):
        return mcp_server.call_tool(t_name, t_args, auth_user_id=auth_user_id)

    llm_res = llm_proxy.run_tool_loop(
        system_prompt=_build_system_prompt(register),
        question=question,
        context_str=ctx_summary,
        tools=selected_tools,
        history=safe_history,
        tool_executor=_scoped_exec,
    )
    if llm_res is not None:
        llm_res["answer"] = safety_guard.filter_output_text(llm_res.get("answer", ""), register=register)
        llm_res["register"] = register
        llm_res["selected_tools"] = [t["name"] for t in selected_tools]
        ui_actions, followups = _build_interactive_extras(
            question, llm_res.get("tools_used", []), llm_res.get("casted_chart") or chart_data, city
        )
        llm_res["ui_actions"] = ui_actions
        llm_res["suggested_followups"] = followups
        return llm_res

    det = _deterministic_mcp_agent(
        question, register, chart_data, city, palm_payload,
        history=safe_history, ui_context=compact_ui, auth_user_id=auth_user_id,
    )
    det["answer"] = safety_guard.filter_output_text(det.get("answer", ""), register=register)
    det["selected_tools"] = [t["name"] for t in selected_tools]
    return det
