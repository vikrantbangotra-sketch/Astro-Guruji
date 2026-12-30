#!/usr/bin/env python3
"""
llm_proxy.py - Lightweight pure-Python provider-agnostic LLM gateway for Gajkesari.

Zero heavy dependencies (stdlib urllib only) to respect the 512 MB Render Starter RAM budget.
Free-tier-first routing order:
  1. Google Gemini (`GEMINI_API_KEY`, default `gemini-2.5-flash`)
  2. Groq (`GROQ_API_KEY`, default `llama-3.3-70b-versatile`)
  3. OpenRouter (`OPENROUTER_API_KEY`, default `meta-llama/llama-3.3-70b-instruct:free`)
  4. Anthropic Claude (`ANTHROPIC_API_KEY`, default `claude-3-5-haiku-latest`)
  5. OpenAI (`OPENAI_API_KEY`, default `gpt-4o-mini`)

Includes:
  - Per-provider schema sanitization (Gemini, OpenAI-compatible, Anthropic)
  - Per-provider circuit breaker (opens 60s after 2 consecutive 429/5xx failures)
  - Bounded timeout (25s), max_tokens (900), and max tool rounds (4)
  - Concise stderr error logging (never prints API keys)
"""

import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from typing import Any

_KEY_QUERY_RE = re.compile(r"([?&]key=)[^&\s\"']+", re.IGNORECASE)


def _redact_secrets(text):
    s = str(text or "")
    s = _KEY_QUERY_RE.sub(r"\1[REDACTED]", s)
    for env_name in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        val = (os.environ.get(env_name) or "").strip()
        if val and len(val) >= 6:
            s = s.replace(val, "[REDACTED]")
    return s


def _safe_tool_call(tool_executor, t_name, t_args):
    try:
        return tool_executor(t_name, t_args)
    except Exception as exc:
        return {"error": f"Tool '{t_name}' failed: {type(exc).__name__}: {exc}"}

DEFAULT_TIMEOUT_SEC = 20
DEFAULT_TOTAL_DEADLINE_SEC = 25.0
DEFAULT_MAX_TOKENS = 900
DEFAULT_MAX_ROUNDS = 4
CIRCUIT_FAIL_THRESHOLD = 2
CIRCUIT_COOLDOWN_SEC = 60

_circuit_lock = threading.Lock()
_circuit_state: dict[str, dict[str, Any]] = {}


def _get_state(provider):
    return _circuit_state.setdefault(provider, {"failures": 0, "opened_until": 0.0, "last_status": None})


def is_circuit_open(provider):
    with _circuit_lock:
        st = _get_state(provider)
        if st["opened_until"] > time.time():
            return True
        if st["opened_until"] and st["opened_until"] <= time.time():
            st["opened_until"] = 0.0
            st["failures"] = 0
        return False


def record_success(provider):
    with _circuit_lock:
        st = _get_state(provider)
        st["failures"] = 0
        st["opened_until"] = 0.0
        st["last_status"] = "ok"


def record_failure(provider, http_code=None):
    with _circuit_lock:
        st = _get_state(provider)
        st["last_status"] = f"error:{http_code}" if http_code else "error"
        if http_code in (429, 500, 502, 503, 504) or http_code is None:
            st["failures"] += 1
            if st["failures"] >= CIRCUIT_FAIL_THRESHOLD:
                st["opened_until"] = time.time() + CIRCUIT_COOLDOWN_SEC


def reset_circuits():
    """Clear all circuit breaker state (used in automated tests)."""
    with _circuit_lock:
        _circuit_state.clear()


