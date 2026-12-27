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
import urllib.request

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

BLOCKED_TOPICS_RE = re.compile(
    r"\b(die|death|lifespan|longevity|maraka|ayurdaya|when will i die|how long will i live|life expectancy|pass away|age at death|suicide|kill)\b",
    re.IGNORECASE,
)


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


def _call_gemini_chat(question, context_str, register, tools):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GAJKESARI_GEMINI_MODEL", "gemini-2.5-flash")
    sys_txt = _build_system_prompt(register)
    fn_decls = [{"name": t["name"], "description": t["description"], "parameters": t["inputSchema"]} for t in tools]
    contents = [{"role": "user", "parts": [{"text": f"Context:\n{context_str}\n\nQuestion: {question}"}]}]
    tools_used = []

    for _ in range(4):
        payload = {
            "system_instruction": {"parts": [{"text": sys_txt}]},
            "contents": contents,
            "tools": [{"function_declarations": fn_decls}],
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        cand = data["candidates"][0]["content"]
        contents.append(cand)
        parts = cand.get("parts", [])
        calls = [p["functionCall"] for p in parts if "functionCall" in p]
        if not calls:
            text_out = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
            return {"answer": text_out, "tools_used": tools_used, "backend": f"gemini:{model}"}
        fn_responses = []
        for fc in calls:
            t_name = fc["name"]
            t_args = fc.get("args") or {}
            t_out = _compact_tool_result(mcp_server.call_tool(t_name, t_args))
            tools_used.append({"tool": t_name, "arguments": t_args})
            fn_responses.append({"functionResponse": {"name": t_name, "response": {"result": t_out}}})
        contents.append({"role": "user", "parts": fn_responses})

    return {"answer": "Completed tool analysis.", "tools_used": tools_used, "backend": f"gemini:{model}"}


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


def _deterministic_mcp_agent(question, register, chart_data, city, palm_payload, history=None):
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

    has_chart = isinstance(chart_data, dict) and "planets" in chart_data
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
        if muh.get("status") == "ok":
            rn = muh["right_now"]
            recs = muh.get("recommended_windows", [])[:3]
            rec_str = "; ".join(f"{w['start']}–{w['end']} ({w['hora_lord']} Hora, {w['verdict']})" for w in recs) or "Check tomorrow or Abhijit Muhurta"
            rk = muh["dosha_kala_daytime"]["rahu_kaal"]
            ab = muh["abhijit_muhurta"]
            if register == "saral":
                sections.append(
                    f"For {muh['activity_label']} in {muh['place']} today ({muh['vara']['day_en']}): "
                    f"Right now ({rn['start']}–{rn['end']}) is {rn['verdict']} under {rn['hora_lord']} Hora. "
                    f"Top upcoming windows: {rec_str}. Avoid Rahu Kaal ({rk['start']}–{rk['end']}). "
                    f"Abhijit Muhurta is {ab['start']}–{ab['end']}."
                )
            else:
                sections.append(
                    f"Muhurta ({muh['place']}, Sunrise {muh['solar_events']['sunrise']}, Sunset {muh['solar_events']['sunset']}): "
                    f"Vara {muh['vara']['day_sanskrit']} ({muh['vara']['lord']}); Right now {rn['panchanga']['tithi']}, "
                    f"{rn['panchanga']['nakshatra']}, {rn['hora_lord']} Hora ({rn['verdict']}). "
                    f"Recommended: {rec_str}. Rahu Kaal: {rk['start']}–{rk['end']}; Abhijit: {ab['start']}–{ab['end']}."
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
        names = ", ".join(a["name"] for a in ach.get("acharyas", [])[:3])
        sections.append(f"Available human Acharyas for live consultation: {names}.")

    if re.search(r"\b(pdf|download)\b", q_low):
        if has_chart and isinstance(chart_data.get("meta"), dict):
            meta = chart_data["meta"]
            pdf_args = {
                "date": meta.get("date"),
                "time": meta.get("time"),
                "city": meta.get("city") or city or "Delhi",
                "tz": meta.get("tz", 5.5),
                "name": meta.get("name", "Seeker"),
            }
            if pdf_args["date"] and pdf_args["time"]:
                pdf_res = mcp_server.call_tool("generate_pdf", pdf_args)
                tools_used.append({"tool": "generate_pdf", "arguments": pdf_args})
                sections.append(f"Kundali PDF ready at {pdf_res['download_url']}.")
                extra_actions.append({"type": "download_pdf", "url": pdf_res["download_url"], "label": "Download Kundali PDF"})
        else:
            sections.append("Please cast your birth chart first before generating a Kundali PDF.")

    # 4. Classical Chart & Reference Grounding
    if not sections or re.search(r"\b(chart|kundali|career|marriage|dasa|dasha|vastu|transit|gochara|yoga|overview)\b", q_low):
        if has_chart:
            base_ans = app_mod.answer_guruji_question(question, register, chart_data)
            sections.append(base_ans["answer"])
            citations.extend(base_ans.get("citations") or [])
        elif not sections:
            sections.append("No natal chart is loaded yet. Submit your birth details to personalize chart readings, or ask about today's Muhurat or classical Shastra topics.")

    # Search references for an explicit shastra snippet if in Shastra mode
    if register == "shastra" and question:
        kw = next((w for w in re.findall(r"[a-zA-Z]{4,}", question) if w.lower() not in ("what", "when", "where", "which", "about", "today", "should")), "lagna")
        ref_res = mcp_server.call_tool("search_references", {"query": kw, "max_results": 2})
        tools_used.append({"tool": "search_references", "arguments": {"query": kw}})
        for m in ref_res.get("matches", []):
            citations.append(f"{m['file']}#L{m['line']}")

    ui_actions, followups = _build_interactive_extras(question, tools_used, chart_data, city, extra_actions)

    return {
        "answer": "\n\n".join(sections),
        "register": register,
        "tools_used": tools_used,
        "citations": sorted(set(citations)),
        "ui_actions": ui_actions,
        "suggested_followups": followups,
        "backend": "deterministic_mcp_agent",
    }


def run_server_agent(question, register="saral", chart_data=None, city="Delhi", palm_payload=None, history=None):
    """Execute the server-side Agentic AI over MCP tools."""
    if register not in ("saral", "shastra"):
        register = "saral"

    if BLOCKED_TOPICS_RE.search(question or ""):
        return {
            "answer": (
                "Under the Gajkesari Honesty Charter, I never calculate or predict lifespan, time of death, or Maraka timing. "
                "Let us focus on purposeful living, current Dasa strengths, or auspicious daily Muhurats."
            ),
            "register": register,
            "tools_used": [],
            "citations": ["references/sources-and-honesty.md", "SKILL.md"],
            "ui_actions": [{"type": "open_muhurta", "activity": "general", "city": city, "label": "Check Today's Muhurat"}],
            "suggested_followups": [
                "Best time for an important meeting today?",
                "What does my current Dasa support?",
            ],
            "backend": "honesty_guardrail",
        }

    # Try Cloud LLM with MCP Tool Calling if an API key is configured
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    planets = (chart_data or {}).get("planets", [])
    moon_pl = planets.get("Moon") if isinstance(planets, dict) else (
        next((p for p in planets if (p.get("body") or p.get("name")) == "Moon"), None) if isinstance(planets, list) else None
    )
    ctx_summary = json.dumps({
        "city": city,
        "has_natal_chart": bool(chart_data and "planets" in chart_data),
        "lagna": (chart_data or {}).get("lagna", {}).get("sign"),
        "natal_moon_lon": moon_pl.get("lon") if moon_pl else None,
        "active_dasa": (chart_data or {}).get("active_dasa"),
        "has_palm_payload": bool(palm_payload),
        "recent_history": (history or [])[-4:],
    })

    if gemini_key:
        try:
            res = _call_gemini_chat(question, ctx_summary, register, mcp_server.MCP_TOOLS)
            res["register"] = register
            ui_actions, followups = _build_interactive_extras(question, res.get("tools_used", []), chart_data, city)
            res["ui_actions"] = ui_actions
            res["suggested_followups"] = followups
            return res
        except Exception:
            pass

    if openai_key:
        try:
            messages = [
                {"role": "system", "content": _build_system_prompt(register)},
                {"role": "user", "content": f"Context: {ctx_summary}\n\nQuestion: {question}"},
            ]
            tools_used = []
            for _ in range(4):
                msg, model_name = _call_openai_chat(messages, mcp_server.MCP_TOOLS)
                messages.append(msg)
                t_calls = msg.get("tool_calls") or []
                if not t_calls:
                    ui_actions, followups = _build_interactive_extras(question, tools_used, chart_data, city)
                    return {
                        "answer": msg.get("content", ""),
                        "register": register,
                        "tools_used": tools_used,
                        "ui_actions": ui_actions,
                        "suggested_followups": followups,
                        "backend": f"openai:{model_name}",
                    }
                for tc in t_calls:
                    fn = tc["function"]["name"]
                    f_args = json.loads(tc["function"].get("arguments") or "{}")
                    t_out = _compact_tool_result(mcp_server.call_tool(fn, f_args))
                    tools_used.append({"tool": fn, "arguments": f_args})
                    messages.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(t_out)})
        except Exception:
            pass

    return _deterministic_mcp_agent(question, register, chart_data, city, palm_payload, history=history)
