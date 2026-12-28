# Gajkesari Commercial Release Quality & Security Audit Plan

* **Date Checked:** `2026-12-28`
* **Audited Baseline Commit:** `ce95009` on `main` (Read only inventory; zero source files modified, zero tools installed, zero deployments)
* **Live Service Referenced (Not Touched):** Render service `gajkesari-web` (`thegajakesari.com`) + Render PostgreSQL `gajkesari-db`

---

## Step 1: Project Inventory & Architecture Map (Read Only)

### 1.1 Tech Stack, Runtimes, Database, Hosting & Build Commands

| Layer | Technology & Details |
|---|---|
| **Backend Language & Runtime** | Python (`3.11-slim` in `Dockerfile`; local machine `3.14.3`) |
| **Web Framework & ASGI Server** | FastAPI (`>=0.115.0`) + Uvicorn (`uvicorn[standard]>=0.30.0`, 1 worker on Render Starter `512 MB` RAM) |
| **Frontend Web & Mobile Web** | Vanilla HTML5 + inline JavaScript + self hosted compiled CSS (`static/css/tailwind.min.css`) across 4 interfaces: `static/website.html` (Desktop `/`), `static/index.html` & duplicate `static/gajkesari.html` (Mobile `/app`), `static/acharya.html` (Acharya Console `/acharya`), `static/legal.html` (`/privacy`, `/terms`, `/refund`, `/contact`) |
| **Mobile Native Shells** | Capacitor `^6.1.2` (`@capacitor/core`, `@capacitor/android`, `@capacitor/cli`, `sharp`) in `mobile/` (Seeker APK) and `mobile-acharya/` (Acharya APK), built via GitHub Actions (`build-android-apk.yml`, `build-acharya-apk.yml`) |
| **Package Managers** | Python `pip` (`requirements.txt`, 13 unpinned `>=` packages; `pytest 9.2.0` installed locally); Node.js `v24.18.0` / `npm 11.16.0` (only in `mobile/` and `mobile-acharya/`; no root `package.json` yet) |
| **Database & Migrations** | PostgreSQL `18.7` (`psycopg[binary]`, `psycopg-pool`, Render `Basic-256mb` in production) with SQLite fallback for local development; 3 SQL migrations in `migrations/` (`001_core_schema.sql`, `002_acharya_platform.sql`, `003_google_oauth.sql`) |
| **Domain Engines** | `scripts/cast_chart.py` (`pyswisseph` primary + analytical fallback + `reportlab` PDF), `scripts/palm_vision.py` (OpenCV + scikit image + Pillow + NumPy, RAM only), `scripts/hastarekha_rules.py`, `scripts/vastu_engine.py`, `references/` (18 classical Shastra manuals) |
| **Hosting & CI** | Render Blueprint (`render.yaml`, Docker runtime, `autoDeploy: false`, Singapore region), Railway fallback (`railway.json`), GitHub Actions CI (`.github/workflows/ci.yml`), local pre push gate (`scripts/pre_push_check.py`) |
| **Local Container Note** | `docker` CLI is **not installed** on this Windows machine (`FileNotFoundError`). Containerized scans (`zaproxy/zaproxy`) must either use the official portable ZAP release locally against `127.0.0.1` or run inside GitHub Actions against an ephemeral local server. |
| **Build & Test Commands** | Local dev server: `python app.py --port 8765` · Unit tests: `python -m pytest -v tests/` · Full pre push gate: `python scripts/pre_push_check.py` · Mobile Android sync: `npm run sync:android` (inside `mobile/` or `mobile-acharya/`) |

### 1.2 Simple System Connection Map

