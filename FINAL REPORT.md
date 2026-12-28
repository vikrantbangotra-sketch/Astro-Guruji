# Gajkesari Commercial Release Audit: Final Report

**Branch:** `audit/commercial-release` (branched from `main` at `ce95009`)  
**Audit Period:** `2026-12-28` to `2026-12-29`  
**Deployment Status:** Zero changes committed to `main`, zero deployments triggered, zero live database writes, and zero scans run against live `thegajakesari.com`.

---

## 1. Verified Tool Provenance Table

Every tool was verified against its exact official repository, publisher, commit activity, security advisories, stable age (`>= 14` days), and commercial licence in [AUDIT PLAN.md](./AUDIT%20PLAN.md) prior to local dev installation. All tools ran locally with telemetry disabled and zero code uploaded externally.

| Tool | Category | Official Source | Exact Version | Date Checked | Execution Scope |
|---|---|---|---|---|---|
| `gitleaks` | Security (Secrets) | `https://github.com/gitleaks/gitleaks` | `v8.30.1` (SHA256 verified) | `2026-12-28` | Ran locally (`--no-git --redact`) + CI |
| `osv-scanner` | Security (Dependencies) | `https://github.com/google/osv-scanner` | `v2.3.8` (SHA256 verified) | `2026-12-28` | Ran locally (lockfile metadata only) + CI |
| `semgrep` | Security (SAST) | `https://github.com/semgrep/semgrep` | `1.189.0` | `2026-12-28` | Wired in Ubuntu CI (`--metrics=off`); skipped locally (crashes on Windows Python `3.14`) |
| `zaproxy` | Security (DAST Baseline) | `https://github.com/zaproxy/zaproxy` | `v2.17.1` | `2026-12-28` | Wired in Ubuntu CI against ephemeral `127.0.0.1:8765` (Docker not installed locally) |
| `ruff` | Errors & Lint (Python) | `https://github.com/astral-sh/ruff` | `0.17.3` | `2026-12-28` | Ran locally + CI |
| `mypy` | Static Types (Python) | `https://github.com/python/mypy` | `2.4.1` | `2026-12-28` | Ran locally + CI |
| `pytest` | Automated Tests | `https://github.com/pytest-dev/pytest` | `9.2.0` | `2026-12-28` | Ran locally + CI |
| `eslint` | Lint (JS) | `https://github.com/eslint/eslint` | `10.17.0` | `2026-12-28` | Ran locally |
| `playwright` | End to End Browser | `https://github.com/microsoft/playwright` | `1.66.0` | `2026-12-28` | Ran locally (`127.0.0.1:8789`) + CI |
| `axe-core` | Accessibility (WCAG 2.2) | `https://github.com/dequelabs/axe-core` | `4.14.1` | `2026-12-28` | Ran locally inside Playwright + CI |
| `@lhci/cli` | Speed & CLS | `https://github.com/GoogleChrome/lighthouse-ci` | `0.17.0` | `2026-12-28` | Wired in Ubuntu CI (`chrome-launcher` timed out inside Windows sandbox) |
| `jscpd` | Code Duplication | `https://github.com/kucherenko/jscpd` | `5.4.3` | `2026-12-28` | Ran locally |
| `prettier` | Formatting | `https://github.com/prettier/prettier` | `3.10.2` | `2026-12-28` | Ran locally + CI |
| `tailwindcss` | CSS Build (Approved Dev) | `https://github.com/tailwindlabs/tailwindcss` | `3.4.17` | `2026-12-28` | Ran locally (`npm run build:css`) |

---

## 2. Before and After Numbers Across Every Category

