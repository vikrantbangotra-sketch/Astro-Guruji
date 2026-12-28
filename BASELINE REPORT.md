# Gajkesari Baseline Quality & Security Report

* **Date Measured:** `2026-12-28`
* **Measured Baseline:** Commit `ce95009` on branch `audit/commercial-release` (measured **before** any code changes)
* **Environment:** Local Windows machine (Python `3.14.3`, Node `v24.18.0`, ephemeral SQLite server on `http://127.0.0.1:8788`, zero live site or live DB scans, telemetry disabled)

---

## 1. Quantified Baseline Summary by Category

| Category | Tool & Exact Version | Baseline Metric | Severity Breakdown | Status |
|---|---|---|---|---|
| **A. Security (Secrets)** | `gitleaks v8.30.1` (SHA256 verified) | **6** matches (`generic-api-key`) across git history (`0` real production secrets; 2 unit test fixtures in `tests/test_security_wave1.py` + 4 benign SVG/base64 strings in commit `4f57a8b`). Untracked local `client_secret_*.json` & `Client Id.docx` remain gitignored and excluded. | `0 Critical`, `0 High`, `0 Medium`, `6 Low (false positives)` | Ran locally |
| **A. Security (Packages)** | `osv-scanner v2.3.8` (SHA256 verified) | **5** vulnerable dependency floors in unpinned `requirements.txt` (`pillow>=10.0.0` → 87, `pillow==13.0.0` → 1, `anyio==4.9.0` → 4, `h11==0.9.0` → 2, `idna==3.9.0` → 2; **96** total matches). **0** vulnerabilities across all `382` packages in `package-lock.json`. | `1 Critical`, `4 High`, `0 Medium`, `0 Low` | Ran locally |
| **A. Security (SAST)** | `semgrep 1.189.0` (`--metrics=off`) | **Not run locally** (`pysemgrep.exe` fails on Windows Python `3.14`); wired into Ubuntu Linux Python `3.11` GitHub Actions CI (Step 6). | Covered by manual/Trio audit (`REMEDIATION_2026-12-28.md`) + CI | Skipped locally (honest disclosure); runs in CI |
| **A. Security (DAST)** | `zaproxy v2.17.1` | **Not run locally** (local Docker absent); approved to run in GitHub Actions CI against ephemeral `127.0.0.1:8765` only. | Wired in Step 6 CI | Runs in CI per approval |
| **A. Security (App & Safety Audit)** | Trio + `docs/REMEDIATION_2026-12-28.md` | **11** new regressions (`NEW-1` to `NEW-11`), **4** Critical safety/auth gaps (`P0-6`, `P0-5`, `NEW-1`, `P0-1`/`P0-8`/`P0-9`/`P0-10`), **3** rate limit / Muhurat gaps (`NEW-2`, `NEW-3`, `P1-2`, `P1-27`). | `7 Critical`, `12 High`, `23 Medium`, `10 Low` | Verified at `ce95009` |
| **B. Errors (Python Lint)** | `ruff 0.17.3` | **179** lint issues (`BLE001: 41`, `RUF100: 37`, `S110: 17`, `UP017: 12`, `FURB167: 12`, `F401: 11`, `RUF059: 11`, `I001: 5`, `TRY004: 4`, `SIM115: 4`, others: `25`). | `0 Critical`, `17 High (S110 silent pass)`, `56 Medium`, `106 Low` | Ran locally |
| **B. Errors (Python Types)** | `mypy 2.4.1` | **5** static type errors (`rate_limiter.py:16,17`, `llm_proxy.py:56`, `app.py:884,1489`). | `0 Critical`, `2 High (None/str mismatch)`, `3 Medium` | Ran locally |
| **B. Errors (JS Lint)** | `eslint 10.17.0` | **0** errors on Capacitor Android scripts (`mobile/scripts/configure-android.mjs`, `mobile-acharya/scripts/configure-android.mjs`). | `0 Critical`, `0 High`, `0 Medium`, `0 Low` | Ran locally |
| **B. Errors (Unit Tests)** | `pytest 9.2.0` | **30 passed, 0 failed** (1 Starlette deprecation warning). | Passing baseline (needs new failing then passing tests for all open items) | Ran locally |
| **C. Accessibility & Typography** | `playwright 1.66.0` + `axe-core 4.14.1` | `0` WCAG rule violations on initial landing states, **HOWEVER** computed style audit proves severe readability defects: **Desktop `/`**: `74/81` (`91.4%`) visible text nodes `< 14px` and `3/3` (`100%`) visible inputs `< 16px`; **Mobile `/app`**: `19/27` (`70.4%`) visible text `< 14px`; **Acharya `/acharya`**: `7/8` (`87.5%`) text `< 14px` and `2/2` inputs `< 16px`; **0** console errors; **0** horizontal overflow. | `0 Critical`, `5 High (100% visible inputs < 16px + 70%–91% text < 14px)`, `0 Medium`, `0 Low` | Ran locally (`Chrome`) |
| **C. Speed & Layout Shift** | `@lhci/cli 0.17.0` | **Timed out locally** inside Windows sandbox (`chrome-launcher` subprocess blocked in sandbox); wired into GitHub Actions CI (Step 6). | Wired in Step 6 CI | Skipped locally (honest disclosure); runs in CI |
| **D. Lightness (Duplication)** | `jscpd 5.4.3` | **43** code clones, **5,293** duplicated lines (**`16.77%`** of codebase, driven heavily by byte duplicate `static/gajkesari.html` and duplicate `Palmistry.md`). | `0 Critical`, `2 High (full file duplicates)`, `41 Medium/Low` | Ran locally |
| **E. Clear Code (Formatting)** | `prettier 3.10.2` | **2** unformatted config/script files (`tailwind.config.js`, `mobile/scripts/configure-android.mjs`). | `0 Critical`, `0 High`, `0 Medium`, `2 Low` | Ran locally |