```mermaid
flowchart LR
    subgraph Clients["User Screens (4 Interfaces + 2 APK Shells)"]
        W["Desktop Web (/ -> static/website.html)"]
        M["Mobile Web (/app -> static/index.html & gajkesari.html)"]
        A["Acharya Console (/acharya -> static/acharya.html)"]
        L["Legal & DPDP (/privacy /terms /refund /contact -> static/legal.html)"]
        APK["Android Capacitor APKs (mobile/ & mobile-acharya/)"]
    end

    subgraph Server["FastAPI ASGI Server (app.py, 64 Routes)"]
        Auth["Auth & Google OAuth PKCE (/api/auth/*)"]
        Core["Chart, Muhurat, Gochara, PDF (/api/chart, /api/muhurta, /api/gochara, /api/pdf)"]
        Palm["Palm Vision RAM Pipeline (/api/palm/scan, /api/palm, /api/palms/*)"]
        Vastu["Vastu Compass & Home Maps (/api/vastu, /api/vastu/items, /api/vastu/maps)"]
        Guru["Guru Ji Agent & MCP (/api/ask, /api/agent, /mcp, /api/mcp/*)"]
        Ach["Acharya Queue, SSE & Calls (/api/acharyas*, /api/consultations*, /api/acharya/*, /api/admin/*)"]
    end

    subgraph Engines["Local Python Engines & Guards"]
        SG["safety_guard.py (Crisis & Zero Fear)"]
        RL["rate_limiter.py (Redis / In Memory)"]
        CC["scripts/cast_chart.py (pyswisseph + PDF)"]
        PV["scripts/palm_vision.py + hastarekha_rules.py"]
        VE["scripts/vastu_engine.py (16 Zones, 32 Padas, 40 Items)"]
        AE["agent_engine.py + mcp_server.py + references/ (18 manuals)"]
        AS["acharya_service.py (SSE Hub + Copilot + LiveKit JWT)"]
    end

    subgraph Storage["Persistence & External Services"]
        DB[("PostgreSQL / SQLite (db.py: users, sessions, oauth_identities, profiles, palm_records, vastu_maps, acharya_profiles, consultations)")]
        LLM["llm_proxy.py -> Gemini / Groq / OpenRouter / Claude / OpenAI"]
        GOOG["Google OAuth 2.0 (accounts.google.com, oauth2.googleapis.com)"]
        OPT["Optional Services: LiveKit WebRTC, Redis (REDIS_URL), FCM Push"]
    end

    APK --> M
    APK --> A
    W & M --> Auth & Core & Palm & Vastu & Guru & Ach
    A --> Auth & Ach
    L --> Server

    Auth --> RL & DB & GOOG
    Core --> CC
    Palm --> PV & DB
    Vastu --> VE & DB
    Guru --> SG & RL & AE & LLM & DB
    Ach --> AS & SG & RL & DB & OPT
```

