# Guru Ji Agent Architecture & Phased Roadmap

This concise guide documents the **Phase 1 production upgrade** live in Gajkesari (`thegajakesari.com`) and the focused roadmap for Phases 2 through 4, engineered to stay comfortably within Render's `512 MB` RAM Starter budget.

## Hard Production Constraints
* **No heavy frameworks:** Pure Python standard library (`urllib.request`) replaces `LiteLLM`, `LangChain`, and local vector databases.
* **RAM only palm scanning:** `POST /api/palm/scan` processes images strictly in memory and discards buffers immediately; raw photos are never persisted to disk, PostgreSQL, or logs.
* **Deterministic math first:** `scripts/cast_chart.py`, `scripts/vastu_engine.py`, and `scripts/hastarekha_rules.py` remain the sole sources of factual truth; LLMs only explain verified tool results.
* **Zero Fear Charter:** Death timing, lifespan, Maraka calculations, medical verdicts, and fear based upsells are hard blocked at Tier 0 before any LLM call.

## Phase 1 (Shipped & Verified)
1. **Free Tier First LLM Proxy (`llm_proxy.py`):** Routes automatically across `GEMINI_API_KEY` (`gemini-2.5-flash`), `GROQ_API_KEY` (`llama-3.3-70b-versatile`), `OPENROUTER_API_KEY` (free tier Llama 3.3), optional `ANTHROPIC_API_KEY`, and optional `OPENAI_API_KEY`, with per provider circuit breakers (`2` consecutive `429` or `5xx` errors trigger a `60s` cooldown), token caps (`900`), and deterministic MCP fallback.
2. **Selective MCP Tool Router (`agent_engine.py` + `mcp_server.py`):** Preserves all `8` existing MCP tools and adds server authorized `get_user_context` (`9` total), strictly scoped by verified `user_id` from cookie or Bearer session. Each message loads only `2` to `4` relevant tool schemas to cut latency and token usage.
3. **Live UI Context & Executable Action Chips:** Both `static/website.html` and `static/index.html` pass compact `ui_context` (`active_tab`, `varga`, `selected_house`, `vastu_item`, `vastu_heading`, `active_profile_id`) and render clickable `ui_actions` chips (`open_kundali`, `open_muhurta`, `open_vastu`, `switch_tab`, `download_pdf`) under Guru Ji's replies.

## Phases 2 to 4 (Future Roadmap)
* **Phase 2 (Personalised Intelligence):** Opt in long term user preference memory, lightweight BM25 passage ranking over `references/` (`170 KB`), and cross profile family comparison summaries.
* **Phase 3 (Proactive Intelligence):** Opt in daily Panchang morning briefings, Dasa transition notices, quiet hours, and suppression of repeated suggestions.
* **Phase 4 (Advanced Harness):** Voice input and output, specialist domain workflows, and automated regression evaluation across English, Hindi, and Hinglish user journeys.