def _provider_configs():
    return [
        {
            "name": "gemini",
            "api_key": os.environ.get("GEMINI_API_KEY", "").strip(),
            "model": os.environ.get("GAJKESARI_GEMINI_MODEL", "gemini-2.5-flash"),
            "kind": "gemini",
        },
        {
            "name": "groq",
            "api_key": os.environ.get("GROQ_API_KEY", "").strip(),
            "model": os.environ.get("GAJKESARI_GROQ_MODEL", "llama-3.3-70b-versatile"),
            "kind": "openai_compat",
            "url": "https://api.groq.com/openai/v1/chat/completions",
        },
        {
            "name": "openrouter",
            "api_key": os.environ.get("OPENROUTER_API_KEY", "").strip(),
            "model": os.environ.get("GAJKESARI_OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
            "kind": "openai_compat",
            "url": "https://openrouter.ai/api/v1/chat/completions",
        },
        {
            "name": "anthropic",
            "api_key": os.environ.get("ANTHROPIC_API_KEY", "").strip(),
            "model": os.environ.get("GAJKESARI_CLAUDE_MODEL", "claude-3-5-haiku-latest"),
            "kind": "anthropic",
            "url": "https://api.anthropic.com/v1/messages",
        },
        {
            "name": "openai",
            "api_key": os.environ.get("OPENAI_API_KEY", "").strip(),
            "model": os.environ.get("GAJKESARI_OPENAI_MODEL", "gpt-4o-mini"),
            "kind": "openai_compat",
            "url": "https://api.openai.com/v1/chat/completions",
        },
    ]


def get_provider_status():
    """Return configured provider names and circuit states without leaking secrets."""
    out = []
    for cfg in _provider_configs():
        name = cfg["name"]
        configured = bool(cfg["api_key"])
        if not configured:
            continue
        out.append({
            "name": name,
            "model": cfg["model"],
            "circuit_open": is_circuit_open(name),
        })
    return out


# ----------------------------- Schema Sanitizers -----------------------------

def sanitize_gemini_schema(schema):
    """Strip JSON Schema keys unsupported by Gemini REST function_declarations."""
    if not isinstance(schema, dict):
        return schema
    drop_keys = {"default", "additionalProperties", "$schema", "title", "examples"}
    out = {}
    for k, v in schema.items():
        if k in drop_keys:
            continue
        if k == "properties" and isinstance(v, dict):
            out[k] = {pk: sanitize_gemini_schema(pv) for pk, pv in v.items()}
        elif k == "items" and isinstance(v, dict):
            out[k] = sanitize_gemini_schema(v)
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


def build_gemini_fn_decls(tools):
    decls = []
    for t in tools:
        entry = {"name": t["name"], "description": t["description"]}
        raw_schema = t.get("inputSchema") or {}
        if raw_schema.get("properties"):
            entry["parameters"] = sanitize_gemini_schema(raw_schema)
        decls.append(entry)
    return decls


def build_openai_tools(tools):
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t.get("inputSchema") or {"type": "object", "properties": {}},
            },
        }
        for t in tools
    ]


def build_anthropic_tools(tools):
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t.get("inputSchema") or {"type": "object", "properties": {}},
        }
        for t in tools
    ]


# ----------------------------- HTTP Helper -----------------------------

def _post_json(url, payload, headers, timeout=DEFAULT_TIMEOUT_SEC):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _compact_result(res):
    """Compact tool responses for LLM context windows (reduces 101 KB cast_chart to ~1.5 KB)."""
    if not isinstance(res, dict):
        return res
    if "planets" in res and "lagna" in res:
        planets = res.get("planets") or []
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
            for y in (res.get("yogas") or [])[:6]
            if isinstance(y, dict)
        ]
        sav_raw = (res.get("ashtakavarga") or {}).get("sarvashtakavarga_by_house") or {}
        sav_compact = {
            k: (v.get("bindus") if isinstance(v, dict) else v)
            for k, v in sav_raw.items()
        }
        digest = {
            "schema_version": "1.0",
            "input": res.get("input"),
            "lagna": {
                "sign": (res.get("lagna") or {}).get("sign"),
                "lord": (res.get("lagna") or {}).get("lord"),
                "deg": (res.get("lagna") or {}).get("deg"),
            },
            "janma_nakshatra": res.get("janma_nakshatra"),
            "planets": pl_list,
            "active_dasa": res.get("active_dasa"),
            "active_yogini": res.get("active_yogini"),
            "yogas": yogas,
            "sav_houses": sav_compact,
        }
        if res.get("accuracy_warning"):
            digest["accuracy_warning"] = res["accuracy_warning"]
        return digest
    out = dict(res)
    out.pop("all_windows", None)
    out.pop("timeline_24h", None)
    out.pop("vargas", None)
    out.pop("ashtakavarga", None)
    return out


# ----------------------------- Provider Tool Loops -----------------------------