### 1.3 Complete Route Surface (`app.py`, 64 Routes)
* **Pages & Static Assets (15):** `GET /`, `/index.html`, `/website`, `/app`, `/app/`, `/mobile`, `/gajkesari.html`, `/acharya`, `/acharya/`, `/privacy`, `/terms`, `/refund`, `/contact`, `/static/css/{filename}`, `/static/vendor/{filename}`, `/favicon.ico`, `/health`, `/api/qr`.
* **Auth, Account & Google OAuth (9):** `GET /api/auth/me`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/config`, `GET /api/auth/google/start`, `GET /api/auth/google/callback`, `GET /api/account/export`, `DELETE /api/account`.
* **User Data Sync (6):** `POST /api/profiles`, `DELETE /api/profiles/{profile_id}`, `POST /api/palms/sync`, `DELETE /api/palms/{rec_id}`, `POST /api/vastu/maps`, `DELETE /api/vastu/maps/{map_id}`.
* **Jyotisha, Palm, Vastu & Guru Ji / MCP (15):** `POST /api/chart`, `GET /api/pdf` (`405`), `POST /api/pdf`, `POST /api/muhurta`, `POST /api/gochara`, `POST /api/palm/scan`, `POST /api/palm`, `GET /api/vastu/items`, `POST /api/vastu`, `GET /api/references`, `POST /api/ask`, `POST /api/agent`, `GET /api/mcp/tools`, `POST /api/mcp/call`, `POST /mcp`.
* **Acharya Marketplace, Queue, SSE & Admin (17):** `GET /api/acharyas`, `GET /api/acharyas/{acharya_id}/slots`, `POST /api/consultations`, `GET /api/consultations/mine`, `POST /api/consultations/{cid}/call-token`, `POST /api/acharya/apply`, `GET /api/acharya/me`, `POST /api/acharya/heartbeat`, `GET /api/acharya/stream`, `GET /api/acharya/queue`, `POST /api/acharya/consultations/{cid}/claim`, `POST /api/acharya/consultations/{cid}/reply`, `GET /api/acharya/schedule`, `POST /api/acharya/schedule`, `GET /api/admin/acharyas`, `POST /api/admin/acharyas/{acharya_user_id}/status`.

---

## Step 2 & Step 3: Approved Tool Selection & Provenance Proof Table

**Status:** **NO TOOLS INSTALLED YET.** Waiting for explicit approval of this entire table before installing a single package or binary.

### 2.1 Approved Tools Matching Gajkesari's Stack (All 6 Checks Verified on `2026-12-28`)

Every version below is pinned to a **stable release at least 14 days old** (published on or before `2026-12-14`), installed strictly as a **development only tool** with **telemetry / usage reporting disabled** and **zero cloud upload of code or scan results**.

| Category | Tool & Exact Approved GitHub Repo | Official Site & Exact Package / Artifact | Publisher Verified | Repo Health | Security History (Last 12 Months) | Pinned Version (`>= 14` Days Old) | Licence | Local Offline & Privacy Mode |
|---|---|---|---|---|---|---|---|---|
| **A. Security** | `gitleaks/gitleaks` | `gitleaks.io` · GitHub Release binary `gitleaks_8.30.1_windows_x64.zip` + `checksums.txt` | `gitleaks` (`zricethezav`) | Active, not archived, commits within 6 mo, 20k+ stars | `CVE-2026-63728` (template injection in Sprig report templates) & report permission flaw; **patched in `v8.30.1`** | **`v8.30.1`** (`2026-03-21`, 282 days old) | `MIT` | Pure local binary; zero network calls; verify SHA256 against official `checksums.txt` |
| **A. Security** | `semgrep/semgrep` | `semgrep.dev` · PyPI package `semgrep` | `Semgrep Inc.` (`semgrep`) | Active, weekly releases, not archived | Zero advisories in core open source CLI engine. Nov 2026 third party WorkOS CRM notice did **not** affect CLI or customer code. Skipping `1.190.0` (`2026-12-17`, 11 days old). | **`1.189.0`** (`2026-12-09`, 19 days old) | `LGPL-2.1` (CLI engine; Rules Registry free for internal commercial use) | Run offline without login: `semgrep --config p/python --metrics=off` (or local rules only) |
| **A. Security** | `google/osv-scanner` | `google.github.io/osv-scanner` · GitHub Release `osv-scanner_windows_amd64.exe` + checksums | `Google` (`google`) | Active, not archived, major v2 line | No compromise reported in last 12 months; tracks GitHub advisories | **`v2.3.8`** (`2026-11`, >30 days old) | `Apache-2.0` | Scans lockfiles locally (`--offline` / local OSV DB supported; sends only package names/versions if online, never source code) |
| **A. Security** | `zaproxy/zaproxy` | `zaproxy.org` · Official ZAP `2.17.1` release (`ZAP_2.17.1_Crossplatform.zip` + SHA256) or CI container | `OWASP / ZAP Dev Team` (`zaproxy`) | Active, not archived, large contributor base | Patch release `2.17.1` addressed bundled JRE & security updates; zero compromise | **`v2.17.1`** (`2026-11-29`, 29 days old) | `Apache-2.0` | **Localhost ONLY (`127.0.0.1:8765`)**, NEVER against live `thegajakesari.com`; disable telemetry (`-config stats.enabled=false`). Note: local Docker absent, so runs via official portable ZIP or GitHub Actions against local Uvicorn. |
| **B. Errors** | `astral-sh/ruff` | `docs.astral.sh/ruff` · PyPI package `ruff` | `Astral` (`astral-sh`) | Active, very high velocity, not archived | Zero supply chain compromises or CLI advisories in last 12 months. Skipping Dec 17 build (<14 days old). | **`0.17.3`** (`2026-11`, >30 days old) | `MIT` | 100% local Rust binary; zero telemetry |
| **B. Errors** | `python/mypy` | `mypy-lang.org` · PyPI package `mypy` | `Python Software Foundation / mypy` | Active, not archived | Zero compromises in last 12 months. Skipping `2.5.0` (`2026-12-16`, 12 days old). | **`2.4.1`** (`2026-10/11`, >30 days old) | `MIT` | 100% local static analyzer; zero network calls |
| **B. Errors** | `pytest-dev/pytest` | `pytest.org` · PyPI package `pytest` | `pytest-dev` | Active, not archived, core Python ecosystem | `CVE-2025-71176` (medium temp dir issue) patched in `>= 9.0.3`; **`9.2.0` is safe** & already installed locally | **`9.2.0`** (`2026-10-27`, 62 days old) | `MIT` | 100% local test runner; zero network calls |
| **B. Errors** | `eslint/eslint` | `eslint.org` · npm package `eslint` | `ESLint` (`eslint`) | Active, not archived | Core `eslint` had **zero** compromise. *(Note: third party `eslint-config-prettier` was compromised in 2025 — we will **NOT** install it, using core `eslint` only!)* | **`10.17.0`** (`2026-12-11`, 17 days old) | `MIT` | 100% local linter; devDependency only |
| **B. Errors** | `microsoft/playwright` | `playwright.dev` · npm package `@playwright/test` / `playwright` | `Microsoft` (`microsoft`) | Active, not archived | Legacy 2025 installer script CVEs (`CVE-2025-59288` / `9611`) fixed long before `1.66.0`. Skipping `1.66.1` (`2026-12-17`, 11 days old). | **`1.66.0`** (`2026-12-10`, 18 days old) | `Apache-2.0` | Runs locally against `127.0.0.1:8765`; zero cloud upload |
| **C. Speed** | `GoogleChrome/lighthouse-ci` | `github.com/GoogleChrome/lighthouse-ci` · npm package `@lhci/cli` | `Google Chrome` (`GoogleChrome`) | Active, not archived | Dependency CVEs patched in `0.16`/`0.17`; zero compromise | **`0.17.0`** (`2026-12-09`, 19 days old; compatible with local Node `v24.18.0`) | `Apache-2.0` | Local run (`upload.target: filesystem`) — zero report upload to public temporary storage |
| **C. Accessibility** | `dequelabs/axe-core` | `deque.com/axe` · npm package `axe-core` | `Deque Systems` (`dequelabs`) | Active, not archived, industry standard | Zero execution compromises in last 12 months | **`4.14.1`** (`2026-11-16`, 42 days old) | `MPL-2.0` | Runs locally inside Playwright against `127.0.0.1`; zero network calls |
| **D. Lightness** | `kucherenko/jscpd` | `jscpd.dev` · npm package `jscpd` | `Andrey Kucherenko` (`kucherenko`) | Active, v5 Rust core, not archived | Zero compromises in last 12 months. Skipping `5.4.4` (`2026-12-17`, 11 days old). | **`5.4.3`** (`2026-11`, >30 days old) | `MIT` | 100% local CLI duplicate detector |
| **E. Clear Code** | `prettier/prettier` | `prettier.io` · npm package `prettier` | `Prettier` (`prettier`) | Active, not archived | Zero direct compromises in core `prettier`. Skipping `3.10.3` (exact 14 day edge) in favor of `3.10.2`. | **`3.10.2`** (`2026-12-03`, 25 days old) | `MIT` | 100% local AST formatter |

### 2.2 Approved List Tools Intentionally Excluded (Not Needed for This Stack)
* `microsoft/TypeScript`, `vitest-dev/vitest`, `jestjs/jest`, `webpro-nl/knip`: Gajkesari uses Python + Vanilla HTML/JS + Capacitor shells (no TypeScript/Vite/Jest project).
* `github/codeql`: Excluded locally because CodeQL CLI is heavier and typically uploads SARIF to GitHub; offline `semgrep/semgrep` covers Python + JS SAST locally without uploading code. *(Can be enabled in GitHub Actions later if desired.)*

### 2.3 Proposed Non List Tool (NOT Installed — Awaiting Your Explicit Yes)
To resolve defect `NEW-8` (rebuilding `static/css/tailwind.min.css` reproducibly alongside the accessibility typography upgrade), our CSS build uses Tailwind CSS v3. Because `tailwindlabs/tailwindcss` is not on the Step 2 list, I will **not** install it unless you explicitly say yes:

| Proposed Tool | Official Repo & Site | Publisher | Health & Security | Pinned Version (`>= 14` Days Old) | Licence | Why Needed |
|---|---|---|---|---|---|---|
| Tailwind CSS CLI | `tailwindlabs/tailwindcss` · `tailwindcss.com` · npm `tailwindcss` | `Tailwind Labs` (`tailwindlabs`) | Active, 85k+ stars, zero compromises in last 12 months | **`3.4.17`** (`2024-12`, >1 year old, exact match for existing compiled `static/css/tailwind.min.css`) | `MIT` | Reproducibly compiles `static/css/tailwind.min.css` locally as a devDependency only (never ships in production) |

### 2.4 Safe Installation & Lockfile Policy (Executed ONLY After Approval)
1. **Isolated dev tools only:**
   * Python dev tools (`semgrep==1.189.0`, `ruff==0.17.3`, `mypy==2.4.1`, `pytest==9.2.0`) go into a dedicated `requirements-dev.txt` (with SHA256 hashes where generated) — **never** into production `requirements.txt` or `Dockerfile`.
   * Node dev tools (`eslint@10.17.0`, `playwright@1.66.0`, `@lhci/cli@0.17.0`, `axe-core@4.14.1`, `jscpd@5.4.3`, `prettier@3.10.2`, plus `tailwindcss@3.4.17` only if approved) go into a root `package.json` under `devDependencies` with exact pinned versions (no `^` or `~`) and a committed `package-lock.json` — excluded from Docker builds via `.dockerignore`.
   * Standalone binaries (`gitleaks v8.30.1`, `osv-scanner v2.3.8`, and optional portable `zaproxy v2.17.1`) are downloaded from official GitHub Releases into a local `.tools/` folder (gitignored), **SHA256 verified against the maintainers' published `checksums.txt`**, and never executed via pipe to shell commands.
2. **GitHub Actions Security Policy (Step 6):**
   * Every GitHub Action (`actions/checkout`, `actions/setup-python`, `actions/setup-node`, etc.) pinned to its **exact 40 character commit SHA**, never a tag (`@v4`) or branch name.
   * Workflow top level `permissions: contents: read` (strictly read only by default, zero unnecessary secrets).

---

## Steps 4 to 7: Execution Roadmap (After Approval)

### Step 4: Measure Before Changing (`BASELINE REPORT.md`)
* Run every approved tool locally against `ce95009` and an ephemeral local server (`http://127.0.0.1:8765`, SQLite test DB — never live Render or live DB).
* Save exact counts and severity rankings (`Critical`, `High`, `Medium`, `Low`) into `BASELINE REPORT.md`, cross referenced with the open items in `docs/REMEDIATION_2026-12-28.md`.

