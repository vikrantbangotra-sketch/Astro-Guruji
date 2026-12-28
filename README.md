# Gajkesari (`thegajakesari.com`)

Gajkesari is an ethical, shastra grounded Vedic Jyotisha, Panchang Muhurat, Hastarekha Palmistry, and Vastu Shastra platform served from a single FastAPI backend for desktop web (`/`), mobile web and Android Capacitor app (`/app`), and the Acharya consultation console (`/acharya`).

## Run Locally in Under 10 Minutes

### 1. Prerequisites
* Python `3.11+` (tested on `3.11` and `3.14`)
* Node.js `20+` and `npm` (only needed for dev linting, Playwright E2E, or rebuilding Tailwind CSS)

### 2. Install Dependencies
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
npm ci
```

### 3. Start the Local Server (SQLite Default)
```bash
python app.py --port 8765
```
Open:
* Desktop workspace: `http://127.0.0.1:8765/website`
* Mobile app shell: `http://127.0.0.1:8765/app`
* Acharya console: `http://127.0.0.1:8765/acharya`
* Legal and DPDP notice: `http://127.0.0.1:8765/privacy`
* Health, liveness, and readiness probes: `http://127.0.0.1:8765/health`, `/livez`, `/readyz`

### 4. Run Database Migrations Explicitly (PostgreSQL or SQLite)
```bash
python scripts/migrate.py
```

### 5. Promote an Administrator Safely
```bash
python scripts/promote_admin.py --list
python scripts/promote_admin.py --user-id usr_xxxxxxxxxxxx --verify-email --confirm
```

### 6. Run the Full Local Quality and Security Verification Gate
```bash
# Core pre push gate (compile, Dockerfile check, JS syntax, pytest, live 8 module HTTP E2E)
python scripts/pre_push_check.py

# Static typing and linting
mypy --ignore-missing-imports app.py db.py rate_limiter.py llm_proxy.py mcp_server.py agent_engine.py safety_guard.py acharya_service.py
ruff check app.py db.py rate_limiter.py llm_proxy.py mcp_server.py agent_engine.py safety_guard.py acharya_service.py scripts/

# Rebuild self hosted Tailwind CSS after HTML class edits
npm run build:css

# Run Playwright + axe core accessibility and user journey checks against local server
node tests/e2e/audit_journeys.mjs
```

## Core Architecture
* `app.py`: FastAPI ASGI server, security headers, rate limiting, Google OAuth 2.0 + PKCE, and REST/SSE/MCP routes.
* `db.py` and `migrations/`: Dual driver persistence (`psycopg_pool` PostgreSQL in production, SQLite WAL locally) with advisory locked migrations and DPDP consultation data wiping.
* `safety_guard.py`: Crisis intercept (English, Hinglish, Devanagari), Zero Fear Charter input/output guards, and prompt injection history filtering.
* `llm_proxy.py`, `agent_engine.py`, `mcp_server.py`: Free tier first provider agnostic LLM gateway with circuit breakers, selective MCP tool routing, compact chart digests, and cached classical reference search.
* `scripts/cast_chart.py`, `scripts/palm_vision.py`, `scripts/hastarekha_rules.py`, `scripts/vastu_engine.py`: Deterministic sidereal ephemeris, transient RAM only palm tracing, and 16 zone / 32 Pada Vastu engines.
* `static/`: Desktop (`website.html`), mobile (`index.html`), Acharya portal (`acharya.html`), legal (`legal.html`), self hosted Tailwind (`css/tailwind.min.css`), and global WCAG readability layer (`css/accessibility.css`).

## Ethical Guardrails
All contributors must follow [AGENTS.md](./AGENTS.md), [SOUL.md](./SOUL.md), and [SKILL.md](./SKILL.md). Never commit secrets or `.env` files, never persist raw palm photos, and never violate the Zero Fear Charter.