def _run_gemini_loop(cfg, system_prompt, question, context_str, tools, history, tool_executor, max_rounds, max_tokens, timeout, deadline=None):
    model = cfg["model"]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": cfg["api_key"],
    }
    fn_decls = build_gemini_fn_decls(tools)

    contents = []
    for h in (history or [])[-8:]:
        role = "model" if h.get("role") in ("assistant", "model") else "user"
        txt = str(h.get("content") or "").strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt}]})
    contents.append({"role": "user", "parts": [{"text": f"Context:\n{context_str}\n\nQuestion: {question}"}]})

    tools_used = []
    casted_chart = None
    use_tools = bool(fn_decls)

    for _ in range(max_rounds):
        req_timeout = timeout
        if deadline is not None:
            rem = deadline - time.monotonic()
            if rem <= 1.0:
                raise TimeoutError("Total LLM wall-clock deadline exceeded")
            req_timeout = min(timeout, rem)
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.3},
        }
        if use_tools and fn_decls:
            payload["tools"] = [{"function_declarations": fn_decls}]
        try:
            data = _post_json(url, payload, headers, timeout=req_timeout)
        except urllib.error.HTTPError as he:
            if use_tools and he.code == 400 and not tools_used:
                use_tools = False
                payload.pop("tools", None)
                data = _post_json(url, payload, headers, timeout=req_timeout)
            else:
                raise
        cands = data.get("candidates") or []
        prompt_block = (data.get("promptFeedback") or {}).get("blockReason")
        if not cands or prompt_block:
            return {
                "answer": (
                    "I cannot answer that phrasing directly under safety guidelines. "
                    "Please rephrase your question constructively around your chart themes, daily Muhurat, or Vastu balance."
                ),
                "tools_used": tools_used,
                "backend": f"gemini:{model}:safety_refusal",
            }
        first_cand = cands[0]
        if first_cand.get("finishReason") in ("SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT") and not (first_cand.get("content") or {}).get("parts"):
            return {
                "answer": (
                    "I cannot answer that phrasing directly under safety guidelines. "
                    "Please rephrase your question constructively around your chart themes, daily Muhurat, or Vastu balance."
                ),
                "tools_used": tools_used,
                "backend": f"gemini:{model}:safety_refusal",
            }
        cand = first_cand.get("content") or {"role": "model", "parts": []}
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
            raw_out = _safe_tool_call(tool_executor, t_name, t_args)
            if t_name == "cast_chart" and isinstance(raw_out, dict) and "planets" in raw_out:
                casted_chart = raw_out
            tools_used.append({"tool": t_name, "arguments": t_args})
            fn_responses.append({"functionResponse": {"name": t_name, "response": {"result": _compact_result(raw_out)}}})
        contents.append({"role": "user", "parts": fn_responses})

    out = {"answer": "Completed tool analysis.", "tools_used": tools_used, "backend": f"gemini:{model}"}
    if casted_chart is not None:
        out["casted_chart"] = casted_chart
    return out


def _run_openai_compat_loop(cfg, system_prompt, question, context_str, tools, history, tool_executor, max_rounds, max_tokens, timeout, deadline=None):
    model = cfg["model"]
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg['api_key']}",
    }
    if cfg["name"] == "openrouter":
        headers["HTTP-Referer"] = os.environ.get("APP_DOMAIN", "https://thegajakesari.com")
        headers["X-Title"] = "Gajkesari"

    messages = [{"role": "system", "content": system_prompt}]
    for h in (history or [])[-8:]:
        role = "assistant" if h.get("role") in ("assistant", "model") else "user"
        txt = str(h.get("content") or "").strip()
        if txt:
            messages.append({"role": role, "content": txt})
    messages.append({"role": "user", "content": f"Context:\n{context_str}\n\nQuestion: {question}"})

    oai_tools = build_openai_tools(tools)
    tools_used = []
    casted_chart = None

    for _ in range(max_rounds):
        req_timeout = timeout
        if deadline is not None:
            rem = deadline - time.monotonic()
            if rem <= 1.0:
                raise TimeoutError("Total LLM wall-clock deadline exceeded")
            req_timeout = min(timeout, rem)
        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": max_tokens,
        }
        if oai_tools:
            payload["tools"] = oai_tools
        data = _post_json(cfg["url"], payload, headers, timeout=req_timeout)
        msg = data["choices"][0]["message"]
        messages.append(msg)
        t_calls = msg.get("tool_calls") or []
        if not t_calls:
            out = {"answer": (msg.get("content") or "").strip(), "tools_used": tools_used, "backend": f"{cfg['name']}:{model}"}
            if casted_chart is not None:
                out["casted_chart"] = casted_chart
            return out
        for tc in t_calls:
            fn = tc["function"]["name"]
            try:
                f_args = json.loads(tc["function"].get("arguments") or "{}")
            except Exception:
                f_args = {}
            raw_out = _safe_tool_call(tool_executor, fn, f_args)
            if fn == "cast_chart" and isinstance(raw_out, dict) and "planets" in raw_out:
                casted_chart = raw_out
            tools_used.append({"tool": fn, "arguments": f_args})
            messages.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(_compact_result(raw_out))})

    out = {"answer": "Completed tool analysis.", "tools_used": tools_used, "backend": f"{cfg['name']}:{model}"}
    if casted_chart is not None:
        out["casted_chart"] = casted_chart
    return out


