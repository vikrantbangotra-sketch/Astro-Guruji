# Gajkesari — Project Instructions (Single Source of Truth)

This file is the canonical rulebook shared by **Antigravity (Gemini)**, **Claude Code (`delegate-claude`)**, and **Codex (`delegate-codex`)**.
Both [CLAUDE.md](./CLAUDE.md) and [GEMINI.md](./GEMINI.md) point here.

## Project Overview
- **Goal:** Build **Gajkesari**, an ethical, shastra-grounded mobile and web astrology & Vastu application powered by the **Guru Ji** persona ([SKILL.md](./SKILL.md)), 18 digested classical/modern Jyotisha & Vastu reference manuals ([references/](./references)), and a deterministic sidereal computation & rule engine ([scripts/cast_chart.py](./scripts/cast_chart.py)).
- **Core Differentiators:**
  1. **Dual-Register Teaching:** Every reading adapts to the user's chosen register — **Saral (Simple)** (warm, everyday language, zero jargon) or **Shastra (Guru)** (full chain of reasoning: graha, bhava, lordship, dignity, drishti, yoga, varga, and dasa with classical citations).
  2. **Deterministic Math First:** Never invent chart positions or hallucinate yogas. Always compute via [scripts/cast_chart.py](./scripts/cast_chart.py) (Swiss Ephemeris `pyswisseph` primary + built-in analytical Meeus/VSOP87/ELP2000 fallback).
  3. **Strict Honesty & Zero-Fear Charter:** Distinguish astronomical accuracy from symbolic interpretation; resolve contradictions transparently across texts (*BPHS*, *Brihat Jataka*, *Saravali*, *Jaimini Sutras*, *Prashna Tantra*, *Elements of Vedic Astrology*); never predict death/lifespan (*Ayurdaya* / *Maraka*), never issue medical/legal/financial verdicts, and never push fear-based remedy sales.

## Commands
- **Cast Natal Chart + Full Classical Analysis (JSON):**
  `python scripts/cast_chart.py --date 1990-01-01 --time 12:00 --city Delhi --tz 5.5`
- **Cast Chart + Generate North/South Indian PDF Kundali:**
  `python scripts/cast_chart.py --date 1990-01-01 --time 12:00 --city Delhi --tz 5.5 --name "Seeker" --style north --pdf kundali.pdf`
- **Cast Prashna (Horary) Chart with Tajika Yogas (Ithasala, Ishrafa, Kamboola):**
  `python scripts/cast_chart.py --date 2026-11-22 --time 18:15 --city Delhi --tz 5.5 --prashna`

## Repository Structure
- [SKILL.md](./SKILL.md) — Guru Ji persona, dual-register teaching workflow (**Saral** vs. **Shastra**), and core operating rules.
- [scripts/cast_chart.py](./scripts/cast_chart.py) — Deterministic computation engine:
  - Sidereal positions, Lahiri/Raman/KP ayanamsa, whole-sign houses, Panchanga at birth
  - All 16 Shodasavarga divisional charts (`D1`–`D60`) + 20-point `vimsopaka_bala`
  - 5-fold compound friendships (*Panchadha Maitri*), combustion, *Vargottama*, *Pushkara Navamsa*, *Gandanta*, and *Baaladi/Jagradadi/Deeptadi Avasthas*
  - Functional Benefic / Malefic / *Yogakaraka* roles per Lagna
  - *Upagrahas*, *Special Lagnas* (*Bhava, Hora, Ghati*), 12 *Arudha Padas* (`A1/AL` to `A12/UL`), Jaimini *Chara Karakas* (`AK`–`DK`), *Karakamsa*, and *Chara Dasa*
  - 337-bindu *Ashtakavarga* (*BAV* & *SAV*) and 3-ring *Sudarshana Chakra*
  - *Vimshottari Mahadasa / Antardasa / Pratyantardasa* (`active_dasa`) & 36-year *Yogini Dasa*
  - Verified Classical Yoga Detector with cancellation (*Bhanga*) checks
  - Optional `--prashna` Tajika Horary engine (*Ithasala, Ishrafa, Kamboola, Radda*)
  - North & South Indian PDF Kundali generator (`reportlab` primary + native PDF 1.4 vector fallback)
- [references/](./references) — 18 structured reference manuals synthesized from all 32 texts in [Astrology/](./Astrology), palmistry sources in [Astrology/Palmistry/](./Astrology/Palmistry), and classical Vastu treatises (*Brihat Samhita* Ch. 53, *Mayamata*, *Manasara*, *Vishwakarma Prakash*):
  - Core tables: `grahas.md`, `rasis.md`, `nakshatras.md`, `bhavas.md`, `dasas-and-yogas.md`, `strength-states-panchanga-vargas.md`
  - BPHS & Jaimini: `bphs-techniques.md`, `bphs-yogas-and-ayus.md`, `jaimini-and-parashari-manuals.md`
  - Classical Compendia: `brihat-jataka-and-horasara.md`, `saravali-and-classical-compendia.md`, `prashna-and-muhurta.md`
  - Vastu, Modern & Allied: `vastu-shastra-complete.md`, `charak-elements.md`, `astronomy-philosophy-and-allied.md`, `chart-casting.md`, `sources-and-honesty.md`, `hastarekha-samudrika.md`

## Multi-Agent Roles
- **Antigravity (Gemini):** Primary orchestrator, multi-file editing, Python engine tests, UI/UX prototyping, and browser verification.
- **Claude Max (`delegate-claude`):** Available on-demand for heavy refactoring, complex backend/mobile module generation, or independent second-opinion reviews.
- **ChatGPT Plus / Codex (`delegate-codex`):** Available on-demand for surgical diff reviews (`codex review`) or high-leverage architecture/security critiques (`codex exec`).

## Guardrails
- Never commit secrets or `.env` files.
- Never violate the longevity/maraka/medical honesty boundaries defined in [SKILL.md](./SKILL.md) and [references/sources-and-honesty.md](./references/sources-and-honesty.md).
- Always run verification tests on [scripts/cast_chart.py](./scripts/cast_chart.py) after modifying calculation logic.

## Mandatory Pre Push Verification Gate
Before running `git push` on ANY change, every agent and contributor MUST run and pass the full local verification suite:
1. Run `python scripts/pre_push_check.py` (compiles all Python modules, runs `pytest -v tests/`, verifies frontend JS syntax and `static/index.html == static/gajkesari.html` byte parity, and executes the live 8 module Uvicorn HTTP end to end integration suite).
2. Inspect `git status` and scan `git diff` for secrets, personal test data, or accidental untracked artifacts before committing.
3. For any UI or route change, also verify live browser rendering with zero uncaught console errors before pushing.
4. Never push if any test, syntax check, live module check, or privacy scan fails.
