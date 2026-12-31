#!/usr/bin/env python3
"""
mcp_server.py - Gajkesari Model Context Protocol (MCP) Server

Exposes deterministic Jyotisha, Muhurat, Hastarekha, Vastu, and Shastra Reference tools
using the Model Context Protocol (JSON-RPC 2.0) over both:
  1. stdio transport (`python mcp_server.py`) for external MCP clients
  2. in-process / HTTP (`POST /mcp` in `app.py`) for the server-side Agentic AI
"""

import argparse
import datetime as dt
import json
import os
import re
import sys

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))
import cast_chart as cc

MCP_PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS = [
    {
        "name": "cast_chart",
        "description": "Cast a deterministic sidereal (Nirayana) Jyotisha natal & Prashna chart with Shodasavarga, Ashtakavarga, Vimshottari/Yogini/Chara Dasa, Yogas, and Vastu compass.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "Birth date YYYY-MM-DD"},
                "time": {"type": "string", "description": "Birth time HH:MM (24h)"},
                "city": {"type": "string", "description": "City name from gazetteer"},
                "tz": {"type": "number", "description": "UTC offset in hours, e.g. 5.5"},
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "name": {"type": "string"},
                "ayanamsa": {"type": "string", "enum": ["lahiri", "raman", "kp"]},
            },
            "required": ["date", "time"],
        },
    },
    {
        "name": "compute_muhurta",
        "description": "Compute Panchang-based auspicious and inauspicious daily time windows (Rahu Kaal, Yamaganda, Gulika Kaal, Abhijit Muhurta, 24 Planetary Horas, and Tarabala/Chandra Shuddhi) for a specific activity.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "Target date YYYY-MM-DD"},
                "time": {"type": "string", "description": "Query time HH:MM"},
                "city": {"type": "string", "description": "City name"},
                "tz": {"type": "number", "description": "UTC offset in hours of the supplied date and time; results are returned in the city's own local time"},
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "activity": {
                    "type": "string",
                    "enum": ["general", "buy_vehicle", "buy_goods", "meeting", "travel", "financial", "study", "property", "medical"],
                },
                "natal_moon_lon": {"type": "number", "description": "Optional natal Moon sidereal longitude (0-360) for personal Tarabala and Chandra Shuddhi"},
            },
            "required": ["date"],
        },
    },
    {
        "name": "evaluate_palm",
        "description": "Evaluate structured Hastarekha and Western Palmistry observations under references/hastarekha-samudrika.md (W1-W9, I1-I4) with optional Combined Jyotisha correlation. Never accepts raw images.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["observe", "western", "indian", "compare"]},
                "register": {"type": "string", "enum": ["saral", "shastra"]},
                "side": {"type": "string", "enum": ["left", "right", "unknown"]},
                "quality": {"type": "string", "enum": ["ok", "partial", "retake"]},
                "findings": {"type": "array", "items": {"type": "object"}},
                "mounts": {"type": "array", "items": {"type": "string"}},
                "combined": {"type": "boolean"},
                "chart": {"type": "object"},
                "question": {"type": "string"},
            },
        },
    },
    {
        "name": "search_references",
        "description": "Search the 18 digested classical Jyotisha, Vastu, and Samudrika Shastra reference manuals in references/ for citations and rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keyword or Sanskrit term to search"},
                "max_results": {"type": "integer", "description": "Maximum matching snippets (default 5)"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_acharyas",
        "description": "Return the verified human Acharya roster, specialties, ratings, and consultation tiers.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "compute_gochara",
        "description": "Compute live planetary transits (Gochara) and Vedha against a natal chart's Moon sign.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "natal_chart": {"type": "object", "description": "Natal chart JSON from cast_chart"},
                "transit_date": {"type": "string", "description": "Optional YYYY-MM-DD"},
                "transit_time": {"type": "string", "description": "Optional HH:MM"},
            },
            "required": ["natal_chart"],
        },
    },
    {
        "name": "generate_pdf",
        "description": "Prepare a secure POST /api/pdf download action for an A4 North or South Indian Kundali PDF (never embeds birth details in a GET URL).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string"},
                "time": {"type": "string"},
                "city": {"type": "string"},
                "tz": {"type": "number"},
                "name": {"type": "string"},
                "style": {"type": "string", "enum": ["north", "south"]},
            },
            "required": ["date", "time", "city"],
        },
    },
    {
        "name": "evaluate_vastu",
        "description": "Evaluate any of the 40 everyday Vastu items, 16 compass zones (22.5 deg), 32 outer Mukhya Dvara Padas (11.25 deg), zero-demolition remedies, and Personal Astro-Vastu overlay.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item": {"type": "string", "description": "One of the 40 item keys, e.g. work_chair, bed_head, main_door, kitchen_stove"},
                "heading": {"type": "number", "description": "Measured compass bearing 0-359.9"},
                "chart": {"type": "object", "description": "Optional natal chart JSON for Astro-Vastu overlay"},
                "home_map": {"type": "array", "items": {"type": "object"}, "description": "Optional list of saved home placements to score"},
            },
        },
    },
    {
        "name": "get_user_context",
        "description": "Read the currently signed-in user's own saved profiles (self, spouse, family), consented Palm Memory summaries (no raw photos), and saved Home Vastu maps. Strictly scoped to the authenticated session user.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "include": {
                    "type": "string",
                    "enum": ["all", "profiles", "palms", "vastu_maps"],
                    "description": "Optional subset to return",
                },
            },
        },
    },
    {
        "name": "compute_matchmaking",
        "description": "Compute deterministic Vedic Kundali Milan (North Indian 36 Guna Ashtakoota, Manglik Kuja Dosha with Parihara cancellations, D1/D9 synastry, and 5 pillar Life Together breakdown) for a Bride and Groom.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bride": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "date": {"type": "string"},
                        "time": {"type": "string"},
                        "city": {"type": "string"},
                        "tz": {"type": "number"},
                    },
                    "required": ["date", "time"],
                },
                "groom": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "date": {"type": "string"},
                        "time": {"type": "string"},
                        "city": {"type": "string"},
                        "tz": {"type": "number"},
                    },
                    "required": ["date", "time"],
                },
                "ayanamsa": {"type": "string", "enum": ["lahiri", "raman", "kp"]},
            },
            "required": ["bride", "groom"],
        },
    },
]