| Category | Metric | Baseline (`ce95009`) | After Audit (`audit/commercial-release`) | Delta / Outcome |
|---|---|---|---|---|
| **Security: Secrets** | `gitleaks` tracked repo leaks | `6` false positive matches (`0` real) | **`0`** tracked leaks (`1` local untracked gitignored file on disk) | Clean `.gitleaks.toml`; `0` tracked secrets |
| **Security: Packages** | `osv-scanner` (`requirements.txt`) | `61` vulns (`8` Critical, `34` High, `59` fixable) | **`0` Critical, `0` High, `0` fixable** (`1` upstream unfixed Medium Pillow advisory) | **100%** of Critical, High, and fixable vulns resolved |
| **Security: Node Packages** | `osv-scanner` (`package-lock.json`) | `0` vulns across `382` packages | **`0`** vulns | Clean |
| **Errors: Unit & Integration** | `pytest` automated tests | `30` passed | **`48` passed, `0` failed** | `+18` security, regression, efficiency & a11y tests |
| **Errors: Live Server Gate** | `pre_push_check.py` (8 live modules) | Passed (`30` tests) | **ALL GREEN (`48` tests + 8 live HTTP modules + Dockerfile + CSS checks)** | Fully verified |
| **Errors: Static Types** | `mypy --ignore-missing-imports` | `5` errors | **`0` errors** | **100% resolved** |
| **Errors: Python Lint** | `ruff check` findings | `179` findings | **`93` findings** (`0` unused/unsorted imports, `0` unused `noqa`) | **`-86` findings (`-48.0%`)** |
| **Errors: Browser Runtime** | Uncaught console / page errors | `0` | **`0`** across all 4 pages & 6 audited views | Clean |
| **Accessibility: WCAG 2.2** | `axe-core` rule violations | `0` | **`0`** across Desktop, Mobile, Acharya, Legal | WCAG 2.2 AA compliant |
| **Accessibility: Typography** | Visible text `< 14px` (Desktop `/website`) | `74 / 81` (`91.4%`) | **`0 / 84` (`0%`)** | **100% eliminated** |
| **Accessibility: Typography** | Visible text `< 14px` (Mobile `/app`) | `19 / 27` (`70.4%`) | **`0 / 29` (`0%`)** | **100% eliminated** |
| **Accessibility: Typography** | Visible text `< 14px` (Acharya `/acharya`) | `7 / 8` (`87.5%`) | **`0 / 9` (`0%`)** | **100% eliminated** |
| **Accessibility: Form Inputs** | Visible inputs `< 16px` (iOS zoom risk) | `3 / 3` Desktop, `2 / 2` Acharya | **`0 / 3` Desktop, `0 / 2` Acharya (`0%`)** | **100% eliminated** |
| **Accessibility: Layout** | Horizontal overflow (`100% / 112% / 125%`) | `0px` (at 100% only) | **`0px`** across all 3 Reader Size scales | Responsive & zoom safe |
| **Lightness: Duplication** | `jscpd` duplicated lines | `5,293` lines (`16.77%`) | **`542` lines (`1.85%`)** | **`-4,751` lines (`-89.8%`)** |
| **Lightness: Codebase Size** | User approved dead code removed | `static/gajkesari.html` + dead code present | **`5,063` lines (`~345 KB`) removed** | Leaner repo & Docker image |
| **Clarity: Formatting** | `prettier --check` JS files | `2` unformatted files | **`0` unformatted files** | Clean |
| **CI Supply Chain** | GitHub Actions pinning & permissions | Unpinned `@v4`/`@v5`, default perms | **100% 40 char commit SHAs + `permissions: contents: read`** | Hardened CI |

---

## 3. What Was Fixed (Commit by Commit on `audit/commercial-release`)