---

## 2. Priority Ranked Action Queue (Step 5 Order)

1. **Critical — Security & User Safety (Wave 1):**
   * `P0-6`: Crisis intercept misses Devanagari (`आत्महत्या`, `मैं मरना चाहता हूँ`), Hinglish (`mujhe marna hai`, `jeene ka mann nahi`, `jaan de dunga`, `khud ko khatam karna chahta hun`), and English paraphrases (`I wish I was dead`, `no reason to live`, `sucide`).
   * `P0-5`: Paraphrase evasion on death/lifespan/relatives, medical/pregnancy, legal/financial verdicts, digit & word rupee remedies, and role prefix injection in user history.
   * `P1-27`: Medical/surgical and stock/investment Muhurat queries still return `"favorable"`; `disclaimer` is not rendered on any UI page or chat response.
   * `NEW-1` (+ Codex catches): Account pre hijack via unverified password registration + Google link; TOCTOU race between password check and session creation; mutable `ON CONFLICT` `user_id` on `oauth_identities`; missing `pg_advisory_xact_lock` on migrations.
   * `NEW-11`: `SESSION_SECRET` and `GOOGLE_REDIRECT_URI` missing from `render.yaml` and unguarded `Host` header fallback in production.
   * `NEW-2`, `NEW-3`, `P1-2`: Leftmost `X-Forwarded-For` spoofing, single IP lockout DoS via per email backoff, and 7 unthrottled compute/API routes.
   * `OSV-Scanner`: Unpinned `requirements.txt` (`pillow>=10.0.0`, `anyio`, `h11`, `idna`) allows vulnerable versions.
2. **High — Regressions, Core Errors & Efficiency (Wave 2 + Wave 4 Core):**
   * `NEW-4` (broken mobile compass IDs `#vastuDirectionCue`/`#compassOuterRing`), `NEW-5` (stale palm verdict `"same_hand_verified"`), `NEW-6` (Acharya queue fills with closed tickets), `NEW-7` (reply box wiped on SSE refresh), `NEW-8` (stale `tailwind.min.css` missing `rounded-[32px]`, `h-14`, `sm:w-11`), `NEW-9` (dead GET `/api/pdf` in MCP), `NEW-10` (partial guest import failure).
   * `P1-10` (`101 KB` `cast_chart` LLM payload + per query chunk reindexing), `P1-1` (26 blocking `async def` handlers), `P1-11` (Gemini `SAFETY` crash opening circuit breaker), `P1-24` (dead Vastu `MODE_TARGETS_SPLIT` keys + missing client `mode`), `mypy` (`5` errors), `ruff` (`17` `S110` silent pass + `11` unused imports).
3. **High — Accessibility & Form Ergonomics (`P2-21` + Playwright Audit):**
   * Upgrade `100%` of visible inputs (`< 16px` → `>= 16px`, `>= 46px`/`48px` height, `>= 3:1` borders, `color-scheme: dark`), lift `70%` to `91%` of sub `14px` text to `>= 14px`/`16px` Palatino serif with `#B8C4D6` AAA muted contrast, and add the Reader Size toggle (`100% / 112% / 125%`).
4. **Medium — Lightness (Awaiting Explicit Deletion Approval Before Removing Any File):**
   * Candidate list to present after proving zero references: `static/gajkesari.html` (4,858 duplicated lines), duplicate `Palmistry.md`, unused `_call_gemini_chat`, dead `is_admin_email`, dead `#processingOverlay`, unused Android location permissions.