def _run_anthropic_loop(cfg, system_prompt, question, context_str, tools, history, tool_executor, max_rounds, max_tokens, timeout, deadline=None):
    model = cfg["model"]
    headers = {
        "Content-Type": "application/json",
        "x-api-key": cfg["api_key"],
        "anthropic-version": "2023-06-01",
    }
    messages = []
    for h in (history or [])[-8:]:
        role = "assistant" if h.get("role") in ("assistant", "model") else "user"
        txt = str(h.get("content") or "").strip()
        if txt:
            messages.append({"role": role, "content": txt})
    messages.append({"role": "user", "content": f"Context:\n{context_str}\n\nQuestion: {question}"})

    ant_tools = build_anthropic_tools(tools)
    tools_used = []
    casted_chart = None

    for _ in range(max_rounds):
        req_timeout = timeout
        if deadline is not None:
            rem = deadline - time.monotonic()
            if rem <= 1.0:
                raise TimeoutError("Total LLM wall-clock deadline exceeded")
            req_timeout = min(timeout, rem)
        payload = {
            "model": model,
            "system": system_prompt,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.3,
        }
        if ant_tools:
            payload["tools"] = ant_tools
        data = _post_json(cfg["url"], payload, headers, timeout=req_timeout)
        blocks = data.get("content") or []
        messages.append({"role": "assistant", "content": blocks})
        tool_uses = [b for b in blocks if b.get("type") == "tool_use"]
        if not tool_uses:
            text_out = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
            out = {"answer": text_out, "tools_used": tools_used, "backend": f"anthropic:{model}"}
            if casted_chart is not None:
                out["casted_chart"] = casted_chart
            return out
        results = []
        for tu in tool_uses:
            t_name = tu["name"]
            t_args = tu.get("input") or {}
            raw_out = _safe_tool_call(tool_executor, t_name, t_args)
            if t_name == "cast_chart" and isinstance(raw_out, dict) and "planets" in raw_out:
                casted_chart = raw_out
            tools_used.append({"tool": t_name, "arguments": t_args})
            results.append({
                "type": "tool_result",
                "tool_use_id": tu["id"],
                "content": json.dumps(_compact_result(raw_out)),
            })
        messages.append({"role": "user", "content": results})

    out = {"answer": "Completed tool analysis.", "tools_used": tools_used, "backend": f"anthropic:{model}"}
    if casted_chart is not None:
        out["casted_chart"] = casted_chart
    return out


# ----------------------------- Public Orchestrator -----------------------------

def run_tool_loop(
    system_prompt,
    question,
    context_str,
    tools,
    history,
    tool_executor,
    max_rounds=DEFAULT_MAX_ROUNDS,
    max_tokens=DEFAULT_MAX_TOKENS,
    timeout=DEFAULT_TIMEOUT_SEC,
    total_deadline_sec=DEFAULT_TOTAL_DEADLINE_SEC,
):
    """Try configured LLM providers in free-tier-first order with circuit breaker failover and total wall-clock deadline."""
    deadline = time.monotonic() + float(total_deadline_sec)
    for cfg in _provider_configs():
        rem = deadline - time.monotonic()
        if rem <= 1.0:
            print("[llm_proxy] Total wall-clock deadline reached; falling back to deterministic agent.", file=sys.stderr, flush=True)
            break
        name = cfg["name"]
        if not cfg["api_key"]:
            continue
        if is_circuit_open(name):
            continue
        try:
            eff_timeout = min(float(timeout), rem)
            if cfg["kind"] == "gemini":
                res = _run_gemini_loop(cfg, system_prompt, question, context_str, tools, history, tool_executor, max_rounds, max_tokens, eff_timeout, deadline=deadline)
            elif cfg["kind"] == "openai_compat":
                res = _run_openai_compat_loop(cfg, system_prompt, question, context_str, tools, history, tool_executor, max_rounds, max_tokens, eff_timeout, deadline=deadline)
            elif cfg["kind"] == "anthropic":
                res = _run_anthropic_loop(cfg, system_prompt, question, context_str, tools, history, tool_executor, max_rounds, max_tokens, eff_timeout, deadline=deadline)
            else:
                continue
            if not res or not str(res.get("answer") or "").strip():
                print(f"[llm_proxy] {name} returned empty answer; falling back.", file=sys.stderr, flush=True)
                continue
            record_success(name)
            return res
        except urllib.error.HTTPError as he:
            err_preview = ""
            try:
                err_preview = _redact_secrets(he.read().decode("utf-8", errors="replace")[:260])
            except Exception:
                pass
            record_failure(name, he.code)
            print(f"[llm_proxy] {name} HTTP {he.code}: {err_preview}", file=sys.stderr, flush=True)
        except Exception as exc:
            record_failure(name, None)
            print(f"[llm_proxy] {name} failed: {type(exc).__name__}: {_redact_secrets(exc)}", file=sys.stderr, flush=True)
    return None