def _tool_cast_chart(args):
    import app as app_mod
    if not args.get("date") or not args.get("time"):
        raise ValueError("cast_chart requires 'date' and 'time'.")
    city_s = str(args.get("city") or "Delhi")
    lat_val = args.get("lat")
    lon_val = args.get("lon")
    if city_s.strip().lower() in cc.CITIES:
        lat_val, lon_val = None, None
    elif lat_val is None or lon_val is None:
        city_s = "Delhi"
    ns = argparse.Namespace(
        date=str(args["date"]),
        time=str(args["time"]),
        tz=float(args.get("tz", 5.5)),
        lat=float(lat_val) if lat_val is not None else None,
        lon=float(lon_val) if lon_val is not None else None,
        city=city_s,
        name=str(args.get("name") or "Seeker"),
        ayanamsa=str(args.get("ayanamsa") or "lahiri"),
        node="mean",
        query_date=None,
        prashna=True,
        pdf=None,
        style="north",
    )
    chart_data = cc.compute(ns)
    chart_data["gochara"] = app_mod.compute_live_gochara(chart_data)
    return chart_data


def _tool_compute_muhurta(args):
    # "tz" says how to read date/time: a number is a UTC offset, null means the city's own local time.
    tz_val = float(args["tz"]) if args.get("tz") is not None else (None if "tz" in args else 5.5)
    now_at_tz = dt.datetime.now(dt.UTC).replace(tzinfo=None) + dt.timedelta(hours=tz_val if tz_val is not None and abs(tz_val) <= 14 else 5.5)
    return cc.compute_muhurta(
        date_str=str(args.get("date") or now_at_tz.strftime("%Y-%m-%d")),
        time_str=str(args.get("time") or now_at_tz.strftime("%H:%M")),
        tz_hours=tz_val,
        lat=float(args["lat"]) if args.get("lat") is not None else None,
        lon=float(args["lon"]) if args.get("lon") is not None else None,
        city=str(args.get("city") or "Delhi"),
        activity=str(args.get("activity") or "general"),
        ayanamsa=str(args.get("ayanamsa") or "lahiri"),
        natal_moon_lon=float(args["natal_moon_lon"]) if args.get("natal_moon_lon") is not None else None,
    )