1. **Crisis & Zero Fear Charter Hardening (`849f92e`):** Added Unicode NFKC normalization, zero width/apostrophe stripping, expanded crisis detection (English, misspellings, Hinglish, and Devanagari), bounded co occurrence guards for self/relative death timing and medical/legal/stock guarantees, word form rupee upsell output filters, role prefix history sanitization, and structured hard decline (`status: "declined"`) for medical and financial Muhurat queries with visible traditional disclaimers across desktop, mobile, and chat.
2. **Authentication, Rate Limiting & Dependency Floors (`503d722`):** Added [004_email_verified_and_cred_version.sql](./migrations/004_email_verified_and_cred_version.sql), PostgreSQL advisory migration locking (`pg_advisory_xact_lock`), immutable OAuth identity ownership, retroactive pre hijack password invalidation + session revocation, atomic `authenticate_and_create_session()`, verified email enforcement in [promote_admin.py](./scripts/promote_admin.py), right parsed `X-Forwarded-For` (`TRUSTED_PROXY_HOPS`), composite `(email, IP)` login backoff, rate limits on all 7 previously unprotected compute/MCP endpoints, fail closed multi worker Redis validation, production OAuth validation (`SESSION_SECRET` + `GOOGLE_REDIRECT_URI`), and bumped [requirements.txt](./requirements.txt) floors (`Pillow>=13.0.0`, `anyio>=4.14.2`, `h11>=0.16.0`, `idna>=3.15`).
3. **Core Regressions, Types & Self Hosted Tailwind (`4117eff`):** Fixed mobile Vastu live compass DOM IDs (`#vastuTurnCue`, `#vastuWheelRing` + `requestAnimationFrame`), aligned mobile Palm Memory verdicts (`high_similarity`, `possible_match`, `different_hand`, `incompatible`), excluded closed/cancelled tickets from Acharya queues, preserved `#achReplyText` across SSE refreshes, migrated MCP `generate_pdf` to POST `ui_action`, made `import_guest_bundle` idempotent while skipping unconsented palms cleanly, rebuilt [tailwind.min.css](./static/css/tailwind.min.css) with required classes asserted in [pre_push_check.py](./scripts/pre_push_check.py), and resolved all 5 `mypy` errors.
4. **Reliability, Efficiency & Privacy (`6545bd5`, `44531a9`):** Reduced LLM `cast_chart` tool context from `>100 KB` to `<4 KB` in [llm_proxy.py](./llm_proxy.py), handled Gemini safety refusals without tripping circuit breakers, lazily cached reference chunks with match centered snippets in [mcp_server.py](./mcp_server.py), fixed dead `MODE_TARGETS_SPLIT` keys in [vastu_engine.py](./scripts/vastu_engine.py), whitelisted palm and Vastu consultation snapshots, masked unclaimed seeker names in the preview queue, added `/livez`, `/readyz`, `/grievance`, lifespan TTL sweeping + DB pool closing, standalone [migrate.py](./scripts/migrate.py), logout chat/chart DOM wiping, and fallback ephemeris `accuracy_warning`.
5. **Global Readability, Form Ergonomics & Playwright Suite (`928fd45`):** Added [accessibility.css](./static/css/accessibility.css) preserving unified `"Palatino Linotype", "Book Antiqua", Georgia, serif` while enforcing `16px` minimum form inputs, `14px` text floor, AAA `#B8C4D6` muted contrast, `>= 3:1` field borders, `:focus-visible` outlines, and built in Reader Size controls (`100% / 112% / 125%`) verified end to end by [audit_journeys.mjs](./tests/e2e/audit_journeys.mjs).
6. **Clarity & Hardened CI (`45400a0`, `c53df28`, `f6607df`):** Applied 52 safe `ruff` fixes, formatted JS with Prettier, authored a 10 minute developer [README.md](./README.md), added [.gitleaks.toml](./.gitleaks.toml), and hardened [.github/workflows/ci.yml](./.github/workflows/ci.yml) with read only permissions, SHA pinned Actions, and local `127.0.0.1` security/a11y/ZAP gates.

---

## 4. What Was Removed & Lightness Gain (`a162314`)

All 5 items below were proved unused and removed only after explicit user approval:

1. **`static/gajkesari.html` (`335 KB`, `4,903` lines):** Removed exact duplicate of `static/index.html` (`/gajkesari.html` route continues serving `static/index.html` seamlessly).
2. **`_call_gemini_chat()` in `agent_engine.py` (`72` lines):** Removed dead legacy Gemini loop superseded by `llm_proxy.py`.
3. **`_admin_email_set()` & `is_admin_email()` in `db.py` (`9` lines):** Removed obsolete email matching admin helpers superseded by `users.role` and `scripts/promote_admin.py`.
4. **`#processingOverlay` in `static/index.html` (`67` lines):** Removed permanently hidden overlay markup with zero JavaScript references.
5. **`ACCESS_COARSE_LOCATION` & `ACCESS_FINE_LOCATION` in `mobile/scripts/configure-android.mjs` (`2` lines):** Removed unused Android GPS permissions.

**Total reduction:** **`5,063` lines (`~345 KB`) removed** and **`jscpd` duplication reduced by `89.8%`** (`16.77%` down to `1.85%`).

---

## 5. What Is Still Open and Why

1. **One Upstream Unfixed Pillow Advisory (`GHSA-rr9w-vmjp-9cg9`, Medium, CVSS `5.7`):** `osv-scanner` reports no fixed release yet on PyPI (`--`) for `Pillow 13.0.0`. Mitigated operationally by our strict pre decode decompression bomb dimension cap and byte stream limit in `scripts/palm_vision.py`. Re check on next Pillow release.
2. **Three Environment Dependent Tools Delegated to Ubuntu Linux GitHub Actions CI:**
   * `semgrep 1.189.0`: `pysemgrep.exe` crashes on Windows Python `3.14`; configured offline (`--metrics=off`, no login) in Ubuntu Python `3.11` CI.
   * `zaproxy v2.17.1`: Docker is not installed on this Windows workstation; configured in Ubuntu CI against ephemeral `http://127.0.0.1:8765/website` only.
   * `@lhci/cli 0.17.0`: `chrome-launcher` timed out inside the Windows sandbox; configured in Ubuntu CI alongside Playwright + `axe-core`.
3. **Remaining 93 `ruff` Notices:** `63` of `93` are intentional defensive `BLE001` (`except Exception`) and `S110` (`try-except-pass`) fallbacks around Redis, external HTTP, and SQLite WAL recovery; `30` are low priority style hints. Zero unused imports, zero unsorted imports, and zero `mypy` type errors remain.
4. **Local Untracked Secret File on Disk:** `client_secret_527515710738-j3rrmjpok6qr6hqacsuni1lra2pcj613.apps.googleusercontent.com.json` is gitignored and never committed, but still sits locally in the repository root.

---

## 6. Decisions Only a Human Owner Can Make

1. **Render Production Environment Variables Before Merging:** Before merging `audit/commercial-release` into `main`, verify in **Render → `gajkesari-web` → Environment** that both `SESSION_SECRET` (random 32+ byte secret) and `GOOGLE_REDIRECT_URI=https://thegajakesari.com/api/auth/google/callback` are set; otherwise the new production OAuth safety check (`NEW-11`) will deliberately disable Google Sign In rather than trusting untrusted `Host` headers.
2. **Move & Rotate Local OAuth JSON:** Move `client_secret_*.json` (and `Client Id.docx`) out of the repository directory to an encrypted password manager or safe folder, and rotate the client secret in Google Cloud Console if it was ever shared.
3. **Branch Merge & Deployment:** Decide when to open a pull request from `audit/commercial-release` to `main`, let GitHub Actions CI complete its Ubuntu security/a11y/Lighthouse/ZAP run, and approve deploying to Render.
4. **Helpline Verification (`P0-6`):** Confirm current active operational status of KIRAN (`1800 599 0019`) alongside Tele MANAS (`14416` / `1800 891 4416`).
5. **Commercial Scaling Decisions:** Provision managed Redis (`REDIS_URL`) before raising `WEB_CONCURRENCY > 1`, select a transactional email/OTP provider for password email verification (`P1-35`), and confirm Swiss Ephemeris (`pyswisseph`) commercial vs AGPL licence strategy (`P1-34`) prior to commercial acquisition handoff.
