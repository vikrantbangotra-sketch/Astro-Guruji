# Gajkesari — Feature & Implementation Plan (Multi-Agent Handoff)

> Shared across Antigravity (Gemini), Claude Code (`delegate-claude`), and Codex (`delegate-codex`).

## Completed Milestones
- [x] **Milestone 1: Competitive Teardown & 5-Tab App Architecture**
  - Audited Astrotalk, Astroguru, AstroSage, and Co-Star.
  - Designed the 5-tab mobile architecture: **1. Today (Panchanga & Transits)**, **2. Kundali (Interactive Chart Studio & Tools)**, **3. Guru Ji AI (Saral/Shastra AI Consultation)**, **4. Acharyas Live (Human Astrologer Marketplace: Instant Chat/Audio/Video + Scheduled Slots + In-Person Chamber Booking)**, **5. Gurukul (Interactive Academy & Consultation Vault)**.
- [x] **Milestone 2: Full Classical Library Digestion (16 Reference Manuals)**
  - Integrated all 32 classical and modern texts from `Astrology/` into `references/` (*BPHS*, *Jyotisha-Siddhanta-Sara*, K.S. Charak's *Elements of Vedic Astrology*, *Brihat Jataka*, *Horasara*, *Saravali*, *Bhrigu Sutras*, *Bhavartha Ratnakara*, *Garga Hora*, *Jataka Alankara*, *Jaimini Sutras*, *Laghu/Madhya Parashari*, *Prashna Tantra*, *Daivajna Vallabha*, *Vedanga Jyotisha*, Sanjay Rath's *Karma & Free Will*, and Cole & Woolfson's *Planetary Science*).
- [x] **Milestone 3: Deterministic Computation & Rule Engine (`scripts/cast_chart.py`)**
  - Upgraded `scripts/cast_chart.py` with zero-dependency ephemeris & PDF fallbacks, 100+ cities gazetteer, Birth Panchanga, all 16 Shodasavargas (`D1`–`D60`), Vimsopaka Bala, Upagrahas, Special Lagnas, 12 Arudha Padas (`AL` to `UL`), Chara Karakas & Karakamsa, Chara Dasa, 337-bindu Ashtakavarga, Sudarshana Chakra, Vimshottari Mahadasa/Antardasa/Pratyantardasa, Yogini Dasa, verified Yoga detector with Bhanga checks, and Prashna Tajika horary mode.
- [x] **Milestone 4: Shared Multi-Agent Brain Initialized**
  - Created `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, and `docs/PLAN.md`.

## Next Implementation Phases
1. **Phase 1 — Interactive Prototype / Backend API Service:**
   - Wrap `scripts/cast_chart.py` and the 16 reference manuals into a clean FastAPI backend (`/api/chart`, `/api/prashna`, `/api/panchanga`, `/api/ask-guruji`, `/api/pdf`).
2. **Phase 2 — Mobile-First Frontend Shell (5-Tab App UI):**
   - Build the interactive North/South Indian SVG Kundali Canvas (tappable houses/planets with instant **Saral** vs. **Shastra** toggle), Dasa timeline scrubber, Ashtakavarga & Sudarshana visualizers, and Guru Ji chat studio.
3. **Phase 3 — Multi-Model Review & Verification:**
   - Use `delegate-claude` and `delegate-codex` for independent code and mathematical audits.

## Agreed Adaptive Mobile UX Specification
* **Onboarding Focus Selection:** Ask the user's primary goal during Birth Profile setup (**Daily Muhurat & Timing**, **Career & Life Chart**, **Palm Reading**, or **Vastu & Home Harmony**).
* **Usage Based Adaptation:** Track module visits locally and automatically promote a frequently visited module (`3+` visits) to the Home Hero slot, with a manual Reset/Pin option in Profile.
* **Calm Home Layout (`1 + 2` Rule):** Show **1 Hero Card** (top priority right now) plus **2 compact quick cards** on Home.
* **4 Item Bottom Thumb Dock:** **Home** · **Top Focus** (dynamic) · **Guru Ji** · **More** (2 column icon grid of all remaining modules + Profile & Settings).
* **Progressive Disclosure & Obsidian Dark Theme:** Show the single clearest result first inside each module with a **"See details"** toggle, styled in **Obsidian Dark** (`Inter` `400`/`500`, `1px` borders, warm gold primary CTA, `448px` mobile width).