### Step 5: Fix in Small Safe Steps on a New Git Branch
* Create a dedicated branch (`git checkout -b audit/commercial-release`) — **never commit directly to `main`**.
* Follow the exact remediation order (one kind of fix per commit, build + full tests after every group, rollback if anything breaks):
  1. **Security & User Safety (Wave 1):** `P0-6` crisis normalization (EN/Hinglish/Devanagari), `P0-5` paraphrase & output filters, `P1-27` Muhurat medical/financial hard decline & disclaimers, `NEW-1` + Codex atomic login/immutable OAuth/retroactive pre hijack cleanup + `pg_advisory_lock`, `NEW-11` OAuth config hardening, `NEW-2` right parsed XFF, `NEW-3` composite `(email, ip)` login backoff, `P1-2` full route rate limiting, `P0-1` CSP & snapshot whitelisting, `P0-8` local data isolation, `P0-9` prod DB fail closed, `P0-10` ephemeris warning.
  2. **Errors & Regressions (Wave 2 + Wave 4 core):** `NEW-4` to `NEW-10` fixes, `P1-1` non blocking handlers + `P1-31` pool & migration locks, `P1-10` compact LLM chart digest (replacing `101 KB` return) + startup chunk cache, `P1-11` Gemini safety refusal handling, `P1-8` real computed Guru Ji readings, `P1-9` birth parser, `P1-13`/`14`/`15` palm hand & orientation gates, `P1-24` Vastu split facing/location end to end.
  3. **End to End Connection & Accessibility (`P1-16`/`17`, `P1-20`/`21`/`23`, `P2-21`, Playwright + `axe-core`):** Verify every button, form, screen, and all 64 routes connect cleanly with zero broken links or orphan files; apply approved `16px` input / `14px` text floor / AAA muted contrast accessibility upgrade (asking first before any user visible UI change!).
  4. **Lightness (`jscpd` + dead code proof):** Prove every unused file, duplicate (`static/gajkesari.html`, `Palmistry.md` duplicate, `_call_gemini_chat`, `is_admin_email`, `#processingOverlay`, dead `ADMIN_EMAILS`), or unused dependency and **present the deletion list for your explicit approval before removing anything**.
  5. **Clarity:** Run `ruff`, `eslint`, and `prettier` cleanly; add concise comments explaining *why* on complex astronomy/security logic; write a clean `README.md` letting a new developer run Gajkesari locally in under 10 minutes.

### Step 6: Keep It Clean for the Future
* Upgrade `.github/workflows/ci.yml` with read only permissions (`contents: read`), commit SHA pinned actions, `gitleaks`, `osv-scanner`, offline `semgrep`, `ruff`, `mypy`, `pytest`, Playwright + `axe-core`, and Lighthouse CI on every push.

### Step 7: Final Report (`FINAL REPORT.md`)
* Deliver `FINAL REPORT.md` with the verified tool table (name, official source, exact version, date checked), before/after metrics for every category, exact fixes & deletions with size reduction, what remains open and why, and what only a human owner can decide (Section 10 checklist: KIRAN number confirmation, Redis provisioning, email provider, Swiss Ephemeris license, Android keystore/Firebase, Render backup).