def _tool_evaluate_palm(args):
    import app as app_mod
    payload = dict(args)
    if "palms" not in payload:
        payload["palms"] = [{
            "image_id": "1",
            "side": args.get("side", "unknown"),
            "quality": args.get("quality", "ok"),
            "findings": args.get("findings") or [],
        }]
    return app_mod.evaluate_palm_reading(payload)


_REF_ALIASES = {
    "gajakesari": ["gajakesari", "gajkesari", "gaja-kesari", "gaja kesari"],
    "gajkesari": ["gajakesari", "gajkesari", "gaja-kesari", "gaja kesari"],
    "dasha": ["dasha", "dasa", "mahadasa", "mahadasha"],
    "dasa": ["dasa", "dasha", "mahadasa"],
    "navamsa": ["navamsa", "navamsha", "d9"],
    "navamsha": ["navamsa", "navamsha", "d9"],
    "vastu": ["vastu", "vaastu", "mandala"],
    "vaastu": ["vastu", "vaastu", "mandala"],
    "kundali": ["kundali", "kundli", "natal", "rasi"],
    "kundli": ["kundali", "kundli", "natal", "rasi"],
    "muhurat": ["muhurat", "muhurta", "panchanga"],
    "muhurta": ["muhurta", "muhurat", "panchanga"],
}


def _expand_query_terms(query):
    raw_terms = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) >= 2]
    groups = []
    for t in raw_terms:
        groups.append(_REF_ALIASES.get(t, [t]))
    return groups


_REF_CHUNKS_CACHE = None


def _load_reference_chunks(ref_dir):
    """Lazily parse and cache sanitized reference chunks once per process (P1-10)."""
    global _REF_CHUNKS_CACHE
    if _REF_CHUNKS_CACHE is not None:
        return _REF_CHUNKS_CACHE
    import safety_guard
    all_chunks = []
    if os.path.isdir(ref_dir):
        for fname in sorted(os.listdir(ref_dir)):
            if not fname.endswith(".md"):
                continue
            fpath = os.path.join(ref_dir, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                lines = f.readlines()
            cur_heading = fname
            cur_start = 1
            cur_lines = []
            skip_section = False
            for idx, line in enumerate(lines, start=1):
                stripped = line.strip()
                if stripped.startswith("#"):
                    if cur_lines and not skip_section:
                        body = "".join(cur_lines).strip()
                        all_chunks.append((fname, cur_start, cur_heading, cur_heading.lower(), body, body.lower()))
                    skip_section = safety_guard.is_restricted_reference_line(stripped)
                    cur_heading = stripped.lstrip("# ").strip()
                    cur_start = idx
                    cur_lines = [] if skip_section else [line]
                    continue
                if skip_section or safety_guard.is_restricted_reference_line(line):
                    continue
                cur_lines.append(line)
            if cur_lines and not skip_section:
                body = "".join(cur_lines).strip()
                all_chunks.append((fname, cur_start, cur_heading, cur_heading.lower(), body, body.lower()))
    _REF_CHUNKS_CACHE = all_chunks
    return _REF_CHUNKS_CACHE


def _center_snippet(body, body_low, term_groups, width=480):
    """Extract a match-centered snippet around the earliest matching term."""
    if len(body) <= width:
        return body
    earliest = None
    for alts in term_groups:
        for a in alts:
            pos = body_low.find(a)
            if pos >= 0 and (earliest is None or pos < earliest):
                earliest = pos
    if earliest is None or earliest < 120:
        return body[:width]
    start = max(0, earliest - 120)
    end = min(len(body), start + width)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(body) else ""
    return f"{prefix}{body[start:end].strip()}{suffix}"


def _tool_search_references(args):
    import safety_guard
    query = str(args.get("query") or "").strip().lower()
    max_res = min(int(args.get("max_results", 5)), 12)
    ref_dir = os.path.join(ROOT_DIR, "references")
    if not query:
        return {"query": query, "matches": []}
    if safety_guard.check_crisis_input(query) or safety_guard.check_blocked_topic_input(query):
        return {
            "query": query,
            "matches": [],
            "notice": "Longevity, Ayurdaya, Maraka, and medical diagnosis topics are excluded under the Gajkesari Zero Fear Charter.",
        }
    term_groups = _expand_query_terms(query)
    if not term_groups:
        return {"query": query, "matches": []}

    scored = []
    for fname, start_line, heading, h_low, body, b_low in _load_reference_chunks(ref_dir):
        score = 0.0
        matched_groups = 0
        for alts in term_groups:
            in_h = any(a in h_low for a in alts)
            in_b = any(a in b_low for a in alts)
            if in_h or in_b:
                matched_groups += 1
                score += (3.0 if in_h else 0.0) + (1.0 if in_b else 0.0)
        if matched_groups == 0:
            continue
        if matched_groups == len(term_groups):
            score += 5.0
        elif len(term_groups) > 1 and matched_groups < max(1, len(term_groups) - 1):
            continue
        scored.append((score, fname, start_line, heading, _center_snippet(body, b_low, term_groups, 480)))

    scored.sort(key=lambda x: (-x[0], x[1], x[2]))
    hits = [
        {"file": f"references/{fn}", "line": ln, "heading": hd, "snippet": sn}
        for _, fn, ln, hd, sn in scored[:max_res]
    ]
    return {"query": query, "matches": hits}


def _tool_get_acharyas(_args):
    import db
    return db.get_public_acharyas()


def _tool_compute_gochara(args):
    import app as app_mod
    natal = args.get("natal_chart") or {}
    return app_mod.compute_live_gochara(
        natal,
        transit_date=args.get("transit_date"),
        transit_time=args.get("transit_time") or "12:00",
    )


def _tool_generate_pdf(args):
    if not args.get("date") or not args.get("time") or not args.get("city"):
        raise ValueError("generate_pdf requires 'date', 'time', and 'city'.")
    params = {
        "date": str(args["date"]),
        "time": str(args["time"]),
        "city": str(args["city"]),
        "tz": float(args.get("tz", 5.5)),
        "name": str(args.get("name") or "Seeker"),
        "style": str(args.get("style") or "north"),
    }
    return {
        "status": "ready",
        "method": "POST",
        "endpoint": "/api/pdf",
        "payload": params,
        "ui_action": {"type": "download_pdf", "payload": params, "label": "Download Kundali PDF"},
        "style": params["style"],
    }


def _tool_evaluate_vastu(args):
    import vastu_engine as ve
    if isinstance(args.get("home_map"), list):
        return ve.evaluate_home_map(args["home_map"], chart_data=args.get("chart"))
    return ve.evaluate_vastu_heading(
        item_key=str(args.get("item") or "work_chair"),
        heading_deg=float(args.get("heading", 0.0)),
        chart_data=args.get("chart"),
    )


def _tool_get_user_context(args, auth_user_id=None):
    # Strictly ignore any client/LLM-supplied user_id; trust ONLY server-injected auth_user_id
    if not auth_user_id:
        return {"authenticated": False, "message": "Guest mode active. Sign in to let Guru Ji read saved family profiles or Home Vastu maps."}
    import db
    state = db.get_full_user_state(auth_user_id)
    if not state:
        return {"authenticated": False, "message": "No account records found for this session."}
    include = str((args or {}).get("include") or "all").lower()
    out = {"authenticated": True, "user_name": state["user"]["display_name"]}
    if include in ("all", "profiles"):
        out["profiles"] = [
            {
                "id": p["id"], "name": p["name"], "relation": p["relation"],
                "date": p["date"], "time": p["time"], "city": p["city"], "tz": p["tz"],
            }
            for p in state.get("profiles") or []
        ]
    if include in ("all", "palms"):
        out["palm_records"] = [
            {
                "palm_id": r["palm_id"], "label": r["label"], "side": r["side"],
                "findings": (r.get("features") or {}).get("findings") or [],
            }
            for r in state.get("palm_records") or []
        ]
    if include in ("all", "vastu_maps"):
        out["vastu_maps"] = [
            {
                "property_name": m["property_name"], "property_type": m["property_type"],
                "floor_label": m["floor_label"], "items": m.get("items") or [],
            }
            for m in state.get("vastu_maps") or []
        ]
    return out


def _tool_compute_matchmaking(args):
    from scripts.matchmaking_engine import compute_matchmaking
    bride = args.get("bride")
    groom = args.get("groom")
    if not isinstance(bride, dict) or not isinstance(groom, dict):
        raise ValueError("compute_matchmaking requires 'bride' and 'groom' dicts with date and time.")
    return compute_matchmaking(
        bride=bride,
        groom=groom,
        ayanamsa=str(args.get("ayanamsa") or "lahiri"),
    )


TOOL_DISPATCH = {
    "cast_chart": _tool_cast_chart,
    "compute_muhurta": _tool_compute_muhurta,
    "compute_matchmaking": _tool_compute_matchmaking,
    "evaluate_palm": _tool_evaluate_palm,
    "evaluate_vastu": _tool_evaluate_vastu,
    "compute_gochara": _tool_compute_gochara,
    "search_references": _tool_search_references,
    "get_acharyas": _tool_get_acharyas,
    "generate_pdf": _tool_generate_pdf,
    "get_user_context": _tool_get_user_context,
}


def call_tool(name, arguments=None, auth_user_id=None):
    """Execute an MCP tool by name and return its structured JSON result."""
    if name not in TOOL_DISPATCH:
        raise ValueError(f"Unknown MCP tool: {name}")
    safe_args = dict(arguments or {})
    if name == "get_user_context":
        safe_args.pop("user_id", None)
        return _tool_get_user_context(safe_args, auth_user_id=auth_user_id)
    return TOOL_DISPATCH[name](safe_args)


def list_resources():
    ref_dir = os.path.join(ROOT_DIR, "references")
    return [
        {
            "uri": f"gajkesari://references/{fname}",
            "name": fname,
            "mimeType": "text/markdown",
        }
        for fname in sorted(os.listdir(ref_dir))
        if fname.endswith(".md")
    ]


def read_resource(uri):
    import safety_guard
    prefix = "gajkesari://references/"
    if not uri.startswith(prefix):
        raise ValueError(f"Unsupported resource URI: {uri}")
    fname = os.path.basename(uri[len(prefix):])
    fpath = os.path.join(ROOT_DIR, "references", fname)
    if not os.path.isfile(fpath):
        raise ValueError(f"Resource not found: {uri}")
    with open(fpath, "r", encoding="utf-8") as f:
        return safety_guard.sanitize_reference_text(f.read())


def handle_jsonrpc(req, auth_user_id=None, require_auth_for_resources=False):
    """Handle a single MCP JSON-RPC 2.0 request dict and return response dict (or None for notifications)."""
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    try:
        if method == "initialize":
            result = {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "gajkesari-mcp", "version": "1.0.0"},
            }
        elif method == "tools/list":
            result = {"tools": MCP_TOOLS}
        elif method == "tools/call":
            t_name = params.get("name")
            t_args = params.get("arguments") or {}
            out = call_tool(t_name, t_args, auth_user_id=auth_user_id)
            result = {
                "content": [{"type": "text", "text": json.dumps(out)}],
                "structuredContent": out,
                "isError": False,
            }
        elif method == "resources/list":
            result = {"resources": list_resources()}
        elif method == "resources/read":
            if require_auth_for_resources and not auth_user_id:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32001, "message": "Authentication required to read resources."}}
            uri = params.get("uri", "")
            text = read_resource(uri)
            result = {"contents": [{"uri": uri, "mimeType": "text/markdown", "text": text}]}
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}

        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except Exception as exc:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": str(exc)}}


def main():
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_jsonrpc(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
